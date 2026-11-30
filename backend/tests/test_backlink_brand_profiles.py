"""Real service/HTTP transactions on private SQLite; no startup/config/network."""
import ast
import socket
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError
from app.backlink_catalog.models import metadata as catalog_metadata, Revision
from app.backlink_catalog.brand_models import metadata, BrandCurrent, BrandSnapshot, BrandAudit
from app.backlink_catalog.brand_contracts import BrandWrite
from app.backlink_catalog.router import create_router, MAX_BODY_BYTES
from app.backlink_catalog import brand_service as service
from app.backlink_catalog.service import Conflict


def data(expected=0, name='TEST ONLY'):
    return dict(expected_version=expected, profile=dict(
        schema_version='backlink-brand-profile/v1', brand_name=name,
        site_url='https://brand.example.test/', short_description=None,
        long_description=None, language=None, industry=None, regions=None,
        public_nap=None, reviewed_claim_text=None))


def path(w=1):
    return f'/api/v1/backlink-catalog/{w}/brand-profile'


@pytest.fixture
def env(tmp_path, monkeypatch):
    def deny(*a, **kw): raise AssertionError('network forbidden')
    monkeypatch.setattr(socket.socket, 'connect', deny)
    monkeypatch.setattr(socket, 'getaddrinfo', deny)
    engine=create_engine('sqlite:///'+str(tmp_path/'brand.sqlite'), connect_args={'check_same_thread':False})
    @event.listens_for(engine, 'connect')
    def fk(conn, _): conn.execute('PRAGMA foreign_keys=ON')
    metadata.create_all(engine)
    catalog_metadata.create_all(engine)
    sessions=sessionmaker(engine, expire_on_commit=False)
    state=NS(user=NS(id=7, role='admin', workspace_ids=[1], is_active=True))
    def db():
        with sessions() as session: yield session
    def principal(): raise HTTPException(401, 'not_authenticated')
    def actor():
        if state.user is None: raise HTTPException(401, 'not_authenticated')
        return state.user
    # Execute the ACTUAL guard function AST without importing auth DB/config/JWT.
    source=Path(__file__).resolve().parents[1]/'app/middleware/auth_middleware.py'
    tree=ast.parse(source.read_text())
    node=next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name=='assert_workspace_access')
    scope=dict(User=object, HTTPException=HTTPException,
               status=NS(HTTP_403_FORBIDDEN=403))
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),scope)
    app=FastAPI()
    app.include_router(create_router(db,principal,scope['assert_workspace_access']))
    app.dependency_overrides[principal]=actor
    with TestClient(app) as client:
        yield NS(client=client,state=state,sessions=sessions,engine=engine)
    engine.dispose()


def put(e, payload=None, w=1):
    return e.client.put(path(w), json=data() if payload is None else payload)


def test_roundtrip_history_actor_and_catalog_independence(env):
    assert env.client.get(path()).status_code==404
    with env.sessions.begin() as db: db.add(Revision(workspace_id=1,revision=17))
    first=put(env); assert first.status_code==200, first.text
    assert first.json()['actor_id']==7
    payload=data(1,'NEW TEST ONLY')
    payload['profile'].update(short_description='Supplied description', language='vi',
        reviewed_claim_text='User reviewed statement; not verification',
        public_nap=dict(business_name='TEST ONLY',street_address=None,locality=None,
            region=None,postal_code=None,country_code='VN',phone='+84 123 456'))
    env.state.user.id=8
    second=put(env,payload); assert second.status_code==200
    assert second.json()['version']==2 and second.json()['actor_id']==8
    assert env.client.get(path()).json()==second.json()
    assert env.client.get(path()+'/versions/1').json()==first.json()
    assert env.client.get(path()+'/versions/3').status_code==404
    with env.sessions() as db:
        assert service.read(db,1).profile.brand_name=='NEW TEST ONLY'
        assert db.get(Revision,1).revision==17
        audits=list(db.scalars(select(BrandAudit).order_by(BrandAudit.version)))
        assert [(a.version,a.actor_id,a.action) for a in audits]==[(1,7,'create'),(2,8,'update')]
        assert set(BrandAudit.__table__.columns.keys())=={'workspace_id','version','actor_id','created_at','action'}


