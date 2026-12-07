import ast
import asyncio
import json
import logging
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, update
from sqlalchemy.orm import sessionmaker

from app.models.database import Base
from app.models.workspace import Workspace
from app.models.internal_link import InternalLinkOpportunity as Opportunity
from app.services.publication_permission import PublicationHeld, assert_publication_admin_mfa
from app.services import cms_link_source as source

REAL_CLIENT = httpx.AsyncClient
ROOT = Path(__file__).resolve().parents[2] / 'app'

@pytest.fixture
def factory(tmp_path, monkeypatch):
    engine = create_engine(f'sqlite:///{tmp_path}/private.sqlite')
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    import app.models.database as database
    monkeypatch.setattr(database, 'SessionLocal', factory, raising=False)
    from app.services import internal_link_discovery as discovery
    monkeypatch.setattr(discovery, 'SessionLocal', factory)
    monkeypatch.setattr(discovery, 'WP_RATE_LIMIT', 0)
    with factory() as db:
        db.add_all([Workspace(id=1, account_id=11, name='A', site_url='https://a.invalid', nextjs_api_url='https://cms.invalid', is_active=True),
                    Workspace(id=2, account_id=22, name='B', site_url='https://b.invalid', is_active=True, publishing_enabled=True)])
        db.add(Opportunity(id=1, workspace_id=1, source_url='https://a.invalid/source', source_slug='source', target_url='https://a.invalid/target', anchor_text='anchor', status='approved', wp_post_id=7))
        db.commit()
    yield factory
    engine.dispose()


def flags(factory, active=True, enabled=True):
    with factory() as db:
        db.execute(update(Workspace).where(Workspace.id==1).values(is_active=active, publishing_enabled=enabled))
        db.commit()


def wire(monkeypatch, handler):
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw))


def run(coro):
    return asyncio.run(coro)


@pytest.mark.parametrize('active,enabled', [(False,False), (True,False), (False,True)])
@pytest.mark.parametrize('cms', [True,False])
def test_held_opportunity_no_transport(factory, active, enabled, cms):
    flags(factory, active, enabled)
    from app.services.internal_link_discovery import link_discovery
    with factory() as db:
        if not cms:
            db.execute(update(Workspace).where(Workspace.id==1).values(nextjs_api_url=None))
            db.commit()
    with pytest.raises(PublicationHeld) as exc:
        run(link_discovery.approve_and_apply(1, workspace_id=1))
    assert exc.value.detail == 'workspace_publication_held'
    with factory() as db:
        opp=db.get(Opportunity,1)
        assert opp.status=='approved' and opp.applied_at is None and opp.apply_note is None


def test_helper_missing_scope_and_wrong_destination(factory):
    flags(factory)
    for scope in ({}, {'db':factory(),'workspace_id':2}, {'db':factory(),'workspace_id':999}):
        try:
            with pytest.raises(PublicationHeld):
                run(source.update_cms_article_content('https://cms.invalid','u','p','post','new', **scope))
        finally:
            if 'db' in scope: scope['db'].close()


@pytest.mark.parametrize('mode', ['allowed','revoke','changed','wrong_id','readback','business_false','timeout'])
def test_actual_cms_transport(factory, monkeypatch, mode):
    flags(factory)
    requests=[]
    content='old'
    def handler(req):
        nonlocal content
        requests.append(req.method)
        if req.method=='GET':
            if mode=='revoke': flags(factory, enabled=False)
            return httpx.Response(200,json={'_id':'other' if mode=='wrong_id' else 'post', 'content':'changed' if mode=='changed' else content})
        assert req.method=='PATCH'
        if mode=='timeout': raise httpx.ReadTimeout('fixture',request=req)
        if mode not in ('readback','business_false'): content=json.loads(req.content)['content']
        return httpx.Response(200,json={'success':mode!='business_false'})
    wire(monkeypatch,handler)
    with factory() as db:
        coro=source.update_cms_article_content('https://cms.invalid','u','p','post','new',token='fixture',db=db,workspace_id=1,source_slug='source',expected_content='old')
        if mode in ('revoke','changed','wrong_id'):
            with pytest.raises(HTTPException) as exc: run(coro)
            assert exc.value.status_code==409
            assert requests==['GET']
        else:
            result=run(coro)
            assert result['success']==(mode=='allowed')
            assert requests.count('PATCH')==1


def configure_credentials(factory, cms):
    # SQL fixture literals bypass encryption hooks; no application key/settings.
    from sqlalchemy import text
    with factory() as db:
        db.execute(text("UPDATE workspaces SET cms_username='fixture', cms_password='fixture', platform_type=:platform, wp_username='fixture', wp_app_password='fixture', nextjs_api_url=:base WHERE id=1"),{'base':'https://cms.invalid' if cms else None,'platform':'cms_headless' if cms else 'wordpress'})
        db.commit()


