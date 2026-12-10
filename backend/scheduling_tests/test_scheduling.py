from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models.database import Base
from app.models.article import Article
from app.models.workspace import Workspace
from app.models.content_planner import CPItem
from app.api.routes import articles as r
from app.middleware import auth_middleware as auth
from app.services.scheduling import capability, PUBLISH_TASK
import app.celery_app as celery


def fake():
    app = MagicMock()
    i = app.control.inspect.return_value
    i.ping.return_value = {'w': {'ok': 'pong'}}
    i.registered.return_value = {'w': [PUBLISH_TASK]}
    i.active_queues.return_value = {'w': [{'name': 'critical'}]}
    app.send_task.side_effect = lambda *a, **k: SimpleNamespace(id=k['task_id'])
    return app


@pytest.fixture
def env(tmp_path, monkeypatch):
    engine = create_engine(f'sqlite:///{tmp_path}/test.sqlite')
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(r, 'SessionLocal', factory)
    monkeypatch.setattr(__import__('sys').modules['app.models.database'], 'SessionLocal', factory)
    with factory() as db:
        db.add_all([Workspace(id=1, name='test', site_url='https://invalid.example', is_active=True, publishing_enabled=True),
                    Workspace(id=2, name='other', site_url='https://other.invalid', is_active=True, publishing_enabled=True)])
        db.add(CPItem(id=1, workspace_id=1, title='pending review', status='review'))
        db.add(Article(id='a', workspace_id=1, planner_item_id=1, title='draft', status='draft'))
        db.commit()
    app = FastAPI()
    app.include_router(r.router, prefix='/articles')
    user = SimpleNamespace(role='editor', workspace_ids=[1], account_id=1)
    app.dependency_overrides[auth.get_current_active_user] = lambda: user
    app.dependency_overrides[auth.get_current_user_or_api_key] = lambda: user
    def get_db():
        with factory() as session:
            yield session
    app.dependency_overrides[auth.get_db] = get_db
    broker = fake()
    monkeypatch.setattr(celery, 'celery_app', broker)
    yield TestClient(app), factory, broker, user
    engine.dispose()


def time():
    return (datetime.now(timezone(timedelta(hours=7))) + timedelta(hours=1)).isoformat()


def unchanged(factory):
    with factory() as db:
        a = db.get(Article, 'a')
        assert (a.status, a.scheduled_at, a.celery_task_id) == ('draft', None, None)
        assert db.get(CPItem, 1).status == 'review'


@pytest.mark.parametrize('value', ['bad', '2099-01-01T10:00:00', '2020-01-01T10:00:00+07:00'])
def test_invalid_time(env, value):
    c, db, broker, _ = env
    assert c.post('/articles/schedule', json={'article_id': 'a', 'scheduled_at': value}).status_code == 422
    broker.send_task.assert_not_called()
    unchanged(db)


@pytest.mark.parametrize('failure', ['empty', 'unreachable', 'split', 'wrong_task', 'wrong_queue'])
def test_missing_worker(env, failure):
    c, db, broker, _ = env
    i = broker.control.inspect.return_value
    if failure == 'empty': i.ping.return_value = {}
    if failure == 'unreachable': i.ping.side_effect = ConnectionError('secret')
    if failure == 'split': i.active_queues.return_value = {'other': [{'name': 'critical'}]}
    if failure == 'wrong_task': i.registered.return_value = {'w': ['bl3_evidence']}
    if failure == 'wrong_queue': i.active_queues.return_value = {'w': [{'name': 'bl3_evidence'}]}
    response = c.post('/articles/schedule', json={'article_id': 'a', 'scheduled_at': time()})
    assert response.status_code == 503 and 'secret' not in response.text
    broker.send_task.assert_not_called()
    unchanged(db)


def test_dispatch_failure(env):
    c, db, broker, _ = env
    broker.send_task.side_effect = ConnectionError('private broker url')
    res = c.post('/articles/schedule', json={'article_id': 'a', 'scheduled_at': time()})
    assert res.status_code == 503 and res.json()['detail']['code'] == 'SCHEDULE_DISPATCH_UNKNOWN'
    unchanged(db)