@pytest.mark.parametrize('role',['viewer','editor','admin','superadmin'])
def test_roles_and_tenants(env,role):
    assert put(env).status_code==200
    env.state.user.role=role
    assert env.client.get(path()).status_code==200
    assert env.client.get(path()+'/versions/1').status_code==200
    assert put(env,data(1)).status_code==(200 if role in ('admin','superadmin') else 403)
    assert env.client.get(path(2)).status_code==(404 if role in ('admin','superadmin') else 403)
    assert env.client.get(path(2)+'/versions/1').status_code==(404 if role in ('admin','superadmin') else 403)
    if role in ('viewer','editor'):
        env.state.user.workspace_ids=[]
        assert env.client.get(path()).status_code==200  # existing guard's unrestricted convention
        assert put(env,data(1)).status_code==403


@pytest.mark.parametrize('kind',['none','inactive','unknown'])
def test_auth(env,kind):
    if kind=='none': env.state.user=None
    elif kind=='inactive': env.state.user.is_active=False
    else: env.state.user.role='curator'
    expected=403 if kind=='unknown' else 401
    assert env.client.get(path()).status_code==expected
    assert put(env).status_code==expected


def test_sequential_concurrent_intents_and_tenant_partition(env):
    assert put(env).status_code==200
    a,b=data(1,'A'),data(1,'B')
    assert put(env,a).status_code==200
    assert put(env,b).status_code==409
    assert put(env).status_code==409
    assert put(env,w=2).status_code==200
    assert env.client.get(path()).json()['version']==2
    assert env.client.get(path(2)).json()['version']==1
    with env.sessions() as db:
        assert db.scalar(select(func.count()).select_from(BrandSnapshot))==3
        assert db.scalar(select(func.count()).select_from(BrandAudit))==3


def test_service_transaction_ownership(env):
    with env.sessions() as db:
        service.write(db,1,7,BrandWrite.model_validate(data()))
        db.rollback()
    with env.sessions() as db:
        assert db.get(BrandCurrent,1) is None
        assert db.scalar(select(func.count()).select_from(BrandSnapshot))==0
        assert db.scalar(select(func.count()).select_from(BrandAudit))==0
    assert put(env).status_code==200
    with env.sessions() as db:
        service.write(db,1,7,BrandWrite.model_validate(data(1)))
        db.rollback()
    assert env.client.get(path()).json()['version']==1


@pytest.mark.parametrize('first',[True,False])
def test_failure_after_pointer_and_snapshot_rolls_back_all(env,first):
    if not first: assert put(env).status_code==200
    def fail(session, ctx, instances):
        if any(isinstance(o,BrandAudit) for o in session.new):
            raise IntegrityError('TEST ONLY',{},Exception('do not echo'))
    event.listen(env.sessions.class_,'before_flush',fail)
    try:
        r=put(env,data(0 if first else 1))
        assert r.status_code==409 and r.json()=={'detail':'brand_transaction_conflict'}
    finally: event.remove(env.sessions.class_,'before_flush',fail)
    with env.sessions() as db:
        assert db.scalar(select(func.count()).select_from(BrandSnapshot))==(0 if first else 1)
        assert db.scalar(select(func.count()).select_from(BrandAudit))==(0 if first else 1)
        assert (db.get(BrandCurrent,1).version if not first else db.get(BrandCurrent,1))==(1 if not first else None)


@pytest.mark.parametrize('field,value',[
    ('brand_name','<script>secret</script>'),('short_description','\x00secret'),
    ('long_description','x'*8001),('regions',['x']*21),('language','javascript:secret'),
    ('public_nap',{'email':'secret'}),('licensed',True),('verified',True),
    ('actor_id',999),('brand_name',True),('site_url','javascript:secret'),
    ('site_url','https://user:secret@example.test'),('site_url','https://127.0.0.1'),
    ('site_url','https://localhost'),('site_url','https://foo.internal/'),
    ('site_url','https://[::1]/'),('site_url','https://example.test/%0asecret'),
    ('site_url','https://example.test/<script>'),('site_url','file:///secret')])
