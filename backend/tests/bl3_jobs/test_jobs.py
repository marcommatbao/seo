"""Private SQLite + actual guarded router; never import app.main/config/database."""
import asyncio
import ast
import importlib.util
import sys
import socket
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace, ModuleType

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, event, text, select, update, delete, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError

from app.backlink_catalog import fetch_service as s, fetch_worker as w, fetch_router as r
from app.backlink_catalog.fetch_models import metadata, TABLES, Job, Capture, Outbox
from app.backlink_catalog.fetch_contracts import JobRequest
from app.backlink_catalog.evidence_contracts import CaptureEnvelope
from app.backlink_catalog.evidence_parser import analyze_evidence
from app.backlink_catalog.router import create_router
from app.backlink_catalog.safe_fetch import _Session

SOURCE = 'https://source.example/page'
TARGET = 'https://target.example/path?edition=A&edition=B'


def request(key='test', **changes):
    return JobRequest.model_validate(dict(source_url=SOURCE, target_url=TARGET,
        terms_reviewed=True, idempotency_key=key, **changes))


def result():
    return analyze_evidence(CaptureEnvelope(SOURCE, SOURCE, TARGET,
        datetime.now(timezone.utc), method='GET', http_status=200, content_type='text/html',
        body_complete=True, truncated=False, browser_rendered=False),
        '<a href="https://target.example/path?edition=A&amp;edition=B">yes</a>')


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def deny(*a, **kw):
        raise AssertionError('unexpected external IO')
    monkeypatch.setattr(socket, 'getaddrinfo', deny)
    monkeypatch.setattr(socket, 'create_connection', deny)
    monkeypatch.setattr(_Session, 'request', deny)
    monkeypatch.setattr(r, 'send_job', deny)


@pytest.fixture
def factory(tmp_path):
    engine = create_engine('sqlite:///' + str(tmp_path / 'private.sqlite'))
    @event.listens_for(engine, 'connect')
    def fk(conn, _):
        conn.execute('PRAGMA foreign_keys=ON')
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE workspaces (id INTEGER PRIMARY KEY, account_id INTEGER, is_active BOOLEAN)'))
        conn.execute(text('CREATE TABLE users (id INTEGER PRIMARY KEY, account_id INTEGER, is_active BOOLEAN, role TEXT)'))
        conn.execute(text('CREATE TABLE accounts (id INTEGER PRIMARY KEY, status TEXT, trial_ends_at TEXT, paid_until TEXT)'))
        conn.execute(text("INSERT INTO accounts VALUES (1,'active',NULL,NULL),(2,'active',NULL,NULL)"))
        conn.execute(text('INSERT INTO workspaces VALUES (1,1,0),(2,2,1)'))
        conn.execute(text("INSERT INTO users VALUES (7,1,1,'admin'),(8,2,1,'admin')"))
    metadata.create_all(engine, tables=TABLES)
    yield sessionmaker(bind=engine)
    engine.dispose()


def admit(factory, key='test', workspace=1, actor=7, now=None):
    with factory() as db:
        job = s.admit(db, workspace, actor, request(key), now=now)
        job_id = job.id
        db.commit()
        return job_id


def test_atomic_outbox_idempotency_actor_history_and_tamper(factory):
    job_id = admit(factory)
    with factory() as db:
        assert db.get(Outbox, job_id) is not None
        repeat = s.admit(db, 1, 99, request())
        assert repeat.id == job_id and repeat.actor_id == 7
        db.commit()
        changed = request().model_copy(update={'target_url': 'https://other.example/'})
        with pytest.raises(s.Conflict, match='idempotency_payload_conflict'):
            s.admit(db, 1, 7, changed)
        db.rollback()
    assert admit(factory, workspace=2, actor=8) != job_id


def test_rollback_admission_leaves_no_job_or_outbox(factory):
    with factory() as db:
        s.admit(db, 1, 7, request())
        db.rollback()
        assert db.scalar(select(func.count()).select_from(Job)) == 0
        assert db.scalar(select(func.count()).select_from(Outbox)) == 0


