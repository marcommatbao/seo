"""Isolated RS3 contracts: private SQLite and fake CLI engines only."""
import importlib.util
import os
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, inspect, text


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.setattr(os, 'environ', {})
    path = Path(__file__).resolve().parents[1] / 'deploy_migrations.py'
    spec = importlib.util.spec_from_file_location('rs3_runner', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_default_and_explicit_ddl_offline(runner, monkeypatch, capsys):
    import sqlalchemy
    monkeypatch.setattr(sqlalchemy, 'create_engine', lambda *a, **k: pytest.fail('connection'))
    runner.main([])
    default = capsys.readouterr().out
    assert 'CREATE TABLE' in default and 'publishing_enabled' not in default
    runner.main(['--include-publication-008'])
    explicit = capsys.readouterr().out
    assert explicit.startswith(default)
    assert 'ALTER TABLE workspaces ADD COLUMN publishing_enabled BOOLEAN NOT NULL DEFAULT false;' in explicit


def test_private_sqlite_flags_idempotence_readback(runner):
    engine = create_engine('sqlite:///:memory:')
    try:
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE workspaces (id INTEGER PRIMARY KEY)'))
            conn.execute(text('INSERT INTO workspaces (id) VALUES (1)'))
            runner.run_migrations(conn)
            assert 'publishing_enabled' not in {c['name'] for c in inspect(conn).get_columns('workspaces')}
            runner.run_migrations(conn, include_publication_008=True)
            runner.run_migrations(conn, include_publication_008=True)
            runner.check_publication_008(conn)
            assert conn.execute(text('SELECT publishing_enabled FROM workspaces WHERE id=1')).scalar_one() == 0
            conn.execute(text('INSERT INTO workspaces (id) VALUES (2)'))
            assert conn.execute(text('SELECT publishing_enabled FROM workspaces WHERE id=2')).scalar_one() == 0
            assert conn.in_transaction()
    finally:
        engine.dispose()


@pytest.mark.parametrize('column', [
    '', ', publishing_enabled TEXT NOT NULL DEFAULT false',
    ', publishing_enabled BOOLEAN DEFAULT false',
    ', publishing_enabled BOOLEAN NOT NULL DEFAULT true',
    ', publishing_enabled BOOLEAN NOT NULL',
])
def test_schema_mismatch(runner, column):
    engine = create_engine('sqlite:///:memory:')
    try:
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE workspaces (id INTEGER PRIMARY KEY' + column + ')'))
            with pytest.raises(ValueError, match='schema mismatch'):
                runner.check_publication_008(conn)
    finally:
        engine.dispose()


class FakeEngine:
    def __init__(self, dialect='postgresql'):
        self.dialect = SimpleNamespace(name=dialect)
        self.events = []

    @contextmanager
    def connect(self):
        self.events.append('connect')
        yield 'connection'

    @contextmanager
    def begin(self):
        self.events.append('begin')
        yield 'connection'

    def dispose(self):
        self.events.append('dispose')


def fake_cli(runner, monkeypatch, dialect='postgresql'):
    import sqlalchemy
    engine = FakeEngine(dialect)
    monkeypatch.setenv('DATABASE_URL', 'postgresql://synthetic.invalid/unused')
    monkeypatch.setattr(sqlalchemy, 'create_engine', lambda *a, **k: engine)
    return engine


def test_cli_check_read_only(runner, monkeypatch, capsys):
    engine = fake_cli(runner, monkeypatch)
    monkeypatch.setattr(runner, 'run_migrations', lambda *a: pytest.fail('write'))
    monkeypatch.setattr(runner, 'check_publication_008', lambda c: engine.events.append('check'))
    runner.main(['--check-publication-008'])
    assert engine.events == ['connect', 'check', 'dispose']
    assert 'passed' in capsys.readouterr().out


@pytest.mark.parametrize('flags,expected', [(['--apply'], False), (['--apply', '--include-publication-008'], True)])
def test_cli_apply_flags(runner, monkeypatch, flags, expected):
    engine = fake_cli(runner, monkeypatch)
    monkeypatch.setattr(runner, 'run_migrations', lambda c, include: engine.events.append(include))
    monkeypatch.setattr(runner, 'check_publication_008', lambda c: engine.events.append('check'))
    runner.main(flags)
    assert engine.events == ['begin', expected] + (['check'] if expected else []) + ['dispose']


def test_cli_rejects_live_sqlite_008(runner, monkeypatch):
    engine = fake_cli(runner, monkeypatch, 'sqlite')
    with pytest.raises(SystemExit):
        runner.main(['--apply', '--include-publication-008'])
    assert engine.events == ['dispose']


def test_cli_check_error_static(runner, monkeypatch, capsys):
    engine = fake_cli(runner, monkeypatch)
    def fail(c):
        raise RuntimeError('PRIVATE_SQL_AND_CREDENTIALS')
    monkeypatch.setattr(runner, 'check_publication_008', fail)
    with pytest.raises(SystemExit) as error:
        runner.main(['--check-publication-008'])
    assert error.value.code != 0
    assert 'PRIVATE_SQL_AND_CREDENTIALS' not in str(error.value)
    assert not capsys.readouterr().out
    assert engine.events == ['connect', 'dispose']


@pytest.mark.parametrize('flags', [ ['--check-publication-008'], ['--apply'],
    ['--check-publication-008', '--apply'], ['--check-publication-008', '--include-publication-008'] ])
def test_cli_missing_url_or_conflict(runner, flags):
    with pytest.raises(SystemExit) as error:
        runner.main(flags)
    assert error.value.code == 2
