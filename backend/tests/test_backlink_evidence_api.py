"""Private router only. Synthetic TEST ONLY data; no app startup or live I/O."""
import ast
import builtins
import io
import json
import socket
import sys
from pathlib import Path
from types import SimpleNamespace as NS, ModuleType

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from app.backlink_catalog.router import create_router, MAX_BODY_BYTES
from app.backlink_catalog import evidence_api

PATH = '/api/v1/backlink-catalog/1/evidence/analyze'


def payload():
    return dict(envelope=dict(source_url='https://source.test/?secret=TESTONLY',
        final_url='https://source.test/page', target_url='https://target.test/',
        captured_at='2026-12-01T00:00:00Z', method='GET', http_status=200,
        content_type='text/html', body_complete=True, truncated=False,
        browser_rendered=False, js_required=False, login_required=False, challenge=False),
        html='<a href="https://target.test/">TESTONLY</a>')


@pytest.fixture
def env(monkeypatch):
    def deny(*a, **kw): raise AssertionError('unexpected I/O')
    for name in ('connect',): monkeypatch.setattr(socket.socket, name, deny)
    monkeypatch.setattr(socket, 'getaddrinfo', deny)
    monkeypatch.setattr(socket, 'create_connection', deny)
    state = NS(user=NS(id=7, role='admin', is_active=True, workspace_ids=[1]))
    def principal(): raise HTTPException(401, 'not_authenticated')
    def actor():
        if state.user is None: raise HTTPException(401, 'not_authenticated')
        return state.user
    # Real guard AST, with ONLY its tenant DB boundary replaced for this fixture.
    source = Path(__file__).parents[1] / 'app/middleware/auth_middleware.py'
    node = next(n for n in ast.parse(source.read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name == 'assert_workspace_access')
    scope = dict(User=object, HTTPException=HTTPException, status=NS(HTTP_403_FORBIDDEN=403))
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), 'exec'), scope)
    tenant = ModuleType('app.core.tenant')
    def same_account(w, user, db):
        if w != 1: raise HTTPException(404, 'workspace_not_found')
    tenant.assert_same_account = same_account
    monkeypatch.setitem(sys.modules, 'app.core.tenant', tenant)
    original = evidence_api.analyze_evidence
    def pure(*args):
        with monkeypatch.context() as m:
            for obj, name in ((builtins, 'open'), (io, 'open'), (socket, 'socket')):
                m.setattr(obj, name, deny)
            return original(*args)
    monkeypatch.setattr(evidence_api, 'analyze_evidence', pure)
    app = FastAPI()
    app.include_router(create_router(deny, principal, scope['assert_workspace_access']))
    app.dependency_overrides[principal] = actor
    with TestClient(app) as client: yield NS(client=client, state=state)


@pytest.mark.parametrize('role,code', [('admin',200), ('superadmin',200), ('viewer',403), ('editor',403)])
def test_roles(env, role, code):
    env.state.user.role = role
    assert env.client.post(PATH, json=payload()).status_code == code


def test_auth_workspace_and_body_cannot_grant_access(env):
    assert env.client.post(PATH.replace('/1/', '/2/'), json=payload()).status_code == 404
    env.state.user.is_active = False
    assert env.client.post(PATH, json=payload()).status_code == 401
    env.state.user = None
    assert env.client.post(PATH, json={'role':'admin','workspace_id':1}).status_code == 401


def test_serialization_and_invariants(env):
    r = env.client.post(PATH, json=payload())
    assert r.status_code == 200, r.text
    d = r.json()
    assert d['state'] == 'present_in_supplied_document'
    assert d['matches'][0]['text'] == 'TESTONLY' and d['matches'][0]['rel'] == []
    assert d['captured_at'] == '2026-12-01T00:00:00Z'
    assert d['source_url'] == 'https://source.test/' and 'secret=' not in r.text
    assert d['verification_scope'] == 'supplied_html_unverified_origin'
    assert d['live_verified'] is False and d['index_status'] == d['freshness'] == 'unknown'
    assert 'status' not in d and d['claimed_link_policy'] is None
    p = payload(); p['envelope']['captured_at'] = None; p['html'] = ''
    d = env.client.post(PATH, json=p).json()
    assert d['captured_at'] is None and d['state'] == 'unverifiable'