def test_active_cap_and_hourly_rate_are_durable(factory):
    for i in range(3):
        admit(factory, str(i))
    with factory() as db:
        with pytest.raises(s.Conflict, match='evidence_active_limit'):
            s.admit(db, 1, 7, request('fourth'))
        db.rollback()
        db.execute(update(Job).values(state='cancelled'))
        db.commit()
    for i in range(3, 10):
        job_id = admit(factory, str(i))
        with factory() as db:
            s.cancel(db, 1, job_id)
            db.commit()
    with factory() as db:
        with pytest.raises(s.Conflict, match='evidence_rate_limit'):
            s.admit(db, 1, 7, request('eleventh'))
        db.rollback()


def test_dispatch_failure_persists_queued_and_repair_only_ids(factory):
    job_id = admit(factory)
    def fail(_):
        raise RuntimeError('broker secret')
    with factory() as db:
        assert s.dispatch_pending(db, 1, fail) == {'examined': 1, 'dispatched': 0}
        assert db.get(Job, job_id).state == 'queued'
        assert db.get(Outbox, job_id).sent_at is None
        sent = []
        assert s.dispatch_pending(db, 1, sent.append)['dispatched'] == 1
        assert sent == [job_id]


def test_claim_duplicate_stale_result_and_attempt_limit(factory):
    job_id = admit(factory)
    with factory() as db:
        assert s.claim(db, job_id, now=100).attempts == 1
        assert s.claim(db, job_id, now=101) is None
        assert s.claim(db, job_id, now=160).attempts == 2
        assert not s.finish(db, job_id, 1, asdict(result()), now=161)
        assert s.claim(db, job_id, now=220).attempts == 3
        assert s.claim(db, job_id, now=280) is None
        assert db.get(Job, job_id).state == 'failed'
        assert db.get(Job, job_id).reason == 'attempt_limit'


@pytest.mark.parametrize('action', ['cancel', 'revoke'])
def test_cancel_and_revoke_win_running_completion(factory, action):
    job_id = admit(factory)
    with factory() as db:
        s.claim(db, job_id, now=100)
        getattr(s, action)(db, 1, job_id)
        db.commit()
        assert not s.finish(db, job_id, 1, asdict(result()), now=101)
        assert db.scalar(select(func.count()).select_from(Capture)) == 0
        assert db.get(Job, job_id).state == 'cancelled'


def test_capture_once_immutable_db_and_orm(factory):
    job_id = admit(factory)
    with factory() as db:
        s.claim(db, job_id, now=100)
        assert s.finish(db, job_id, 1, asdict(result()), now=101)
        assert not s.finish(db, job_id, 1, asdict(result()), now=102)
        capture = db.scalar(select(Capture))
        view = s.capture_view(capture).model_dump(mode='json')
        assert view['transport_method'] == 'dns_pinned_http/v1'
        assert view['result']['live_verified'] is False
        assert 'edition=' not in str(view)
        assert len(view['result']['matches']) == 1
        capture.result = {}
        with pytest.raises(ValueError, match='immutable_evidence_capture'):
            db.flush()
        db.rollback()
        with pytest.raises(IntegrityError):
            db.execute(update(Capture).values(result={}))
        db.rollback()
        with pytest.raises(IntegrityError):
            db.execute(delete(Capture))
        db.rollback()


def test_worker_exact_query_inactive_workspace_and_readback(factory):
    job_id = admit(factory)
    calls = []
    async def fetch(source, target, policy):
        calls.append((source, target, policy.terms_reviewed))
        return result()
    w.execute(job_id, factory, fetch=fetch)
    w.execute(job_id, factory, fetch=fetch)
    assert calls == [(SOURCE, TARGET, True)]
    with factory() as db:
        assert s.view(db, db.get(Job, job_id)).capture_id is not None
        assert db.get(Job, job_id).state == 'succeeded'


@pytest.mark.parametrize('sql', ["UPDATE users SET is_active=0 WHERE id=7",
    "UPDATE users SET role='viewer' WHERE id=7", 'UPDATE users SET account_id=2 WHERE id=7',
    "UPDATE accounts SET status='suspended' WHERE id=1",
    "UPDATE accounts SET paid_until='2000-01-01' WHERE id=1",
    'DELETE FROM users WHERE id=7'])
