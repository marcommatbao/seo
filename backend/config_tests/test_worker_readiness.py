"""Offline service contract: no Settings, dotenv, DB, broker or app.main."""
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock
import socket

import pytest

spec = importlib.util.spec_from_file_location(
    'isolated_worker_readiness', Path(__file__).resolve().parents[1] / 'app/services/worker_readiness.py')
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def deny(*a, **kw):
        pytest.fail('unexpected network')
    monkeypatch.setattr(socket, 'create_connection', deny)
    monkeypatch.setattr(socket, 'getaddrinfo', deny)


def fake(tasks=None, queues=None, pong=None):
    app = MagicMock()
    inspector = app.control.inspect.return_value
    inspector.ping.return_value = {'w': {'ok': 'pong'}} if pong is None else pong
    inspector.registered.return_value = {'w': [s.RUN_JOB]} if tasks is None else tasks
    inspector.active_queues.return_value = {'w': [{'name': 'low_priority'}]} if queues is None else queues
    return app, inspector


def test_missing_app():
    result = s.inspect_worker_readiness(None)
    assert result['reason_code'] == 'not_configured'
    assert result['status'] == 'unknown' and result['workers'] == []


def test_idle_ready_bounded_control_only():
    app, inspector = fake()
    result = s.inspect_worker_readiness(app)
    assert result['reason_code'] == 'ready'
    assert result['worker_count'] == 1 and result['workers'] == ['w']
    assert result['capabilities']['beat'] == 'not_verified'
    assert app.control.inspect.call_args.kwargs['timeout'] == 2
    connection = app.connection_for_write.return_value.__enter__.return_value
    connection.ensure_connection.assert_called_once_with(max_retries=0, timeout=2)
    assert [c[0] for c in inspector.method_calls] == ['ping', 'registered', 'active_queues']
    app.send_task.assert_not_called()


@pytest.mark.parametrize('pong', [{}, {'w': {}}, {'w': {'error': 'no'}}])
def test_no_pong(pong):
    app, inspector = fake(pong=pong)
    assert s.inspect_worker_readiness(app)['reason_code'] == 'no_workers'
    inspector.registered.assert_not_called()


@pytest.mark.parametrize('tasks,queues', [
    ({'w': []}, {'w': [{'name': 'low_priority'}]}),
    ({'w': [s.RUN_JOB]}, {'w': [{'name': 'default'}]}),
    ({'w': [s.RUN_JOB]}, {}),
    ({'w': [s.RUN_JOB]}, {'other': [{'name': 'low_priority'}]}),
    ({'other': [s.RUN_JOB]}, {'w': [{'name': 'low_priority'}]}),
])
def test_missing_or_split_evidence(tasks, queues):
    app, _ = fake(tasks, queues, {'w': {'ok': 'pong'}, 'other': {'ok': 'pong'}})
    result = s.inspect_worker_readiness(app)
    assert result['reason_code'] == 'ready_partial' and result['status'] == 'warning'
    assert not result['capabilities']['run_job']


@pytest.mark.parametrize('enabled,has_tick,reason', [
    (False, False, 'ready'), (True, False, 'ready_partial'), (True, True, 'ready')])
def test_periodic_requirement(enabled, has_tick, reason):
    app, _ = fake({'w': [s.RUN_JOB] + ([s.PERIODIC_TICK] if has_tick else [])})
    result = s.inspect_worker_readiness(app, periodic_enabled=enabled)
    assert result['reason_code'] == reason
    assert result['capabilities']['beat'] == 'not_verified'


@pytest.mark.parametrize('stage', ['connect', 'ping', 'registered', 'active_queues'])
@pytest.mark.parametrize('error', [TimeoutError, ConnectionError])
def test_redacted_failures(stage, error, caplog):
    app, inspector = fake()
    secret = 'redis://private:password@secret.invalid/1'
    if stage == 'connect':
        app.connection_for_write.return_value.__enter__.return_value.ensure_connection.side_effect = error(secret)
    else:
        getattr(inspector, stage).side_effect = error(secret)
    result = s.inspect_worker_readiness(app)
    assert result['reason_code'] == 'unreachable' and result['status'] == 'error'
    assert secret not in repr(result) + caplog.text


def test_only_worker_with_both_capabilities_qualifies():
    app, _ = fake(
        {'w': [s.RUN_JOB], 'other': [s.RUN_JOB]},
        {'w': [{'name': 'default'}], 'other': [{'name': 'low_priority'}]},
        {'w': {'ok': 'pong'}, 'other': {'ok': 'pong'}})
    result = s.inspect_worker_readiness(app)
    assert result['reason_code'] == 'ready'
    assert result['capabilities']['run_job_workers'] == ['other']


@pytest.mark.parametrize('method', ['registered', 'active_queues'])
def test_missing_control_reply_is_partial(method):
    app, inspector = fake()
    getattr(inspector, method).return_value = None
    assert s.inspect_worker_readiness(app)['reason_code'] == 'ready_partial'