@pytest.mark.parametrize('key,value', [('http_status',True), ('http_status','200'),
    ('captured_at','2026-12-01'), ('captured_at','2026-12-01T00:00:00'),
    ('captured_at',123), ('captured_at','TESTONLY_SECRET'), ('method','POST'),
    ('body_complete',1), ('truncated','false'), ('browser_rendered',[]),
    ('js_required',{}), ('login_required','true'), ('challenge',0),
    ('source_url',None), ('live_verified',True)])
def test_strict_envelope(env, key, value):
    p = payload(); p['envelope'][key] = value
    r = env.client.post(PATH, json=p)
    assert r.status_code == 422 and r.json() == {'detail':'invalid_catalog_request'}


@pytest.mark.parametrize('key', ['body_complete','truncated','browser_rendered','js_required','login_required','challenge'])
def test_nullable_flags(env, key):
    p = payload(); p['envelope'][key] = None
    assert env.client.post(PATH, json=p).status_code == 200


@pytest.mark.parametrize('raw', [b'{"TESTONLY_SECRET":', b'null', b'[]', b'NaN',
    b'{"html":1,"html":2}', b'['*17+b'0'+b']'*17,
    b'['+b'0,'*500+b'0]', b'{"html":"\\ud800"}', b'\xff'])
def test_static_decoder_errors(env, raw):
    r = env.client.post(PATH, content=raw, headers={'content-type':'application/json'})
    assert r.status_code == 422 and r.json() == {'detail':'invalid_catalog_request'}


def test_limits_and_unknown_keys(env):
    for html in ('x'*512001, '界'*333334):
        p=payload(); p['html']=html
        assert env.client.post(PATH, json=p).json() == {'detail':'invalid_catalog_request'}
    p=payload(); p['role']='TESTONLY_SECRET'
    assert env.client.post(PATH,json=p).status_code == 422
    p=payload(); del p['envelope']['challenge']
    assert env.client.post(PATH,json=p).status_code == 422
    r=env.client.post(PATH,content=b'{}',headers={'content-type':'text/plain'})
    assert r.status_code == 422
    r=env.client.post(PATH,content=b'{}',headers={'content-type':'application/json','content-length':str(MAX_BODY_BYTES+1)})
    assert r.status_code == 422
    # Generator exercises streaming cap without relying on Content-Length.
    r=env.client.post(PATH,content=(b'x'*65536 for _ in range(33)),headers={'content-type':'application/json'})
    assert r.status_code == 422 and 'x'*50 not in r.text
    p=payload(); p['html']='"'*400000  # Escapes count toward HTTP cap; still valid below it.
    assert env.client.post(PATH,json=p).status_code == 200


def test_path_validation_does_not_echo(env):
    r = env.client.post(PATH.replace('/1/', '/TESTONLY_SECRET/'), json=payload())
    assert r.status_code == 422 and r.json() == {'detail':'invalid_catalog_request'}


def test_document_scope_negatives_and_url_errors(env):
    p = payload(); p['html'] = '<p>TESTONLY</p>'
    assert env.client.post(PATH,json=p).json()['state'] == 'absent_in_complete_static_document'
    p['envelope']['body_complete'] = None
    assert env.client.post(PATH,json=p).json()['state'] == 'unknown'
    p['envelope']['source_url'] = 'https://user:TESTONLY_SECRET@source.test/?secret=TESTONLY_SECRET'
    r=env.client.post(PATH,json=p)
    assert r.status_code == 200 and r.json()['reason'] == 'invalid_url'
    assert 'TESTONLY_SECRET' not in r.text


def test_actual_multiple_chunks_predecode_cap():
    import asyncio
    from app.backlink_catalog.router import body
    class Stream:
        headers = {'content-type':'application/json'}
        async def stream(self):
            for _ in range(33):
                yield b'x' * 65536
    with pytest.raises(HTTPException) as error:
        asyncio.run(body(Stream(), evidence_api.AnalyzeRequest))
    assert error.value.status_code == 422
    assert error.value.detail == 'invalid_catalog_request'


def test_escaped_http_size_is_independent_of_html_size(env):
    p=payload(); p['html']='é'*400000
    raw=json.dumps(p,ensure_ascii=True).encode()
    assert len(p['html'].encode()) < 1000000 and len(raw) > MAX_BODY_BYTES
    r=env.client.post(PATH,content=raw,headers={'content-type':'application/json'})
    assert r.status_code == 422 and r.json() == {'detail':'invalid_catalog_request'}