def test_worker_rechecks_authorization(factory, sql):
    job_id = admit(factory)
    with factory() as db:
        db.execute(text(sql))
        db.commit()
    async def forbidden(*a):
        pytest.fail('fetch must not run')
    w.execute(job_id, factory, fetch=forbidden)
    with factory() as db:
        assert db.get(Job, job_id).reason == 'authorization_revoked'


def test_worker_post_fetch_revocation_and_failure(factory):
    job_id = admit(factory)
    async def fetch(*a):
        with factory() as db:
            db.execute(text('UPDATE users SET is_active=0 WHERE id=7'))
            db.commit()
        return result()
    w.execute(job_id, factory, fetch=fetch)
    with factory() as db:
        assert db.get(Job, job_id).state == 'failed'
        assert db.scalar(select(func.count()).select_from(Capture)) == 0


@pytest.mark.parametrize('mode', ['unverifiable', 'exception', 'cancel'])
def test_worker_controlled_outcomes(factory, mode):
    job_id = admit(factory)
    async def fetch(*a):
        if mode == 'exception':
            raise RuntimeError('private URL and secret must not escape')
        if mode == 'cancel':
            with factory() as db:
                s.cancel(db, 1, job_id)
                db.commit()
            return result()
        return analyze_evidence(CaptureEnvelope(SOURCE, SOURCE, TARGET), None)
    w.execute(job_id, factory, fetch=fetch)
    with factory() as db:
        job = db.get(Job, job_id)
        assert job.state == {'unverifiable':'unverifiable','exception':'failed','cancel':'cancelled'}[mode]
        assert 'secret' not in str(s.view(db, job))
        assert db.scalar(select(func.count()).select_from(Capture)) == (1 if mode == 'unverifiable' else 0)


def test_expired_lease_cannot_finish(factory):
    job_id = admit(factory)
    with factory() as db:
        s.claim(db, job_id, now=100)
        assert not s.finish(db, job_id, 1, asdict(result()), now=160)


def test_concurrent_admission_sqlite_serializes_cap(factory):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    barrier = Barrier(6)
    def submit(i):
        barrier.wait(timeout=10)
        try:
            return admit(factory, str(i))
        except s.Conflict as exc:
            assert str(exc) == 'evidence_active_limit'
            return None
    with ThreadPoolExecutor(max_workers=6) as pool:
        ids = list(pool.map(submit, range(6)))
    assert len([i for i in ids if i]) == 3


@pytest.mark.parametrize('field,value', [('source_url',SOURCE+'?x=1'), ('source_url',SOURCE+'#x'),
    ('source_url','http://127.0.0.1/'), ('target_url','https://user:password@target.example/'),
    ('target_url',TARGET+'&access_token=private'), ('target_url',TARGET+'&API_KEY=private'),
    ('terms_reviewed',False), ('terms_reviewed',1), ('terms_reviewed','true')])
def test_preflight_privacy_and_affirmative_terms(field, value):
    data = request().model_dump()
    data[field] = value
    with pytest.raises(ValidationError):
        JobRequest.model_validate(data)


def test_fk_workspace_and_cross_workspace_capture(factory):
    with factory() as db:
        with pytest.raises(IntegrityError):
            s.admit(db, 99, 7, request())
        db.rollback()
    job_id = admit(factory)
    with factory() as db:
        db.add(Capture(id='x', job_id=job_id, workspace_id=2, actor_id=7, stored_at=1, result={}))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


