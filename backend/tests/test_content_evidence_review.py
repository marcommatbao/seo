"""M2 isolated HTTP + real SQLite persistence, no main/provider startup."""
from types import SimpleNamespace
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.api.routes.content_planner import router
from app.models.content_planner import ContentPlan, CPItem, CPActivity, ContentBrief, CPEvidenceReview
from app.models.article import Article
from app.models.workspace import Workspace
from app.models.database import get_db
from app.middleware.auth_middleware import get_current_active_user

PATH = '/items/1/evidence-review?workspace_id=2'


def payload():
    return dict(version=0, decision='defer', confidence='needs_review', rationale='Corpus review pending',
                priority_reason='Useful editorial question', sources=[dict(kind='cdp_needs', reference='M0:needs',
                status='partial', requested_start='2026-11-12', requested_end='2026-12-09')])


@pytest.fixture
def client(tmp_path):
    engine = create_engine('sqlite:///' + str(tmp_path / 'evidence.db'), connect_args={'check_same_thread': False})
    # Existing schema first, additive create_all twice simulates upgrade and idempotent boot.
    for model in (Workspace, ContentPlan, CPItem, Article, CPActivity, ContentBrief):
        if model is CPItem:
            # Legacy deployment schema may still permit NULL ownership. Exercise fail-closed reads.
            from sqlalchemy.schema import CreateTable
            from sqlalchemy import text
            ddl = str(CreateTable(model.__table__).compile(engine)).replace('workspace_id INTEGER NOT NULL', 'workspace_id INTEGER')
            with engine.begin() as conn: conn.execute(text(ddl))
        else:
            model.__table__.create(engine)
    CPEvidenceReview.__table__.create(engine, checkfirst=True)
    CPEvidenceReview.__table__.create(engine, checkfirst=True)
    with Session(engine) as db:
        db.add_all([Workspace(id=1, name='in', site_url='https://matbao.in', account_id=1),
                    Workspace(id=2, name='net', site_url='https://matbao.net', account_id=1),
                    ContentPlan(id=1, workspace_id=2, name='pilot', month='2026-12'),
                    ContentPlan(id=2, workspace_id=1, name='other', month='2026-12'),
                    CPItem(id=1, workspace_id=2, plan_id=1, title='pilot'),
                    CPItem(id=2, workspace_id=1, plan_id=2, title='other')])
        db.commit()
    app = FastAPI()
    app.include_router(router)
    def session():
        with Session(engine) as db:
            yield db
    app.dependency_overrides[get_db] = session
    # Tenant lookup requires account status table; use actual table with minimal fixture metadata.
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE accounts (id INTEGER PRIMARY KEY, status TEXT)'))
        conn.execute(text("INSERT INTO accounts VALUES (1, 'active'), (2, 'active')"))
    app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(id=7, role='editor', account_id=1, workspace_ids=[2])
    with TestClient(app) as c:
        yield c, engine
    engine.dispose()


def test_persist_readback_version_and_boundary(client):
    c, engine = client
    assert c.get(PATH).json()['evidence'] is None
    r = c.put(PATH, json=payload())
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['version'] == 1 and data['actor_id'] == 7 and data['review_status'] == 'pending'
    assert data['evidence']['sources'][0]['count'] is None
    assert c.get(PATH).json() == data
    assert c.put(PATH, json=payload()).status_code == 409
    p = payload(); p['version'] = 1
    assert c.put(PATH, json=p).json()['version'] == 2
    assert c.put(PATH, json=p).status_code == 409
    with Session(engine) as db:
        assert db.query(CPEvidenceReview).count() == 1
        item = db.get(CPItem, 1)
        assert 'evidence' not in item.to_dict() and item.notes is None
        assert db.query(ContentBrief).count() == 0
        assert [(a.action, a.new_value, a.user_id) for a in db.query(CPActivity)] == [('evidence_review_saved', None, 7)] * 2


@pytest.mark.parametrize('role,account,workspaces', [('viewer',1,[2]), ('admin',2,[2]), ('editor',1,[1]), ('superadmin',2,[2])])
def test_denied(client, role, account, workspaces):
    c, engine = client
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(id=8, role=role, account_id=account, workspace_ids=workspaces)
    assert c.get(PATH).status_code in (403,404)
    assert c.put(PATH,json=payload()).status_code in (403,404)
    with Session(engine) as db: assert db.query(CPEvidenceReview).count() == 0


