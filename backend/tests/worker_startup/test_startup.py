"""Offline launcher and queue contract tests, no app startup or broker."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import deploy_worker as worker
from app.backlink_catalog.queue_config import queue_name
from app.services.worker_readiness import inspect_worker_readiness, RUN_JOB


@pytest.mark.parametrize('value', ['', 'TRUE', '1', 'yes'])
def test_invalid_optin(monkeypatch, value):
    monkeypatch.setenv('START_BL3_WORKER', value)
    with pytest.raises(ValueError):
        worker.enabled()


def test_off_and_fail_closed(monkeypatch):
    monkeypatch.delenv('START_BL3_WORKER', raising=False)
    assert not worker.enabled()
    monkeypatch.setenv('START_BL3_WORKER', 'true')
    for queue in ('low_priority', 'default', 'critical', ''):
        monkeypatch.setenv('BL3_QUEUE', queue)
        with pytest.raises(ValueError):
            worker.enabled()
    monkeypatch.setenv('BL3_QUEUE', 'bl3_evidence')
    monkeypatch.setenv('BL3_PERIODIC_TICK_ENABLED', 'true')
    with pytest.raises(ValueError):
        worker.enabled()
    monkeypatch.setenv('BL3_PERIODIC_TICK_ENABLED', 'false')
    assert worker.enabled()


def test_fixed_worker_command():
    command = worker.worker_command()
    assert '--queues=bl3_evidence' in command
    assert '--concurrency=1' in command
    assert '--max-memory-per-child=131072' in command
    assert '--beat' not in command and '-B' not in command


@pytest.mark.parametrize('queue', ['low_priority', 'bl3_evidence'])
def test_readiness_uses_selected_queue(monkeypatch, queue):
    monkeypatch.setenv('BL3_QUEUE', queue)
    app = MagicMock()
    inspector = app.control.inspect.return_value
    inspector.ping.return_value = {'worker': {'ok': 'pong'}}
    inspector.registered.return_value = {'worker': [RUN_JOB]}
    inspector.active_queues.return_value = {'worker': [{'name': queue}]}
    assert inspect_worker_readiness(app)['reason_code'] == 'ready'
    inspector.active_queues.return_value = {'worker': [{'name': 'default'}]}
    assert inspect_worker_readiness(app)['reason_code'] == 'ready_partial'


def test_bad_queue_rejected(monkeypatch):
    monkeypatch.setenv('BL3_QUEUE', 'critical')
    with pytest.raises(ValueError):
        queue_name()


@pytest.mark.parametrize('exiting', ['api', 'worker'])
def test_child_exit_stops_sibling(monkeypatch, exiting, tmp_path):
    pidfile = tmp_path / 'pid'
    sleep = [sys.executable, '-c',
             f'import os,time; open({str(pidfile)!r},"w").write(str(os.getpid())); time.sleep(30)']
    # Let the sibling start before exiting.
    fail = [sys.executable, '-c', 'import time; time.sleep(.3)']
    monkeypatch.setattr(worker, 'worker_command', lambda: fail if exiting == 'worker' else sleep)
    started = time.monotonic()
    assert worker.supervise(fail if exiting == 'api' else sleep) == 1
    assert time.monotonic() - started < 5
    with pytest.raises(ProcessLookupError):
        os.kill(int(pidfile.read_text()), 0)


def test_signal_stops_both_children(tmp_path):
    root = str(Path(worker.__file__).parent)
    script = f'''import sys
sys.path.insert(0, {root!r})
import deploy_worker as w
cmd = [sys.executable, '-c', 'import time; time.sleep(30)']
w.worker_command = lambda: cmd
sys.exit(w.supervise(cmd))
'''
    proc = subprocess.Popen([sys.executable, '-c', script])
    try:
        time.sleep(.5)
        proc.send_signal(signal.SIGTERM)
        assert proc.wait(timeout=5) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def test_rss_budget_stops_lifecycle(monkeypatch):
    monkeypatch.setattr(worker, 'worker_command', lambda: [sys.executable, '-c', 'import time; time.sleep(30)'])
    # Real RSS collector is covered by lifecycle cleanup tests; exceed budget only on first call.
    real = worker.group_rss
    calls = 0
    def rss(pid):
        nonlocal calls
        calls += 1
        return worker.RSS_LIMIT + 1 if calls == 1 else real(pid)
    monkeypatch.setattr(worker, 'group_rss', rss)
    assert worker.supervise([sys.executable, '-c', 'import time; time.sleep(30)']) == 1


def test_restricted_registry_and_dispatch(monkeypatch):
    monkeypatch.setenv('BL3_QUEUE', 'bl3_evidence')
    monkeypatch.setenv('BL3_PERIODIC_TICK_ENABLED', 'false')
    from app.bl3_celery import celery_app
    assert RUN_JOB in celery_app.tasks
    assert not any(name.startswith('app.tasks.') for name in celery_app.tasks)
    assert not celery_app.conf.beat_schedule
    from app.backlink_catalog import fetch_router
    import app.celery_app as general
    send = MagicMock()
    monkeypatch.setattr(general.celery_app, 'send_task', send)
    fetch_router.send_job('offline-job')
    assert send.call_args.kwargs['queue'] == 'bl3_evidence'


def test_hard_limits_inherited_by_exec_child(tmp_path):
    # Substitute only exec in a subprocess: do not lower pytest's own limits.
    script = '''import deploy_worker_exec as w
import resource
w.os.execv = lambda *args: print(resource.getrlimit(resource.RLIMIT_AS), resource.getrlimit(resource.RLIMIT_NOFILE), resource.getrlimit(resource.RLIMIT_CORE))
w.main()
'''
    output = subprocess.check_output([sys.executable, '-c', script], cwd=Path(worker.__file__).parent, text=True)
    assert '(536870912, 536870912)' in output
    assert '(256, 256)' in output
    assert '(0, 0)' in output


def test_migration_failure_does_not_launch(monkeypatch):
    import deploy_start
    import deploy_migrations
    import deploy_broker_preflight
    monkeypatch.setattr(deploy_broker_preflight, "run", lambda: None)
    monkeypatch.setenv('START_BL3_WORKER', 'true')
    monkeypatch.setenv('BL3_QUEUE', 'bl3_evidence')
    monkeypatch.setenv('BL3_PERIODIC_TICK_ENABLED', 'false')
    monkeypatch.setenv('APPLY_BACKLINK_CATALOG_MIGRATION', 'true')
    def fail():
        raise RuntimeError('suppressed test detail')
    monkeypatch.setattr(deploy_migrations, 'startup_catalog_005007', fail)
    monkeypatch.setattr(worker, 'supervise', lambda *a: pytest.fail('must not launch'))
    with pytest.raises(SystemExit, match='Catalog startup migration failed'):
        deploy_start.main()


def test_launch_failure_cleans_api(monkeypatch, tmp_path):
    real = worker.subprocess.Popen
    started = []
    def launch(args, **kwargs):
        if started:
            raise OSError('test launch failure')
        child = real(args, **kwargs)
        started.append(child)
        return child
    monkeypatch.setattr(worker.subprocess, 'Popen', launch)
    with pytest.raises(OSError):
        worker.supervise([sys.executable, '-c', 'import time; time.sleep(30)'])
    assert started[0].poll() is not None