@pytest.mark.parametrize('cms',[True,False])
@pytest.mark.parametrize('mode',['allowed','revoke','changed','readback'])
def test_actual_apply_state(factory,monkeypatch,cms,mode):
    # Plain fixture credentials use a narrow stand-in for key decoding only.
    import sys
    monkeypatch.setitem(sys.modules,'app.core.key_manager', SimpleNamespace(key_manager=SimpleNamespace(decrypt_value=lambda x:x)))
    configure_credentials(factory,cms)
    flags(factory)
    from app.services import internal_link_discovery as discovery
    async def target(*args,**kwargs): return ('https://a.invalid/target','ok')
    monkeypatch.setattr(discovery.link_discovery,'_verify_apply_target',target)
    content='<p>anchor text</p>'; reads=0; writes=[]
    def handler(req):
        nonlocal content,reads
        if req.method=='GET':
            reads+=1
            if reads==2 and mode=='revoke': flags(factory,enabled=False)
            body='changed' if reads==2 and mode=='changed' else content
            return httpx.Response(200,json={'_id':'post','content':body} if cms else {'id':7,'content':{'raw':body}})
        if req.url.path.endswith('/login'):
            return httpx.Response(200,json={'accessToken':'fixture'})
        writes.append(req.method)
        if mode!='readback': content=json.loads(req.content)['content']
        return httpx.Response(200,json={'success':True,'id':7})
    # Login is not under test; actual GET/PATCH/POST transport remains exercised.
    async def login(*args): return {'success':True,'token':'fixture'}
    monkeypatch.setattr(source,'cms_login',login)
    wire(monkeypatch,handler)
    if mode in ('revoke','changed'):
        with pytest.raises(HTTPException): run(discovery.link_discovery.approve_and_apply(1,workspace_id=1))
        assert writes==[]
    else:
        result=run(discovery.link_discovery.approve_and_apply(1,workspace_id=1))
        assert result['success']==(mode=='allowed')
        assert writes==['PATCH' if cms else 'POST']
    with factory() as db:
        opp=db.get(Opportunity,1)
        assert opp.status==('applied' if mode=='allowed' else 'approved')
        assert (opp.applied_at is not None)==(mode=='allowed')


def load_function(path,name,ns):
    tree=ast.parse((ROOT/path).read_text())
    node=next(n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name)
    node.decorator_list=[]
    for arg in node.args.args: arg.annotation=None
    node.returns=None
    node.args.defaults=[]
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),ns)
    return ns[name]


def workspace_guard():
    from fastapi import status
    fn = load_function(Path('middleware/auth_middleware.py'),'assert_workspace_access',dict(User=object,HTTPException=HTTPException,status=status))
    fn.__defaults__ = (None,)
    return fn


def test_route_entity_tenant_and_service_scope(factory):
    from app.services.internal_link_discovery import link_discovery
    with pytest.raises(HTTPException) as exc:
        run(link_discovery.approve_and_apply(1,workspace_id=2))
    assert exc.value.status_code==404
    ns=dict(assert_publication_admin_mfa=assert_publication_admin_mfa, assert_workspace_access=workspace_guard(), HTTPException=HTTPException,logger=logging.getLogger('fixture'))
    route=load_function(Path('api/routes/internal_links.py'),'approve_and_apply',ns)
    user=SimpleNamespace(id=5,role='admin',account_id=22,mfa_enabled=True,_session_amr=('otp',))
    with pytest.raises(HTTPException) as exc: run(route(1,user))
    assert exc.value.status_code==404


@pytest.mark.parametrize('role,mfa,amr',[('editor',True,('otp',)),('viewer',True,('otp',)),('admin',False,()),('admin',True,('pwd',)),('superadmin',True,())])
@pytest.mark.parametrize('name',['approve_and_apply','update_status','link_repair_apply'])
def test_actual_route_role_mfa_rejected(factory,role,mfa,amr,name):
    fn=load_function(Path('api/routes/internal_links.py'),name,dict(assert_publication_admin_mfa=assert_publication_admin_mfa,HTTPException=HTTPException))
    user=SimpleNamespace(role=role,mfa_enabled=mfa,_session_amr=amr)
    args=(SimpleNamespace(slugs=['source']),1,user) if name=='link_repair_apply' else (1,'approved',user) if name=='update_status' else (1,user)
    with pytest.raises(HTTPException) as exc: run(fn(*args))
    assert exc.value.status_code==403