@pytest.fixture
def api(factory, monkeypatch):
    identity = SimpleNamespace(id=7, role='admin', is_active=True, account_id=1)
    def principal():
        return identity
    # Execute the real guard function, replacing only its tenant DB boundary
    # with a lookup against this private SQLite database.
    source = Path(__file__).resolve().parents[2] / 'app/middleware/auth_middleware.py'
    node = next(n for n in ast.parse(source.read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name == 'assert_workspace_access')
    scope = dict(User=object, HTTPException=HTTPException,
                 status=SimpleNamespace(HTTP_403_FORBIDDEN=403))
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), 'exec'), scope)
    tenant = ModuleType('app.core.tenant')
    def same_account(workspace_id, user, unused):
        with factory() as db:
            account = db.execute(text('SELECT account_id FROM workspaces WHERE id=:id'),
                                 {'id':workspace_id}).scalar()
        if account is None or account != user.account_id:
            raise HTTPException(404, 'workspace_not_found')
    tenant.assert_same_account = same_account
    monkeypatch.setitem(sys.modules, 'app.core.tenant', tenant)
    def db_dependency():
        with factory() as db:
            yield db
    # Patch default dispatch callable before create_router, without loading Celery.
    monkeypatch.setattr(s, 'dispatch_pending', lambda *a: {'examined': 0, 'dispatched': 0})
    app = FastAPI()
    app.include_router(create_router(db_dependency, principal, scope['assert_workspace_access']))
    with TestClient(app) as client:
        yield client, identity


def test_actual_router_roles_idor_strict_body_and_actor(api, factory):
    client, identity = api
    base = '/api/v1/backlink-catalog/1/evidence'
    response = client.post(base+'/jobs', json=request().model_dump())
    assert response.status_code == 200, response.text
    value = response.json()
    assert value['actor_id'] == 7 and value['state'] == 'queued'
    assert client.get(base+'/jobs/'+value['id']).json() == value
    assert client.get(base+'/jobs').json() == [value]
    assert client.get(base+'/captures').json() == []
    assert client.post(base+'/jobs', json={**request().model_dump(),'actor_id':99}).status_code == 422
    assert client.post(base+'/jobs', content='{"terms_reviewed":true,"terms_reviewed":false}',
                       headers={'content-type':'application/json'}).status_code == 422
    for role in ('viewer', 'editor'):
        identity.role = role
        assert client.get(base+'/jobs').status_code == 200
        assert client.post(base+'/jobs', json=request().model_dump()).status_code == 403
        assert client.post(base+'/jobs/'+value['id']+'/cancel').status_code == 403
        assert client.post(base+'/jobs/dispatch-pending').status_code == 403
    identity.role = 'admin'
    identity.account_id = 2
    assert client.get(base+'/jobs/'+value['id']).status_code == 404
    other = base.replace('/1/', '/2/')
    assert client.get(other+'/jobs/'+value['id']).status_code == 404
    assert client.post(other+'/jobs/'+value['id']+'/cancel').status_code == 404
    identity.is_active = False
    assert client.get(other+'/jobs').status_code == 401


def test_actual_router_capture_readback_and_tenant_scope(api, factory):
    client, identity = api
    job_id = admit(factory)
    async def fetch(*args):
        return result()
    w.execute(job_id, factory, fetch=fetch)
    base = '/api/v1/backlink-catalog/1/evidence'
    value = client.get(base+'/jobs/'+job_id).json()
    capture_id = value['capture_id']
    identity.role = 'viewer'
    capture = client.get(base+'/captures/'+capture_id)
    assert capture.status_code == 200, capture.text
    assert capture.json()['result']['state'] == 'present_in_supplied_document'
    assert client.get(base+'/captures').json() == [capture.json()]
    identity.account_id = 2
    assert client.get(base.replace('/1/','/2/')+'/captures/'+capture_id).status_code == 404


def test_task_registration_is_explicit_only():
    calls = []
    class App:
        def task(self, **kwargs):
            calls.append(kwargs)
            return lambda fn: fn
    w.register_tasks(App())
    assert len(calls) == 1
    assert calls[0]['name'] == 'app.backlink_catalog.fetch_worker.run_job'
    assert calls[0]['time_limit'] < s.LEASE_SECONDS


