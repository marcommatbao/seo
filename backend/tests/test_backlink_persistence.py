"""Isolated HTTP + private temporary SQLite, no application startup/config."""
import copy
import importlib.util
import socket
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.orm import sessionmaker
from app.backlink_catalog.models import metadata, Batch, Entry, Reference, Revision
from app.backlink_catalog.router import create_router, MAX_BODY_BYTES
from app.backlink_catalog import service

spec = importlib.util.spec_from_file_location('_fixtures', Path(__file__).with_name('test_backlink_catalog.py'))
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)

@pytest.fixture
def env(tmp_path, monkeypatch):
    def deny(*args, **kwargs):
        raise AssertionError('network forbidden')
    monkeypatch.setattr(socket.socket, 'connect', deny)
    monkeypatch.setattr(socket, 'getaddrinfo', deny)
    engine = create_engine('sqlite:///' + str(tmp_path / 'private.sqlite'), connect_args={'check_same_thread': False})
    @event.listens_for(engine, 'connect')
    def fk(conn, _):
        conn.execute('PRAGMA foreign_keys=ON')
    metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)
    state = NS(user=NS(id=7, role='admin', workspace_ids=[1], is_active=True))
    def db():
        with sessions() as session:
            yield session
    def principal():
        raise HTTPException(401, 'not_authenticated')
    def actor():
        if state.user is None:
            raise HTTPException(401, 'not_authenticated')
        return state.user
    def guard(workspace, user):
        if user.role not in ('admin', 'superadmin') and user.workspace_ids and workspace not in user.workspace_ids:
            raise HTTPException(403, 'workspace_forbidden')
    app = FastAPI()
    app.include_router(create_router(db, principal, guard))
    app.dependency_overrides[principal] = actor
    with TestClient(app) as client:
        yield NS(client=client, state=state, sessions=sessions)
    engine.dispose()

def url(w=1):
    return f'/api/v1/backlink-catalog/{w}'

def preview(e, rows=None):
    r = e.client.post(url()+'/previews', json={'rows': rows if rows is not None else [f.entry()]})
    assert r.status_code == 200, r.text
    return r.json()

def apply(e, b, **kw):
    data = dict(expected_revision=b['revision'], fingerprint=b['fingerprint'], idempotency_token='test-token-0000001', selected_rows=[1])
    data.update(kw)
    return e.client.post(url()+f"/previews/{b['id']}/apply", json=data)

def rollback(e, b, revision=1):
    return e.client.post(url()+f"/previews/{b['id']}/rollback", json={'expected_revision': revision})

def count(e):
    with e.sessions() as db:
        return len(list(db.scalars(select(Entry))))

def test_roundtrip(env):
    b = preview(env)
    assert count(env) == 0
    assert env.client.get(url()+f"/previews/{b['id']}").json() == b
    r = apply(env,b)
    assert r.status_code == 200
    assert apply(env,b).json() == r.json()
    rows = env.client.get(url()+'/entries').json()
    assert rows['revision'] == 1
    entry = rows['entries'][0]
    assert env.client.get(url()+'/entries/'+entry['id']).json() == entry
    r = rollback(env,b)
    assert r.status_code == 200
    assert rollback(env,b).json() == r.json()
    assert count(env) == 0
    assert apply(env,b).status_code == 409
    with env.sessions() as db:
        assert db.get(Batch,b['id']).status == 'rolled_back'
        assert db.get(Revision,1).revision == 2

@pytest.mark.parametrize('role',['editor','viewer','curator','unknown'])
@pytest.mark.parametrize('action',['preview','apply','rollback'])
def test_write_roles(env,role,action):
    b = preview(env)
    env.state.user.role = role
    r = env.client.post(url()+'/previews',json={'rows':[]}) if action=='preview' else apply(env,b) if action=='apply' else rollback(env,b)
    assert r.status_code == 403
    assert count(env) == 0

@pytest.mark.parametrize('role',['viewer','editor','admin','superadmin'])
def test_reads_tenants(env,role):
    b = preview(env)
    assert apply(env,b).status_code == 200
    eid = env.client.get(url()+'/entries').json()['entries'][0]['id']
    env.state.user.role = role
    assert env.client.get(url()+'/entries').status_code == 200
    env.state.user.workspace_ids = [2]
    if role in ('viewer','editor'):
        assert env.client.get(url()+'/entries').status_code == 403
    assert env.client.get(url(2)+'/entries/'+eid).status_code == 404
    assert env.client.get(url(2)+f"/previews/{b['id']}").status_code == 404

