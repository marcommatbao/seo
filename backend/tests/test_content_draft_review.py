"""M3 isolated HTTP/SQLite tests. No app startup, network or runtime data."""
from datetime import date
from types import SimpleNamespace
import importlib.util
from pathlib import Path
import pytest
from sqlalchemy.orm import Session
from test_content_evidence_review import client, payload as evidence_payload
from app.middleware.auth_middleware import get_current_active_user
from app.models.article import Article
from app.models.content_planner import CPItem, CPDraftReview, CPEvidenceReview
from app.models.workspace import Workspace

STATE = '/items/1/review-state?workspace_id=2'
REVIEW = '/items/1/review?workspace_id=2'
SOURCE = 'https://www.matbao.net/tin-tuc/example'


@pytest.fixture
def draft(client):
    c, engine = client
    CPDraftReview.__table__.create(engine)
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(
        id=7, role='admin', account_id=1, workspace_ids=[2])
    with Session(engine) as db:
        db.add(Article(id='a', workspace_id=2, planner_item_id=1, title='Draft',
                       content_html='<p>Human written draft.</p>', images_json='[{"url":"https://matbao.net/a.png","alt":"A"}]'))
        db.get(CPItem, 1).article_id = 'a'
        db.commit()
    p = evidence_payload(); p['public_urls'] = [SOURCE]; p['rationale'] = 'INTERNAL_CANARY_184'
    assert c.put('/items/1/evidence-review?workspace_id=2', json=p).status_code == 200
    return c, engine


def body(c, decision='approved'):
    return dict(expected_hash=c.get(STATE).json()['current_hash'], decision=decision,
                human_confirmed=True, reason='Human editorial review completed',
                checklist={name: True for name in (
                    'factual_claims_checked', 'public_sources_checked', 'readability_checked',
                    'duplication_cannibalization_checked', 'injection_leak_checked',
                    'unsupported_claims_removed', 'technical_legal_checked')},
                public_sources=[dict(url=SOURCE, last_checked=date.today().isoformat())])


def test_persist_history_and_no_publication(draft, monkeypatch):
    c, engine = draft
    # Any outbound network attempt fails the test (providers, CMS, CDP, detectors).
    import socket
    monkeypatch.setattr(socket.socket, 'connect', lambda *a, **kw: pytest.fail('outbound connection'))
    assert c.get(STATE).json()['review_status'] == 'none'
    r = c.post(REVIEW, json=body(c))
    assert r.status_code == 200, r.text
    state = r.json()
    assert state['review_status'] == 'valid' and state['pilot_ready']
    assert not state['grants_publish_permission']
    assert state['latest_review']['actor_id'] == 7
    assert c.get(STATE).json() == state
    assert c.post(REVIEW, json=body(c, 'needs_changes')).status_code == 200
    state = c.get(STATE).json()
    assert not state['pilot_ready'] and len(state['history']) == 2
    with Session(engine) as db:
        assert db.query(CPDraftReview).count() == 2
        assert db.get(Article, 'a').status == 'draft'
        assert db.get(Article, 'a').scheduled_at is None
        assert 'review' not in db.get(Article, 'a').to_full_dict()
        assert 'evidence' not in str(state) and 'INTERNAL_CANARY_184' not in str(state)
        row = db.query(CPDraftReview).first(); row.decision = 'needs_changes'
        with pytest.raises(ValueError, match='immutable'): db.commit()


@pytest.mark.parametrize('field,value', [
    ('title','Edited'), ('content_html','<p>Edited</p>'), ('meta_title','New meta'),
    ('meta_description','New description'), ('images_json','[{"url":"https://matbao.net/a.png","alt":"Edited"}]'),
    ('schema_json','{"name":"Edited"}'), ('focus_keyword','changed'), ('schema_mode','disabled')])
def test_revision_mutation_stales_and_conflicts(draft, field, value):
    c, engine = draft
    p = body(c)
    assert c.post(REVIEW, json=p).status_code == 200
    with Session(engine) as db:
        setattr(db.get(Article,'a'), field, value); db.commit()
    state = c.get(STATE).json()
    assert state['review_status'] == 'stale' and not state['pilot_ready']
    assert state['latest_review']['content_hash'] == p['expected_hash']
    assert c.post(REVIEW, json=p).status_code == 409


def test_source_version_and_legacy_status(draft):
    c, engine = draft
    with Session(engine) as db:
        db.get(CPItem,1).status = 'approved'; db.get(Article,'a').status = 'scheduled'; db.commit()
    assert c.get(STATE).json()['review_status'] == 'none'
    p = body(c); assert c.post(REVIEW,json=p).status_code == 200
    with Session(engine) as db:
        row = db.query(CPEvidenceReview).first(); row.version += 1; db.commit()
    assert c.get(STATE).json()['review_status'] == 'stale'
    assert c.post(REVIEW,json=p).status_code == 409


@pytest.mark.parametrize('role,account', [('viewer',1),('editor',1),('admin',2),('admin',None),('superadmin',2)])
def test_role_tenant_denial(draft,role,account):
    c, engine = draft; p = body(c)
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(id=9,role=role,account_id=account,workspace_ids=[2])
    assert c.get(STATE).status_code in (403,404)
    assert c.post(REVIEW,json=p).status_code in (403,404)
    with Session(engine) as db: assert db.query(CPDraftReview).count() == 0