def test_migration_opt_in_idempotent_and_no_external_table_create(factory):
    path = Path(__file__).resolve().parents[2] / 'migrations/009_backlink_evidence_jobs.py'
    spec = importlib.util.spec_from_file_location('evidence_migration', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with factory().bind.begin() as conn:
        module.run_migration(conn)
        module.run_migration(conn)
    assert [t.name for t in TABLES] == ['bl_fetch_admission','bl_fetch_jobs','bl_fetch_outbox','bl_fetch_captures','bl_fetch_schedules']


def schedule_request(**changes):
    from app.backlink_catalog.fetch_contracts import ScheduleRequest
    return ScheduleRequest(source_url=SOURCE, target_url=TARGET, terms_reviewed=True, **changes)


def make_schedule(factory, enabled=True, now=100):
    with factory() as db:
        row = s.create_schedule(db, 1, 7, schedule_request(enabled=enabled), now)
        sid = row.id
        db.commit()
    return sid


def test_schedule_defaults_validation_and_disabled_tick(factory, monkeypatch):
    from app.backlink_catalog.fetch_models import Schedule
    for interval in (1, 3600, 86399, True, 31536001):
        with pytest.raises(ValidationError):
            schedule_request(interval_seconds=interval)
    with factory() as db:
        row = s.create_schedule(db, 1, 7, schedule_request(), 100)
        assert row.enabled is False and row.next_due == 86500
        db.commit()
    monkeypatch.delenv('BL3_PERIODIC_TICK_ENABLED', raising=False)
    def deny(*a):
        pytest.fail('disabled tick accessed dependency')
    assert s.tick(deny, deny, deny) == dict(examined=0, admitted=0)


def test_schedule_api_scope_cas_and_consent(api):
    client, identity = api
    base = '/api/v1/backlink-catalog/1/evidence/schedules'
    response = client.post(base, json=schedule_request().model_dump(exclude={'idempotency_key'}))
    assert response.status_code == 200
    row = response.json()
    assert not row['enabled'] and row['version'] == 1
    patch = dict(expected_version=1, enabled=True, terms_reviewed=True)
    assert client.patch(base+'/'+row['id'], json=patch).json()['version'] == 2
    assert client.patch(base+'/'+row['id'], json=patch).status_code == 409
    patch['expected_version'] = 2
    patch['terms_reviewed'] = False
    assert client.patch(base+'/'+row['id'], json=patch).status_code == 409
    identity.account_id = 2
    assert client.patch(base.replace('/1/', '/2/')+'/'+row['id'], json=patch).status_code == 404
    identity.account_id = 1
    for role in ('viewer', 'editor'):
        identity.role = role
        assert client.get(base).status_code == 403
        assert client.post(base, json={}).status_code == 403


def test_tick_slots_dedupe_backoff_and_caps(factory, monkeypatch):
    from app.backlink_catalog.fetch_models import Schedule
    monkeypatch.setenv('BL3_PERIODIC_TICK_ENABLED', 'true')
    sid = make_schedule(factory)
    sent = []
    assert s.tick(factory, sent.append, w.authorized, 86500)['admitted'] == 1
    assert s.tick(factory, sent.append, w.authorized, 86500)['admitted'] == 0
    with factory() as db:
        job = db.scalar(select(Job))
        assert job.idempotency_key == f'schedule:{sid}:1:86500'
        assert db.get(Schedule, sid).next_due == 172900
    # Three active jobs cap: failed admission keeps original slot and backs off.
    admit(factory, 'extra1', now=86500)
    admit(factory, 'extra2', now=86500)
    assert s.tick(factory, sent.append, w.authorized, 172900)['admitted'] == 0
    with factory() as db:
        row = db.get(Schedule, sid)
        assert row.next_due == 172900 and row.retry_after == 176500
    assert s.tick(factory, sent.append, w.authorized, 172901)['examined'] == 0


@pytest.mark.parametrize('phase', ['before', 'after'])
def test_schedule_worker_revocation(factory, monkeypatch, phase):
    from app.backlink_catalog.fetch_models import Schedule
    monkeypatch.setenv('BL3_PERIODIC_TICK_ENABLED', 'true')
    sid = make_schedule(factory)
    s.tick(factory, lambda _: None, w.authorized, 86500)
    with factory() as db:
        job_id = db.scalar(select(Job.id))
    def revoke():
        with factory() as db:
            db.execute(update(Schedule).where(Schedule.id == sid).values(enabled=False, version=2))
            db.commit()
    calls = []
    async def fetch(*args):
        calls.append(args)
        revoke()
        return result()
    if phase == 'before':
        revoke()
    w.execute(job_id, factory, fetch=fetch)
    assert len(calls) == (phase == 'after')
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Capture)) == 0
        assert db.get(Job, job_id).reason == 'authorization_revoked'