def test_missing_auth(client):
    c, _ = client
    c.app.dependency_overrides.pop(get_current_active_user)
    assert c.get(PATH).status_code == 401
    assert c.put(PATH,json=payload()).status_code == 401


@pytest.mark.parametrize('mutation', ['plan','article','reverse_article','null_item','outside_item','site','external_workspace'])
def test_alignment(client, mutation):
    c, engine = client
    with Session(engine) as db:
        item = db.get(CPItem,1)
        if mutation == 'plan': item.plan_id = 2
        if mutation == 'article':
            db.add(Article(id='a', workspace_id=1)); item.article_id = 'a'
        if mutation == 'reverse_article': db.add(Article(id='a', workspace_id=1, planner_item_id=1))
        if mutation == 'null_item': item.workspace_id = None
        if mutation == 'outside_item': item.workspace_id = 1
        if mutation == 'site': db.get(Workspace,2).site_url = 'https://example.org'
        if mutation == 'external_workspace': db.get(Workspace,2).account_id = 2
        db.commit()
    assert c.get(PATH).status_code in (403,404,409)
    assert c.put(PATH,json=payload()).status_code in (403,404,409)


@pytest.mark.parametrize('patch', [dict(actor_id=99),dict(sources=[dict(kind='cdp_needs',reference='M0',maximum_bytes_billed=52428801)]),dict(sources=[dict(kind='cdp_needs',reference='M0',row_limit=101)]),dict(approved=True),dict(rationale='user@example.org'),
    dict(rationale='Call 0901234567'),dict(rationale='/tmp/private.json'),dict(rationale='<script>bad</script>'),
    dict(rationale='x'*801),dict(public_urls=['https://example.org/a']),dict(public_urls=['https://www.matbao.net/a?token=x']),
    dict(public_urls=['https://www.matbao.in/a']),dict(sources=[dict(kind='cdp_needs',reference='/tmp/private')]),
    dict(sources=[dict(kind='cdp_needs',reference='M0',count=2)]),dict(sources=[dict(kind='cdp_needs',reference='M0',requested_start='2026-12-09')])])
def test_invalid_and_sensitive(client,patch):
    c, _ = client
    p=payload(); p.update(patch)
    assert c.put(PATH,json=p).status_code == 422


@pytest.mark.parametrize('role', ['admin', 'superadmin'])
def test_legacy_internal_scope_and_unknowns(client, role):
    c,engine=client
    with Session(engine) as db:
        db.get(Workspace,2).account_id=None
        db.commit()
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(id=7,role=role,account_id=None,workspace_ids=[])
    p=payload(); p['public_urls']=['https://www.matbao.net/tin-tuc/example']
    p['sources'].append(dict(kind='geo_report',reference='58370511-5f7f-4daf-a893-a138632fa11e'))
    r=c.put(PATH,json=p)
    assert r.status_code==200,r.text
    source=r.json()['evidence']['sources'][0]
    assert source['actual_start'] is None and source['watermark'] is None
    assert source['completeness']=='unknown'


def test_migration_idempotence_preserves_existing_item(client):
    import importlib.util
    from pathlib import Path
    c, engine = client
    spec = importlib.util.spec_from_file_location('m2migration', Path(__file__).parents[1] / 'migrations/010_content_evidence_review.py')
    migration = importlib.util.module_from_spec(spec); spec.loader.exec_module(migration)
    c.put(PATH,json=payload())
    with engine.begin() as connection:
        migration.run_migration(connection)
        migration.run_migration(connection)
    with Session(engine) as db:
        assert db.get(CPItem,1).title == 'pilot'
        assert db.get(CPEvidenceReview,1).version == 1


def test_fresh_additive_table_and_migration_ddl(tmp_path):
    from sqlalchemy import text
    from sqlalchemy.schema import CreateTable
    from sqlalchemy.dialects import postgresql
    engine = create_engine('sqlite:///' + str(tmp_path / 'fresh.db'))
    CPEvidenceReview.__table__.create(engine)
    CPEvidenceReview.__table__.create(engine, checkfirst=True)
    with engine.connect() as conn:
        assert conn.execute(text('SELECT COUNT(*) FROM cp_evidence_reviews')).scalar() == 0
    ddl = str(CreateTable(CPEvidenceReview.__table__).compile(dialect=postgresql.dialect()))
    assert 'FOREIGN KEY(item_id) REFERENCES cp_items (id) ON DELETE CASCADE' in ddl
    assert 'FOREIGN KEY(actor_id) REFERENCES users (id)' in ddl
    engine.dispose()