@pytest.mark.parametrize('mutation', ['unlink','reverse','cross','wrong_item','null_item','external_owner','site','empty','duplicate'])
def test_link_and_ownership_denial(draft,mutation):
    c, engine = draft; p = body(c)
    with Session(engine) as db:
        a = db.get(Article,'a')
        if mutation == 'unlink': db.get(CPItem,1).article_id = None
        if mutation == 'reverse': a.planner_item_id = None
        if mutation == 'cross': a.workspace_id = 1
        if mutation == 'wrong_item': a.planner_item_id = 2
        if mutation == 'null_item': db.get(CPItem,1).workspace_id = None
        if mutation == 'null_owner': db.get(Workspace,2).account_id = None
        if mutation == 'external_owner': db.get(Workspace,2).account_id = 2
        if mutation == 'site': db.get(Workspace,2).site_url = 'https://unverified.example'
        if mutation == 'empty': a.content_html = '<p> </p>'
        if mutation == 'duplicate': db.add(Article(id='duplicate',workspace_id=2,planner_item_id=1))
        db.commit()
    assert c.get(STATE).status_code in (403,404,409)
    assert c.post(REVIEW,json=p).status_code in (403,404,409)


@pytest.mark.parametrize('patch', [dict(actor_id=99),dict(human_confirmed=False), dict(ai_passed=True),
    dict(public_sources=[]),dict(public_sources=[dict(url='https://example.org/a', last_checked='2026-01-01')]),
    dict(public_sources=[dict(url='https://www.matbao.in/a', last_checked='2026-01-01')]),
    dict(public_sources=[dict(url=SOURCE, last_checked='2099-01-01')]),dict(reason='/tmp/internal'),
    dict(expected_hash='0'*64)])
def test_invalid_input(draft,patch):
    c, _ = draft; p=body(c); p.update(patch)
    assert c.post(REVIEW,json=p).status_code in (409,422)


def test_missing_checks_and_selected_sources(draft):
    c, _ = draft; p=body(c); p['checklist']['technical_legal_checked']=False
    assert c.post(REVIEW,json=p).status_code == 422
    p['decision']='needs_changes'
    assert c.post(REVIEW,json=p).status_code == 200
    p=body(c); p['public_sources'][0]['url']='https://matbao.net/other'
    assert c.post(REVIEW,json=p).status_code == 422


def test_migration_additive_idempotent(draft):
    c, engine = draft
    spec=importlib.util.spec_from_file_location('m3migration',Path(__file__).parents[1]/'migrations/011_content_draft_review.py')
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    # Dedicated temporary fixture DB only: exercise a fresh additive migration.
    CPDraftReview.__table__.drop(engine)
    with engine.begin() as conn:
        module.run_migration(conn); module.run_migration(conn)
    assert c.post(REVIEW,json=body(c)).status_code == 200
    with engine.begin() as conn:
        module.run_migration(conn)
    assert c.get(STATE).json()['article_id'] == 'a'
    assert len(c.get(STATE).json()['history']) == 1


def test_existing_save_draft_metadata_edit_and_reload(draft, monkeypatch):
    from app.api.routes import articles
    from app.core import audit
    from sqlalchemy.orm import sessionmaker
    c, engine = draft
    monkeypatch.setattr(articles, 'SessionLocal', sessionmaker(bind=engine))
    # The legacy route's tenant helper opens a session of its own.
    import app.models.database as database
    monkeypatch.setattr(database, 'SessionLocal', sessionmaker(bind=engine))
    monkeypatch.setattr(audit, '_do_log', lambda *a, **kw: None)
    c.app.include_router(articles.router, prefix='/articles')
    p=body(c); assert c.post(REVIEW,json=p).status_code == 200
    r=c.post('/articles/save-draft',json=dict(article_id='a',workspace_id=2,meta_description='Edited via existing draft route'))
    assert r.status_code == 200, r.text
    assert c.get(STATE).json()['review_status'] == 'stale'
    assert c.post(REVIEW,json=p).status_code == 409
    with Session(engine) as db:
        article=db.get(Article,'a')
        assert article.meta_description == 'Edited via existing draft route'
        assert article.title == 'Draft' and article.content_html == '<p>Human written draft.</p>'
        assert article.images_json.endswith('"alt":"A"}]')
        assert article.status == 'draft' and article.planner_item_id == 1


def test_missing_auth_and_internal_superadmin(draft):
    c,engine=draft
    with Session(engine) as db:
        db.get(Workspace,2).account_id = None
        db.commit()
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(id=7,role='superadmin',account_id=None,workspace_ids=[])
    assert c.post(REVIEW,json=body(c)).status_code == 200
    c.app.dependency_overrides.pop(get_current_active_user)
    assert c.get(STATE).status_code == 401
    assert c.post(REVIEW,json={}).status_code == 401


def test_missing_evidence_cannot_approve(draft):
    c,engine=draft
    with Session(engine) as db:
        db.query(CPEvidenceReview).delete(); db.commit()
    assert c.post(REVIEW,json=body(c)).status_code == 409
    assert c.post(REVIEW,json=body(c,'needs_changes')).status_code == 200


def test_unverified_cms_workspace_not_enabled(draft):
    c, engine = draft
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(id=7,role='superadmin',account_id=None,workspace_ids=[])
    with Session(engine) as db:
        db.add(Article(id='cms', workspace_id=1, planner_item_id=2, title='CMS', content_html='<p>Draft</p>'))
        db.get(CPItem,2).article_id='cms'; db.commit()
    assert c.get('/items/2/review-state?workspace_id=1').status_code == 403
    p=body(c)
    assert c.post('/items/2/review?workspace_id=1',json=p).status_code == 403
