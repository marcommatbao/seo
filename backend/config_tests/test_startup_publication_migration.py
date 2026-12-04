"""Offline startup checks; fake PostgreSQL only, no application imports."""
import importlib.util
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(os, 'environ', {})
    runner, launcher = load('deploy_migrations'), load('deploy_start')
    monkeypatch.setitem(sys.modules, 'deploy_migrations', runner)
    return runner, launcher


@pytest.mark.parametrize('flag', [None, 'false'])
def test_disabled_no_engine(setup, monkeypatch, flag):
    _, launcher = setup
    if flag is not None:
        monkeypatch.setenv('APPLY_WORKSPACE_PUBLICATION_MIGRATION', flag)
    monkeypatch.setattr(sa, 'create_engine', lambda *a, **k: pytest.fail('engine'))
    calls = []
    monkeypatch.setattr(os, 'execv', lambda *a: calls.append(a))
    launcher.main()
    assert len(calls) == 1


@pytest.mark.parametrize('flag', ['', 'TRUE', 'False', '1', ' true', 'true\n'])
def test_invalid_flag(setup, monkeypatch, flag):
    monkeypatch.setenv('APPLY_WORKSPACE_PUBLICATION_MIGRATION', flag)
    monkeypatch.setattr(os, 'execv', lambda *a: pytest.fail('exec'))
    with pytest.raises(SystemExit, match='must be true or false'):
        setup[1].main()


@pytest.mark.parametrize('url', [None, 'sqlite:///:memory:'])
def test_url_required_postgres_only(setup, monkeypatch, url):
    monkeypatch.setenv('APPLY_WORKSPACE_PUBLICATION_MIGRATION', 'true')
    if url:
        monkeypatch.setenv('DATABASE_URL', url)
    monkeypatch.setattr(sa, 'create_engine', lambda *a, **k: pytest.fail('engine'))
    monkeypatch.setattr(os, 'execv', lambda *a: pytest.fail('exec'))
    with pytest.raises(SystemExit, match='details suppressed'):
        setup[1].main()


class Engine:
    dialect = SimpleNamespace(name='postgresql')
    default_schema_name = 'public'

    def __init__(self, column='missing', schema='public', table=True, resolves=True, failure=None):
        self.column, self.default_schema_name = column, schema
        self.table, self.resolves, self.failure = table, resolves, failure
        self.events = []

    @contextmanager
    def begin(self):
        self.events.append('begin')
        try:
            yield self
        except Exception:
            self.events.append('rollback')
            raise
        else:
            self.events.append('commit')

    def execute(self, sql, params=None):
        sql = str(sql)
        self.events.append(sql)
        if self.failure and self.failure in sql:
            raise RuntimeError('SECRET sql parameters rowdata credentials')
        if sql.startswith('ALTER'):
            self.column = 'valid'
        return SimpleNamespace(scalar_one=lambda: self.resolves)

    def get_table_names(self, schema=None):
        assert schema == 'public'
        return ['workspaces'] if self.table else []

    def get_columns(self, name, schema=None):
        assert (name, schema) == ('workspaces', 'public')
        self.events.append('inspect columns')
        if self.column == 'missing':
            return []
        return [dict(name='publishing_enabled', type=sa.String() if self.column == 'type' else sa.Boolean(),
                     nullable=self.column == 'nullable', default='true' if self.column == 'default' else 'false')]

    def dispose(self):
        self.events.append('dispose')


def wire(setup, monkeypatch, engine):
    monkeypatch.setenv('DATABASE_URL', 'postgresql://synthetic.invalid/unused')
    monkeypatch.setenv('APPLY_WORKSPACE_PUBLICATION_MIGRATION', 'true')
    def create(url, **kwargs):
        assert kwargs == dict(echo=False, hide_parameters=True)
        return engine
    monkeypatch.setattr(sa, 'create_engine', create)
    monkeypatch.setattr(sa, 'inspect', lambda c: engine)
    monkeypatch.setattr(os, 'execv', lambda *a: engine.events.append('exec'))


@pytest.mark.parametrize('column', ['missing', 'valid'])
def test_migrate_or_verify_order(setup, monkeypatch, capsys, column):
    engine = Engine(column)
    wire(setup, monkeypatch, engine)
    monkeypatch.setattr(setup[0], 'run_migrations', lambda *a: pytest.fail('005-007'))
    setup[1].main()
    assert engine.events[:4] == ['begin', "SET LOCAL lock_timeout = '5s'",
        "SET LOCAL statement_timeout = '30s'", 'SELECT pg_advisory_xact_lock(:lock_id)']
    ddl = [e for e in engine.events if e.startswith('ALTER')]
    assert len(ddl) == (column == 'missing')
    assert engine.events[-4:] == ['inspect columns', 'commit', 'dispose', 'exec']
    assert capsys.readouterr().out == 'publication008 schema verified\n'


@pytest.mark.parametrize('options', [dict(column='type'), dict(column='nullable'),
    dict(column='default'), dict(schema='tenant'), dict(table=False), dict(resolves=False),
    dict(failure='pg_advisory_xact_lock'), dict(failure='ALTER'), dict(failure='SET LOCAL')])
def test_failure_rollback_dispose_redaction(setup, monkeypatch, capsys, options):
    engine = Engine(**options)
    wire(setup, monkeypatch, engine)
    with pytest.raises(SystemExit) as error:
        setup[1].main()
    assert str(error.value) == 'Publication startup migration failed; details suppressed.'
    assert engine.events[-2:] == ['rollback', 'dispose']
    assert 'exec' not in engine.events
    assert capsys.readouterr().out == ''
    if 'column' in options or 'schema' in options or 'table' in options or 'resolves' in options:
        assert not any(e.startswith('ALTER') for e in engine.events)


def test_fake_migration_precedes_exec(setup, monkeypatch):
    events = []
    monkeypatch.setenv('APPLY_WORKSPACE_PUBLICATION_MIGRATION', 'true')
    monkeypatch.setattr(setup[0], 'startup_publication_008', lambda: events.append('migrate'))
    monkeypatch.setattr(os, 'execv', lambda *a: events.append('exec'))
    setup[1].main()
    assert events == ['migrate', 'exec']


def test_readback_failure_rolls_back(setup, monkeypatch):
    engine = Engine()
    wire(setup, monkeypatch, engine)
    original = engine.get_columns
    def columns(*args, **kwargs):
        if engine.column == 'valid':
            raise RuntimeError('SECRET readback')
        return original(*args, **kwargs)
    monkeypatch.setattr(engine, 'get_columns', columns)
    with pytest.raises(SystemExit, match='details suppressed'):
        setup[1].main()
    assert any(e.startswith('ALTER') for e in engine.events)
    assert engine.events[-2:] == ['rollback', 'dispose']


def test_creation_error_redacted(setup, monkeypatch):
    monkeypatch.setenv('APPLY_WORKSPACE_PUBLICATION_MIGRATION', 'true')
    monkeypatch.setenv('DATABASE_URL', 'postgresql://synthetic.invalid/unused')
    def fail(*args, **kwargs):
        raise RuntimeError('SECRET credentials')
    monkeypatch.setattr(sa, 'create_engine', fail)
    monkeypatch.setattr(os, 'execv', lambda *a: pytest.fail('exec'))
    with pytest.raises(SystemExit) as error:
        setup[1].main()
    assert str(error.value) == 'Publication startup migration failed; details suppressed.'