@pytest.mark.parametrize('sql', ["UPDATE users SET is_active=0 WHERE id=7",
    "UPDATE accounts SET paid_until='2000-01-01' WHERE id=1"])
def test_tick_disables_expired_actor_account(factory, monkeypatch, sql):
    from app.backlink_catalog.fetch_models import Schedule
    monkeypatch.setenv('BL3_PERIODIC_TICK_ENABLED', 'true')
    sid = make_schedule(factory)
    with factory() as db:
        db.execute(text(sql))
        db.commit()
    assert s.tick(factory, lambda _: pytest.fail('send'), w.authorized, 86500)['admitted'] == 0
    with factory() as db:
        assert not db.get(Schedule, sid).enabled


def test_tick_bounded_batch_and_registration(factory, monkeypatch):
    monkeypatch.setenv('BL3_PERIODIC_TICK_ENABLED', 'true')
    for _ in range(22):
        make_schedule(factory)
    assert s.tick(factory, lambda _: None, w.authorized, 86500)['examined'] == 20
    calls = []
    class App:
        conf = SimpleNamespace(beat_schedule={})
        def task(self, **kw):
            calls.append(kw['name'])
            return lambda fn: fn
    app = App()
    w.register_tasks(app)
    assert len(calls) == 2
    assert app.conf.beat_schedule['bl3-periodic-tick']['options']['queue'] == 'low_priority'


