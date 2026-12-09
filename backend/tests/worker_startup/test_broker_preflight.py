import json
from unittest.mock import Mock
import pytest
from kombu.transport.redis import Channel
import deploy_broker_preflight as gate


def fake():
    r = Mock()
    r.llen.return_value = 0
    r.client_list.return_value = []
    r.hlen.return_value = 0
    r.zcard.return_value = 0
    r.hscan.return_value = (0, {})
    r.zscore.return_value = 1
    return r, Channel.__new__(Channel)


def test_empty():
    r, c = fake()
    gate.verify(r, c)
    assert [x.args[0] for x in r.llen.call_args_list[:4]] == [c._q_for_pri(gate.QUEUE, p) for p in c.priority_steps]


def test_priority_backlog():
    r, c = fake()
    r.client_list.return_value = [{'cmd': 'brpop', 'flags': 'b'}]
    r.llen.side_effect = lambda k: int(k == c._q_for_pri(gate.QUEUE, 6))
    with pytest.raises(ValueError): gate.verify(r, c)


@pytest.mark.parametrize('queue,accepted', [('bl3_evidence', False), ('low_priority', True)])
def test_unacked(queue, accepted):
    r, c = fake()
    r.client_list.return_value = [{'cmd': 'brpop', 'flags': 'b'}]
    r.hlen.return_value = r.zcard.return_value = 1
    r.hscan.return_value = (0, {b'tag': json.dumps([{'properties': {'delivery_info': {'exchange': queue, 'routing_key': queue}}}, queue, queue]).encode()})
    if accepted: gate.verify(r, c)
    else:
        with pytest.raises(ValueError): gate.verify(r, c)


def test_unrelated_backlog():
    r, c = fake()
    r.llen.side_effect = lambda k: int(k == 'low_priority')
    gate.verify(r, c)


@pytest.mark.parametrize('command', ['brpop', 'blpop', 'blmove', 'brpoplpush', 'blmpop', 'BRPOP'])
def test_rolling_blocking_worker_allowed(command):
    r, c = fake()
    r.client_list.return_value = [{'id': 'other', 'cmd': command, 'flags': 'b'}]
    gate.verify(r, c)
    r.client_list.assert_not_called()


def test_unknown_delivery():
    r, c = fake()
    r.hscan.return_value = (0, {b'tag': b'not-json'})
    with pytest.raises(ValueError): gate.verify(r, c)


def test_unavailable():
    r, c = fake()
    r.llen.side_effect = ConnectionError('offline')
    with pytest.raises(ConnectionError): gate.verify(r, c)


def test_preflight_before_migrations_or_launch(monkeypatch):
    import deploy_start, deploy_worker, deploy_migrations
    monkeypatch.setenv('START_BL3_WORKER', 'true')
    monkeypatch.setenv('BL3_QUEUE', 'bl3_evidence')
    monkeypatch.setenv('APPLY_BACKLINK_CATALOG_MIGRATION', 'true')
    monkeypatch.setattr(gate, 'run', lambda: (_ for _ in ()).throw(ValueError('secret detail')))
    monkeypatch.setattr(deploy_migrations, 'startup_catalog_005007', lambda: pytest.fail('migration'))
    monkeypatch.setattr(deploy_worker, 'supervise', lambda *a: pytest.fail('launch'))
    with pytest.raises(SystemExit, match='^BL3 broker preflight failed; details suppressed.$'): deploy_start.main()


def test_deadline():
    r, c = fake()
    with pytest.raises(ValueError): gate.verify(r, c, deadline=0)


def test_prefix_from_transport():
    r, c = fake()
    c.global_keyprefix = 'test-prefix:'
    gate.verify(r, c)
    assert all(call.args[0].startswith(c.global_keyprefix) for call in r.llen.call_args_list)


def test_orphan_index():
    r, c = fake()
    r.zcard.return_value = 1
    with pytest.raises(ValueError): gate.verify(r, c)


def test_subprocess_timeout_sanitized(monkeypatch):
    import subprocess
    def fail(*args, **kwargs):
        assert kwargs['timeout'] == 8
        raise subprocess.TimeoutExpired('private', 8)
    monkeypatch.setattr(subprocess, 'run', fail)
    with pytest.raises(SystemExit, match='^BL3 broker preflight failed; reason=HARD_TIMEOUT$'): gate.run()


@pytest.mark.parametrize('command,flags', [
    ('get', 'N'), ('set', 'N'), ('ping', 'N'), ('lpush', 'N'),
    ('xread', 'b'), ('bzpopmin', 'b'), ('bzpopmax', 'b'),
])
def test_ordinary_shared_clients_allowed(command, flags):
    r, c = fake()
    r.client_list.return_value = [{'id': 'other', 'cmd': command, 'flags': flags}]
    gate.verify(r, c)


def test_installed_kombu_defaults_without_opening_channel():
    c = Channel.__new__(Channel)
    assert c.global_keyprefix == ''
    assert c.unacked_key == 'unacked'
    assert c.unacked_index_key == 'unacked_index'
    assert c.priority_steps == [0, 3, 6, 9]
    assert c._q_for_pri(gate.QUEUE, 3) == gate.QUEUE + c.sep + '3'


@pytest.mark.parametrize('code,reason', list(gate.REASON_CODES.items()) + [(99, 'PREFLIGHT_PROCESS_ERROR')])
def test_reason_reaches_launcher(monkeypatch, code, reason):
    import subprocess
    import deploy_start, deploy_worker
    monkeypatch.setenv('START_BL3_WORKER', 'true')
    monkeypatch.setenv('BL3_QUEUE', 'bl3_evidence')
    monkeypatch.setattr(subprocess, 'run', lambda *a, **kw: Mock(returncode=code))
    monkeypatch.setattr(deploy_worker, 'supervise', lambda *a: pytest.fail('launch'))
    with pytest.raises(SystemExit, match=f'^BL3 broker preflight failed; reason={reason}$'):
        deploy_start.main()


def test_process_error_sanitized(monkeypatch):
    import subprocess
    def fail(*a, **kw):
        raise OSError('redis://secret:password@private')
    monkeypatch.setattr(subprocess, 'run', fail)
    with pytest.raises(SystemExit, match='^BL3 broker preflight failed; reason=PREFLIGHT_PROCESS_ERROR$'):
        gate.run()


def test_subprocess_success(monkeypatch):
    import subprocess
    def succeed(*a, **kw):
        assert kw['timeout'] == 8
        assert kw['stdout'] == kw['stderr'] == subprocess.DEVNULL
        return Mock(returncode=0)
    monkeypatch.setattr(subprocess, 'run', succeed)
    assert gate.run() is None