@pytest.mark.parametrize('action',['read','apply','rollback'])
def test_actor(env,action):
    b = preview(env)
    env.state.user.id = 99
    r = env.client.get(url()+f"/previews/{b['id']}") if action=='read' else apply(env,b) if action=='apply' else rollback(env,b)
    assert r.status_code == 404

@pytest.mark.parametrize('inactive',[False,True])
def test_unauthenticated(env,inactive):
    if inactive:
        env.state.user.is_active = False
    else:
        env.state.user = None
    assert env.client.get(url()+'/entries').status_code == 401
    assert env.client.post(url()+'/previews',json={'rows':[]}).status_code == 401

def test_superadmin(env):
    env.state.user.role='superadmin'
    assert apply(env,preview(env)).status_code == 200

def test_stale_and_tokens(env):
    a=preview(env)
    rows=[f.entry('test-only-b','https://b.example.test/Submit')]
    b=preview(env,rows)
    assert apply(env,a).status_code == 200
    assert apply(env,b,idempotency_token='test-token-0000002').status_code == 409
    b=preview(env,rows)
    assert apply(env,b).status_code == 409
    assert apply(env,b,idempotency_token='test-token-0000002').status_code == 200
    assert count(env) == 2
    assert apply(env,a).status_code == 200

@pytest.mark.parametrize('kw',[{'fingerprint':'0'*64},{'expected_revision':9},{'selected_rows':[1,1]},{'selected_rows':[2]}])
def test_mismatch(env,kw):
    assert apply(env,preview(env),**kw).status_code == 409
    assert count(env) == 0

@pytest.mark.parametrize('kind',['expiry','payload','report'])
def test_tamper_expiry(env,kind):
    b=preview(env)
    with env.sessions.begin() as db:
        batch=db.get(Batch,b['id'])
        if kind=='expiry':
            batch.expires_at=0
        elif kind=='payload':
            payload=copy.deepcopy(batch.payload); payload[0]['name']='tampered'; batch.payload=payload
        else:
            report=copy.deepcopy(batch.report); report['ready_count']=0; batch.report=report
    assert apply(env,b).status_code == 409
    assert count(env) == 0

@pytest.mark.parametrize('kind',['invalid','duplicate','unknown','excluded'])
def test_selection_policy(env,kind):
    raw=f.entry('test-only-b','https://b.example.test/Submit')
    if kind=='invalid': raw['submit_url']='javascript:secret'
    elif kind=='duplicate': raw=f.entry()
    elif kind=='unknown': raw['requires_account']=None
    else: raw['status'],raw['deprecation_reason']='deprecated','TEST ONLY'
    b=preview(env,[f.entry(),raw])
    assert len(b['report']['rows'])==2
    assert apply(env,b,selected_rows=[1,2]).status_code == 409
    r=apply(env,b)
    assert r.status_code == (409 if kind in ('invalid','duplicate') else 200)
    assert count(env)==(0 if kind in ('invalid','duplicate') else 1)

@pytest.mark.parametrize('kind',['reference','modified','missing','url','version'])
def test_rollback_safety(env,kind):
    b=preview(env); assert apply(env,b).status_code==200
    with env.sessions.begin() as db:
        e=db.scalar(select(Entry))
        if kind=='reference': db.add(Reference(id='ref',entry_id=e.id,owner_key='TEST ONLY'))
        elif kind=='modified': e.payload=dict(e.payload,name='modified')
        elif kind=='missing': db.delete(e)
        elif kind=='url': e.normalized_url='https://changed.example.test/'
        else: e.version=2
    assert rollback(env,b).status_code==409
    with env.sessions() as db:
        assert db.get(Revision,1).revision==1
        assert db.get(Batch,b['id']).status=='applied'

@pytest.mark.parametrize('raw',[b'{"rows":[],"actor_id":123}',b'{"rows":[],"role":"admin"}',b'{"rows":[],"rows":[]}',b'{"rows":[NaN]}',b'{bad secret',b'{"rows":'+b'['*20+b']'*20+b'}'])
def test_safe_errors(env,raw):
    r=env.client.post(url()+'/previews',content=raw,headers={'content-type':'application/json'})
    assert r.status_code==422
    assert r.json()=={'detail':'invalid_catalog_request'}