def test_evidence_startup_flags_order_redaction(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    def load(name):
        spec = importlib.util.spec_from_file_location(name, root / (name+'.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    launcher, runner = load('deploy_start'), load('deploy_migrations')
    monkeypatch.setitem(sys.modules, 'deploy_migrations', runner)
    for key in ('APPLY_BACKLINK_EVIDENCE_MIGRATION', 'APPLY_WORKSPACE_PUBLICATION_MIGRATION', 'DATABASE_URL'):
        monkeypatch.delenv(key, raising=False)
    calls = []
    monkeypatch.setattr(launcher.os, 'execv', lambda *a: calls.append('exec'))
    launcher.main()
    assert calls == ['exec']
    monkeypatch.setenv('APPLY_BACKLINK_EVIDENCE_MIGRATION', 'true')
    with pytest.raises(SystemExit, match='details suppressed'):
        launcher.main()
    monkeypatch.setattr(runner, 'startup_publication_008', lambda: calls.append('008'))
    monkeypatch.setattr(runner, 'startup_evidence_009', lambda: calls.append('009'))
    monkeypatch.setenv('APPLY_WORKSPACE_PUBLICATION_MIGRATION', 'true')
    calls.clear()
    launcher.main()
    assert calls == ['008', '009', 'exec']


@pytest.mark.parametrize('failure', [None, 'ddl', 'check', 'dialect'])
def test_evidence_startup_fake_transaction_dispose(monkeypatch, failure):
    import sqlalchemy as sa
    from contextlib import contextmanager
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location('evidence_runner', root / 'deploy_migrations.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    calls = []
    class Connection:
        default_schema_name = 'public'
        def get_table_names(self, **kw):
            return ['workspaces']
        def execute(self, sql, params=None):
            calls.append(str(sql))
            return SimpleNamespace(scalar_one=lambda: True)
    class Engine:
        dialect = SimpleNamespace(name='sqlite' if failure == 'dialect' else 'postgresql')
        @contextmanager
        def begin(self):
            calls.append('begin')
            try:
                yield Connection()
            except Exception:
                calls.append('rollback')
                raise
            else:
                calls.append('commit')
        def dispose(self):
            calls.append('dispose')
    monkeypatch.setenv('DATABASE_URL', 'postgresql://synthetic.invalid/test')
    monkeypatch.setattr(sa, 'create_engine', lambda *a, **k: Engine())
    monkeypatch.setattr(sa, 'inspect', lambda c: c)
    def check(c):
        calls.append('check')
        if failure == 'check':
            raise RuntimeError('SECRET')
    monkeypatch.setattr(runner, 'check_evidence_009', check)
    original = runner.importlib.util.spec_from_file_location
    def fake_spec(name, path):
        spec = original(name, path)
        def execute(module):
            def run(c):
                calls.append('009')
                if failure == 'ddl':
                    raise RuntimeError('SECRET')
            module.run_migration = run
        spec.loader = SimpleNamespace(exec_module=execute, create_module=lambda spec: None)
        return spec
    monkeypatch.setattr(runner.importlib.util, 'spec_from_file_location', fake_spec)
    if failure:
        with pytest.raises(ValueError, match='^Evidence startup migration failed; details suppressed.$'):
            runner.startup_evidence_009()
        assert 'commit' not in calls
    else:
        runner.startup_evidence_009()
        assert calls.index('009') < calls.index('check') < calls.index('commit')
        assert any("lock_timeout = '5s'" in c for c in calls)
        assert any("statement_timeout = '30s'" in c for c in calls)
    assert calls[-1] == 'dispose'


@pytest.mark.parametrize('missing', [None, 'terms_reviewed', 'index', 'fk', 'trigger'])
def test_evidence_schema_readback_private_metadata(factory, monkeypatch, missing):
    import sqlalchemy as sa
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location('readback_runner', root / 'deploy_migrations.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    with factory().bind.connect() as conn:
        inspector = sa.inspect(conn)
        class Inspector:
            def get_columns(self, table, **kw):
                return [c for c in inspector.get_columns(table)
                        if not (missing == 'terms_reviewed' and c['name'] == missing)]
            def get_indexes(self, table, **kw):
                return [] if missing == 'index' else inspector.get_indexes(table)
            def get_foreign_keys(self, table, **kw):
                return [] if missing == 'fk' else inspector.get_foreign_keys(table)
            def get_pk_constraint(self, table, **kw):
                return inspector.get_pk_constraint(table)
            def get_unique_constraints(self, table, **kw):
                return inspector.get_unique_constraints(table)
        monkeypatch.setattr(sa, 'inspect', lambda c: Inspector())
        fake = SimpleNamespace(execute=lambda sql: SimpleNamespace(scalar_one=lambda: missing != 'trigger'))
        if missing:
            with pytest.raises(ValueError, match='Evidence schema mismatch'):
                runner.check_evidence_009(fake)
        else:
            runner.check_evidence_009(fake)


def test_tick_hourly_cap_and_skipped_backlog(factory, monkeypatch):
    from app.backlink_catalog.fetch_models import Schedule
    monkeypatch.setenv('BL3_PERIODIC_TICK_ENABLED', 'true')
    sid = make_schedule(factory)
    for i in range(10):
        jid = admit(factory, str(i), now=86500)
        with factory() as db:
            s.cancel(db, 1, jid)
            db.commit()
    assert s.tick(factory, lambda _: None, w.authorized, 86500)['admitted'] == 0
    with factory() as db:
        assert db.get(Schedule, sid).next_due == 86500
    assert s.tick(factory, lambda _: None, w.authorized, 86500+86400*4)['admitted'] == 1
    with factory() as db:
        assert db.get(Schedule, sid).next_due == 86500+86400*5
        assert db.scalar(select(func.count()).select_from(Job)) == 11


@pytest.mark.parametrize('url', [None, 'sqlite:///:memory:', 'invalid secret URL'])
def test_evidence_startup_no_dsn_bad_dialect_redacted(monkeypatch, url):
    import sqlalchemy as sa
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location('no_dsn_runner', root / 'deploy_migrations.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    if url is None:
        monkeypatch.delenv('DATABASE_URL', raising=False)
    else:
        monkeypatch.setenv('DATABASE_URL', url)
    monkeypatch.setattr(sa, 'create_engine', lambda *a, **k: pytest.fail('unexpected engine'))
    with pytest.raises(ValueError, match='^Evidence startup migration failed; details suppressed.$'):
        runner.startup_evidence_009()