@pytest.mark.parametrize('mode',['allowed','second_readback','revoke'])
def test_actual_batch_every_article(factory,monkeypatch,mode):
    import sys
    monkeypatch.setitem(sys.modules,'app.core.key_manager',SimpleNamespace(key_manager=SimpleNamespace(decrypt_value=lambda x:x)))
    configure_credentials(factory,True); flags(factory)
    from app.services import cms_link_repair as repair
    progress={}; writes=[]
    content={slug:'<a href="https://a.invalid/target/">anchor</a>' for slug in ('one','two')}
    async def login(*args): return {'success':True,'token':'fixture'}
    async def slugmap(*args): return {'target':'https://a.invalid/articles/target'}
    monkeypatch.setattr(repair,'cms_login',login)
    monkeypatch.setattr(repair,'get_slug_map',slugmap)
    monkeypatch.setattr(repair,'load_manual_map',lambda:{})
    monkeypatch.setattr(repair,'REPAIR_RATE_LIMIT',0)
    monkeypatch.setattr(repair,'set_repair_progress',lambda wid,payload,**kw:progress.update(payload))
    monkeypatch.setattr(repair,'get_repair_progress',lambda wid:dict(progress))
    def handler(req):
        slug=req.url.path.rsplit('/',1)[-1]
        if req.method=='GET':
            if slug=='two' and mode=='revoke': flags(factory,enabled=False)
            return httpx.Response(200,json={'_id':slug,'content':content[slug]})
        writes.append(slug)
        if mode!='second_readback' or slug!='two': content[slug]=json.loads(req.content)['content']
        return httpx.Response(200,json={'success':True})
    wire(monkeypatch,handler)
    run(repair._run_repair_guarded(1,['one','two']))
    assert writes==(['one'] if mode=='revoke' else ['one','two'])
    assert progress['links_fixed']==(2 if mode=='allowed' else 1)
    assert progress['status']==('blocked' if mode=='revoke' else 'done')
    if mode=='second_readback': assert progress['failed']==1

@pytest.mark.parametrize('active,enabled',[(False,False),(True,False),(False,True)])
def test_helper_flags_before_any_transport(factory,active,enabled):
    flags(factory,active,enabled)
    with factory() as db, pytest.raises(PublicationHeld):
        run(source.update_cms_article_content('https://cms.invalid','u','p','post','new',token='fixture',db=db,workspace_id=1,source_slug='source',expected_content='old'))


def test_service_missing_workspace_scope(factory):
    flags(factory)
    from app.services.internal_link_discovery import link_discovery
    with pytest.raises(HTTPException) as exc: run(link_discovery.approve_and_apply(1))
    assert exc.value.status_code==404


def test_actual_held_handler_returns_409(factory):
    fn=load_function(Path('api/routes/internal_links.py'),'approve_and_apply',dict(assert_publication_admin_mfa=assert_publication_admin_mfa,assert_workspace_access=workspace_guard(),HTTPException=HTTPException,logger=logging.getLogger('fixture')))
    user=SimpleNamespace(id=1,role='admin',account_id=11,mfa_enabled=True,_session_amr=('otp',))
    with pytest.raises(PublicationHeld) as exc: run(fn(1,user))
    assert exc.value.status_code==409
    with factory() as db: assert db.get(Opportunity,1).status=='approved'


def test_handler_business_failure_is_not_200(factory,monkeypatch):
    from app.services.internal_link_discovery import link_discovery
    from unittest.mock import AsyncMock
    monkeypatch.setattr(link_discovery,'approve_and_apply',AsyncMock(return_value={'success':False,'error':'provider body must stay private'}))
    fn=load_function(Path('api/routes/internal_links.py'),'approve_and_apply',dict(assert_publication_admin_mfa=assert_publication_admin_mfa,assert_workspace_access=workspace_guard(),HTTPException=HTTPException,logger=logging.getLogger('fixture')))
    user=SimpleNamespace(id=1,role='admin',account_id=11,mfa_enabled=True,_session_amr=('otp',))
    with pytest.raises(HTTPException) as exc: run(fn(1,user))
    assert exc.value.status_code==409 and exc.value.detail=='internal_link_not_applied'


def test_batch_held_before_login_and_reads(factory,monkeypatch):
    from app.services import cms_link_repair as repair
    from unittest.mock import Mock
    login=Mock(side_effect=AssertionError('must not login'))
    monkeypatch.setattr(repair,'cms_login',login)
    with pytest.raises(PublicationHeld): run(repair.apply_repairs(1,['source']))
    login.assert_not_called()


def test_read_routes_do_not_require_publication_or_admin_mfa():
    tree=ast.parse((ROOT/'api/routes/internal_links.py').read_text())
    for node in tree.body:
        if isinstance(node,ast.AsyncFunctionDef) and node.name in ('discover_links','discover_all','scan_progress','list_opportunities','link_repair_scan','link_repair_progress'):
            text=ast.unparse(node)
            assert 'assert_publication_admin_mfa' not in text and 'publication_check' not in text
