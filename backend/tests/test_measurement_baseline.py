"""Bounded M4 HTTP/SQLite tests; no application startup or providers."""
import hashlib
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import pytest
from sqlalchemy.orm import Session
from app.models.content_planner import CPItem, CPMeasurementBaseline, CPEvidenceReview
from app.models.article import Article
from app.geo_evaluations.models import GEOEvaluation
from app.middleware.auth_middleware import get_current_active_user
from test_content_evidence_review import client

PATH = '/items/1/measurement-baseline?workspace_id=2'
BODY = {'report_id': 'report'}


def batch(wid):
    return dict(source_id=f'source-{wid}', source='imported_scan_response', workspace_id=wid,
        brand_name='Brand', domain='matbao.net' if wid == 2 else 'matbao.in',
        scan_date='2026-11-20T12:00:00', expected_platforms=['gemini', 'openai'],
        observations=[dict(prompt='public question' if wid == 2 else 'WS1_PRIVATE', platform='gemini',
            is_mentioned=True, is_cited=None, snippet='NEVER_SERIALIZE_SNIPPET')])


@pytest.fixture
def ready(client, monkeypatch):
    import socket
    monkeypatch.setattr(socket.socket, "connect", lambda *a, **kw: pytest.fail("outbound network forbidden"))
    c, engine = client
    GEOEvaluation.__table__.create(engine)
    CPMeasurementBaseline.__table__.create(engine)
    with Session(engine) as db:
        db.add(Article(id='article', workspace_id=2, planner_item_id=1, title='Title', content_html='<p>Original</p>',status='draft'))
        db.get(CPItem,1).article_id='article'
        db.add(GEOEvaluation(id='report', account_id=1, fingerprint='r'*64,
            dataset=dict(workspace_ids=[1,2], batches=[batch(1),batch(2)])))
        db.commit()
    return c,engine


def test_persist_immutable_drift_and_selected_scope(ready):
    c,engine=ready
    assert c.get(PATH).json()['baseline'] is None
    r=c.post(PATH,json=BODY); assert r.status_code==200,r.text
    data=r.json(); b=data['baseline']
    assert c.get(PATH).json()==data
    assert b['article_body_sha256']==hashlib.sha256(b'<p>Original</p>').hexdigest()
    assert b['status']=='prepared' and b['uplift'] is None and b['post_window'] is None
    assert b['actual_period'] is None and b['source_updated_at'] is None
    assert b['batches'][0]['timezone_status']=='unknown'
    assert b['batches'][0]['provenance']=='user_import_unverified'
    assert b['by_platform'][0]['dimensions']['is_cited']['unknown']==1
    assert b['by_platform'][1]['dimensions']['is_mentioned']['unknown']==1
    assert 'WS1_PRIVATE' not in r.text and 'NEVER_SERIALIZE' not in r.text
    assert c.post(PATH,json=BODY).json()==data
    with Session(engine) as db:
        assert db.query(CPMeasurementBaseline).count()==1
        assert 'baseline' not in db.get(CPItem,1).to_dict()
        db.get(Article,'article').content_html='<p>Changed</p>'; db.commit()
    drift=c.get(PATH).json()
    assert drift['drift']=='revision_changed' and drift['baseline']==b
    assert c.post(PATH,json=BODY).json()['baseline']==b
    assert c.post(PATH,json={**BODY,'canonical_candidate':'https://matbao.net/new'}).status_code==409
    with Session(engine) as db:
        row=db.get(CPMeasurementBaseline,1); row.fingerprint='x'
        with pytest.raises(ValueError,match='immutable'): db.commit()


@pytest.mark.parametrize('role,account,ids',[('viewer',1,[2]),('editor',2,[2]),('editor',1,[1]),('superadmin',2,[2])])
def test_scope_denied(ready,role,account,ids):
    c,_=ready
    c.app.dependency_overrides[get_current_active_user]=lambda:SimpleNamespace(id=8,role=role,account_id=account,workspace_ids=ids)
    assert c.get(PATH).status_code in (403,404)
    assert c.post(PATH,json=BODY).status_code in (403,404)