@pytest.mark.parametrize('v2', [False, True])
def test_success_readback_idempotency(env, v2):
    c, db, broker, _ = env
    at = time()
    url = '/articles/a/schedule?workspace_id=1' if v2 else '/articles/schedule'
    body = {'article_id': 'a', 'scheduled_at': at}
    response = c.post(url, json=body)
    assert response.status_code == 200, response.text
    receipt = response.json()
    assert receipt['status'] == 'scheduled' and receipt['dispatch_status'] == 'queued'
    assert receipt['scheduled_at'].endswith('+00:00')
    readback = c.get('/articles/article/a').json()['article']
    for key in ('article_id', 'status', 'scheduled_at', 'celery_task_id', 'dispatch_status'):
        assert readback[key] == receipt[key]
    assert c.post(url, json=body).json()['celery_task_id'] == receipt['celery_task_id']
    assert broker.send_task.call_count == 1
    assert broker.send_task.call_args.kwargs['queue'] == 'critical'
    with db() as session:
        assert session.get(CPItem, 1).status == 'review'


@pytest.mark.parametrize('held', ['permission', 'inactive', 'role', 'scope'])
def test_gates_before_worker(env, held):
    c, db, broker, user = env
    if held in ('permission', 'inactive'):
        with db() as session:
            ws = session.get(Workspace, 1)
            if held == 'permission': ws.publishing_enabled = False
            else: ws.is_active = False
            session.commit()
    elif held == 'role': user.role = 'viewer'
    else: user.workspace_ids = [2]
    assert c.post('/articles/schedule', json={'article_id': 'a', 'scheduled_at': time()}).status_code in (400, 403, 409)
    broker.control.inspect.assert_not_called()
    broker.send_task.assert_not_called()
    unchanged(db)


def test_capability_read_only(env):
    c, db, broker, user = env
    response = c.get('/articles/scheduling-capability?workspace_id=1')
    assert response.json() == dict(ready=True, code='PUBLISH_WORKER_READY', task=PUBLISH_TASK, queue='critical')
    user.workspace_ids = [2]
    assert c.get('/articles/scheduling-capability?workspace_id=1').status_code == 403
    broker.send_task.assert_not_called()
    unchanged(db)


def test_commit_failure_revokes_and_rolls_back(env, monkeypatch):
    c, factory, broker, _ = env
    original = factory.class_.commit
    def fail(self):
        if any(isinstance(obj, Article) and obj.status == 'scheduled' for obj in self.dirty):
            raise RuntimeError('commit failed')
        return original(self)
    monkeypatch.setattr(factory.class_, 'commit', fail)
    response = c.post('/articles/schedule', json={'article_id': 'a', 'scheduled_at': time()})
    assert response.status_code == 503
    assert response.json()['detail']['code'] == 'SCHEDULE_CONFIRMATION_UNKNOWN'
    broker.control.revoke.assert_called_once()
    unchanged(factory)


def test_cross_tenant_v2_and_unauthenticated(env):
    c, factory, broker, user = env
    user.account_id = 999
    assert c.post('/articles/a/schedule?workspace_id=1', json={'scheduled_at': time()}).status_code == 404
    assert c.get('/articles/scheduling-capability?workspace_id=1').status_code == 404
    broker.control.inspect.assert_not_called()
    unchanged(factory)
    def unauthenticated():
        raise HTTPException(401)
    c.app.dependency_overrides[auth.get_current_active_user] = unauthenticated
    assert c.post('/articles/schedule', json={'article_id': 'a', 'scheduled_at': time()}).status_code == 401
    unchanged(factory)


@pytest.mark.parametrize('path,body', [
    ('/articles/a/schedule?workspace_id=1', {'scheduled_at': '2099-01-01T10:00:00'}),
    ('/articles/bulk?workspace_id=1', {'action': 'schedule', 'article_ids': ['a'], 'scheduled_at': '2099-01-01T10:00:00+07:00'}),
    ('/articles/bulk-smart-schedule?workspace_id=1', {'article_ids': ['a'], 'start_date': '2099-01-01'}),
])
def test_other_schedule_entrypoints_fail_closed(env, path, body):
    c, factory, broker, _ = env
    broker.control.inspect.return_value.ping.return_value = {}
    result = c.post(path, json=body)
    if '/a/schedule?' in path:
        assert result.status_code == 422
    elif '/bulk?' in path:
        assert result.json()['results']['success'] == []
        assert result.json()['results']['errors']
    else:
        assert result.json()['scheduled_count'] == 0
    unchanged(factory)
    broker.send_task.assert_not_called()


def test_generic_status_cannot_forge_schedule(env):
    c, factory, broker, _ = env
    result = c.patch('/articles/article/a/status', json={'status': 'scheduled'})
    assert result.status_code == 409
    unchanged(factory)
    broker.send_task.assert_not_called()