def test_hostile_profile(env,field,value):
    payload=data(); payload['profile'][field]=value
    r=put(env,payload)
    assert r.status_code==422
    assert r.json()=={'detail':'invalid_catalog_request'}
    assert env.client.get(path()).status_code==404


@pytest.mark.parametrize('change',[
    {'actor_id':999},{'role':'admin'},{'expected_version':True},
    {'expected_version':-1},{'expected_version':2147483647}])
def test_hostile_envelope(env,change):
    payload=data(); payload.update(change)
    assert put(env,payload).status_code==422


def test_explicit_unknown_required(env):
    payload=data(); del payload['profile']['language']
    assert put(env,payload).status_code==422
    assert put(env).json()['profile']['language'] is None


@pytest.mark.parametrize('chunked',[True,False])
def test_caps_before_decode(env,monkeypatch,chunked):
    raw=b' '*(MAX_BODY_BYTES+1)
    def deny(*a,**kw): raise AssertionError('decoder forbidden')
    with monkeypatch.context() as p:
        p.setattr('app.backlink_catalog.router.json.loads',deny)
        content=(raw[i:i+8192] for i in range(0,len(raw),8192)) if chunked else raw
        r=env.client.put(path(),content=content,headers={'content-type':'application/json'})
    assert r.status_code==422


@pytest.mark.parametrize('raw',[b'{"expected_version":0,"expected_version":1}',
    b'{"profile":NaN}',b'{"profile":'+b'['*20+b']'*20+b'}',
    b'{"profile":['+b','.join([b'{}']*501)+b']}',b'{secret'])
def test_predecode_hostility(env,raw):
    r=env.client.put(path(),content=raw,headers={'content-type':'application/json'})
    assert r.status_code==422 and r.json()=={'detail':'invalid_catalog_request'}


def test_db_constraints(env):
    assert put(env).status_code==200
    with env.sessions() as db:
        db.add(BrandSnapshot(workspace_id=1,version=1,actor_id=9,created_at=0,profile={}))
        with pytest.raises(IntegrityError): db.flush()
        db.rollback()
        db.add(BrandCurrent(workspace_id=2,version=99))
        with pytest.raises(IntegrityError): db.flush()
        db.rollback()
        db.add(BrandSnapshot(workspace_id=3,version=0,actor_id=9,created_at=0,profile={}))
        with pytest.raises(IntegrityError): db.flush()
        db.rollback()
    assert env.client.get(path()).json()['version']==1


def test_metadata_isolation_and_missing_path(env):
    assert set(metadata.tables).isdisjoint(catalog_metadata.tables)
    assert env.client.get('/api/v1/backlink-catalog/0/brand-profile').status_code==422
    assert env.client.get(path()+'/versions/0').status_code==422


@pytest.mark.parametrize('model',[BrandSnapshot,BrandAudit])
@pytest.mark.parametrize('action',['update','delete'])
def test_immutable_orm_history(env,model,action):
    assert put(env).status_code==200
    with env.sessions() as db:
        row=db.get(model,(1,1))
        if action=='delete': db.delete(row)
        else: row.actor_id=999
        with pytest.raises(ValueError,match='brand_history_is_immutable'): db.flush()
        db.rollback()
    assert env.client.get(path()+'/versions/1').json()['actor_id']==7


def test_cas_miss_rolls_back_candidate_snapshot(env):
    assert put(env).status_code==200
    assert put(env,data(1)).status_code==200
    # Force pointer movement after the initial read and snapshot insert, before
    # CAS. This exercises rowcount handling, not real simultaneous PG sessions.
    def moved(mapper, connection, target):
        if target.version==3:
            connection.execute(BrandCurrent.__table__.update().where(
                BrandCurrent.workspace_id==1).values(version=1))
    event.listen(BrandSnapshot,'after_insert',moved)
    try:
        r=put(env,data(2))
        assert r.status_code==409 and r.json()=={'detail':'stale_brand_version'}
    finally: event.remove(BrandSnapshot,'after_insert',moved)
    with env.sessions() as db:
        assert db.get(BrandCurrent,1).version==2
        assert db.get(BrandSnapshot,(1,3)) is None
        assert db.get(BrandAudit,(1,3)) is None