@pytest.mark.parametrize('change',['missing_article','wrong_article','wrong_plan','wrong_report_account','wrong_report_workspace','wrong_domain','duplicate','wrong_source','published'])
def test_sources_fail_closed(ready,change):
    c,engine=ready
    with Session(engine) as db:
        a=db.get(Article,'article'); item=db.get(CPItem,1); report=db.get(GEOEvaluation,'report')
        if change=='missing_article': item.article_id=None
        if change=='wrong_article': a.workspace_id=1
        if change=='wrong_plan': item.plan_id=2
        if change=='wrong_report_account': report.account_id=2
        if change=='wrong_report_workspace': report.dataset=dict(workspace_ids=[1],batches=[batch(1)])
        if change=='wrong_domain':
            b=batch(2); b['domain']='matbao.in'; report.dataset=dict(workspace_ids=[2],batches=[b])
        if change=='duplicate': report.dataset=dict(workspace_ids=[2],batches=[batch(2),batch(2)])
        if change=='wrong_source': db.add(CPEvidenceReview(item_id=1,workspace_id=1,version=1,payload={},actor_id=7))
        if change=='published': a.status='published'
        db.commit()
    assert c.post(PATH,json=BODY).status_code in (403,404,409)
    with Session(engine) as db: assert db.query(CPMeasurementBaseline).count()==0


@pytest.mark.parametrize('extra',[{'path':'/tmp/private'},{'snapshot':{}},{'publication_date':'2026-12-01'},
    {'canonical_candidate':'https://matbao.net/a?token=x'}, {'canonical_candidate':'https://evil.org/a'},
    {'canonical_candidate':'https://u:p@matbao.net/a'}, {'canonical_candidate':'http://matbao.net/a'}])
def test_invalid_body(ready,extra):
    c,_=ready
    assert c.post(PATH,json={**BODY,**extra}).status_code==422


def test_report_missing_auth_workspace_and_migration(ready):
    c,engine=ready
    assert c.post(PATH,json={'report_id':'missing'}).status_code==404
    assert c.get(PATH.replace('workspace_id=2','workspace_id=1')).status_code==403
    assert c.post(PATH,json=BODY).status_code==200
    spec=importlib.util.spec_from_file_location('m4migration',Path(__file__).parents[1]/'migrations/012_content_measurement_baseline.py')
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    with engine.begin() as conn: m.run_migration(conn); m.run_migration(conn)
    with Session(engine) as db: assert db.query(CPMeasurementBaseline).count()==1
    c.app.dependency_overrides.pop(get_current_active_user)
    assert c.get(PATH).status_code==401 and c.post(PATH,json=BODY).status_code==401


@pytest.mark.parametrize('role', ['editor', 'admin', 'superadmin', 'viewer'])
def test_real_jwt_auth(ready, role, monkeypatch):
    import jwt
    from datetime import datetime, timedelta, timezone
    from app.models.auth import User
    from app.models.account import Account
    from app.middleware import auth_middleware
    c, engine = ready
    # Replace fixture's deliberately minimal tenant table with real schema for real auth.
    Account.__table__.drop(engine)
    Account.__table__.create(engine)
    User.__table__.create(engine)
    with Session(engine) as db:
        db.add(Account(id=1, name='Internal', slug='internal', status='active'))
        db.add(User(id=7, email='fixture@example.test', display_name='Fixture', password_hash='dummy',
                    role=role, account_id=1, workspace_ids=[2], is_active=True))
        db.commit()
    dummy = 'dummy-m4-jwt-key-for-isolated-tests-only'
    monkeypatch.setattr(auth_middleware, 'SECRET_KEY', dummy)
    c.app.dependency_overrides.pop(get_current_active_user)
    token = jwt.encode({'sub':'fixture@example.test', 'exp':datetime.now(timezone.utc)+timedelta(minutes=5)},dummy,algorithm='HS256')
    headers={'Authorization':f'Bearer {token}'}
    assert c.get(PATH,headers=headers).status_code == (403 if role=='viewer' else 200)
    assert c.post(PATH,json=BODY,headers=headers).status_code == (403 if role=='viewer' else 200)