@pytest.mark.parametrize('chunked',[False,True])
@pytest.mark.parametrize('kind',['bytes','rows'])
def test_predecode_caps(env,monkeypatch,chunked,kind):
    raw=b' '*(MAX_BODY_BYTES+1) if kind=='bytes' else b'{"rows":['+b','.join([b'{}']*501)+b']}'
    def deny(*args,**kwargs): raise AssertionError('decode forbidden')
    with monkeypatch.context() as p:
        p.setattr('app.backlink_catalog.router.json.loads',deny)
        data=(raw[i:i+8192] for i in range(0,len(raw),8192)) if chunked else raw
        r=env.client.post(url()+'/previews',content=data,headers={'content-type':'application/json'})
    assert r.status_code==422

def test_transaction_ownership_and_duplicates(env):
    with env.sessions() as db:
        b=service.preview(db,1,7,[f.entry()]); bid=b.id; db.rollback()
    with env.sessions() as db: assert db.get(Batch,bid) is None
    b=preview(env); assert apply(env,b).status_code==200
    assert apply(env,b,idempotency_token='different-token-001').status_code==409
    b=preview(env); assert b['report']['duplicate_count']==1
    assert apply(env,b,idempotency_token='test-token-0000002').status_code==409

@pytest.mark.parametrize('kw',[{'actor_id':1},{'expected_revision':True},{'selected_rows':[True]}])
def test_strict_apply(env,kw):
    assert apply(env,preview(env),**kw).status_code==422

def test_missing(env):
    assert env.client.get(url()+'/entries/missing').status_code==404
    assert env.client.get('/api/v1/backlink-catalog/0/entries').status_code==422

def test_actual_expiry(env,monkeypatch):
    b=preview(env)
    monkeypatch.setattr(service.time,'time',lambda:b['expires_at'])
    assert apply(env,b).status_code==409
    assert count(env)==0

@pytest.mark.parametrize('unsafe',['javascript:alert(1)','file:///tmp/secret','https://user:pass@example.test/','https://example.test/%0aheader','https://[::1]/'])
def test_unsafe_urls(env,unsafe):
    raw=f.entry(); raw['submit_url']=unsafe
    b=preview(env,[raw])
    assert b['report']['invalid_count']==1
    assert unsafe not in str(b['report'])
    assert apply(env,b).status_code==409


def test_audit_and_db_constraints(env):
    from app.backlink_catalog.models import Audit
    from sqlalchemy.exc import IntegrityError
    b=preview(env); assert apply(env,b).status_code==200
    with env.sessions() as db:
        original=db.scalar(select(Entry))
        for changed in ('platform_id','normalized_url'):
            values=dict(id='duplicate-'+changed, workspace_id=1, platform_id='different',
                normalized_url='https://different.example.test/', batch_id=b['id'], payload=original.payload,
                fingerprint=original.fingerprint, version=1)
            values[changed]=getattr(original,changed)
            db.add(Entry(**values))
            with pytest.raises(IntegrityError): db.flush()
            db.rollback()
    assert rollback(env,b).status_code==200
    with env.sessions() as db:
        events=list(db.scalars(select(Audit).where(Audit.batch_id==b['id'])))
        assert {e.action for e in events}=={'preview','apply','rollback'}
        assert {e.actor_id for e in events}=={7}
        assert len(events)==3
    assert rollback(env,b).status_code==200
    with env.sessions() as db:
        assert len(list(db.scalars(select(Audit))))==3


def test_catalog_capacity_atomic(env,monkeypatch):
    monkeypatch.setattr(service,'MAX_CATALOG',0)
    b=preview(env)
    assert apply(env,b).status_code==409
    with env.sessions() as db:
        assert db.get(Revision,1).revision==0
        assert db.get(Batch,b['id']).status=='preview'
    assert count(env)==0


def test_apply_failure_after_cas_rolls_back(env):
    b=preview(env)
    # Simulate an unsupported external writer bypassing revision protocol.
    with env.sessions.begin() as db:
        raw=f.entry()
        db.add(Entry(id='external',workspace_id=1,platform_id=raw['platform_id'],
            normalized_url=raw['submit_url'],batch_id=b['id'],payload=raw,
            fingerprint=service.digest(raw),version=1))
    response=apply(env,b)
    assert response.status_code==409
    assert response.json()=={'detail':'catalog_transaction_conflict'}
    with env.sessions() as db:
        assert db.get(Revision,1).revision==0
        assert db.get(Batch,b['id']).status=='preview'
    assert count(env)==1
