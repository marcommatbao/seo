"""Offline only: fake PostgreSQL startup and private in-memory SQLite DDL."""
import importlib.util
import itertools
import os
import subprocess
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
def test_default_no_side_effects(setup, monkeypatch, flag):
    if flag is not None:
        monkeypatch.setenv('APPLY_BACKLINK_CATALOG_MIGRATION', flag)
    monkeypatch.setattr(sa, 'create_engine', lambda *a, **k: pytest.fail('engine'))
    monkeypatch.setattr(setup[0], 'modules', lambda *a: pytest.fail('metadata'))
    calls = []
    monkeypatch.setattr(os, 'execv', lambda *a: calls.append('exec'))
    setup[1].main()
    assert calls == ['exec']


@pytest.mark.parametrize('flag', ['', 'TRUE', 'False', '1', ' true', 'true\n'])
def test_invalid_flag_stops(setup, monkeypatch, flag):
    monkeypatch.setenv('APPLY_BACKLINK_CATALOG_MIGRATION', flag)
    monkeypatch.setattr(os, 'execv', lambda *a: pytest.fail('exec'))
    with pytest.raises(SystemExit, match='must be true or false'):
        setup[1].main()


@pytest.mark.parametrize('flags', list(itertools.product([False, True], repeat=3)))
def test_all_flag_orders(setup, monkeypatch, capsys, flags):
    events = []
    for enabled, flag, function, label in zip(flags,
            ['APPLY_BACKLINK_CATALOG_MIGRATION', 'APPLY_WORKSPACE_PUBLICATION_MIGRATION',
             'APPLY_BACKLINK_EVIDENCE_MIGRATION'],
            ['startup_catalog_005007', 'startup_publication_008', 'startup_evidence_009'],
            ['catalog005007', 'publication008', 'evidence009']):
        monkeypatch.setenv(flag, str(enabled).lower())
        monkeypatch.setattr(setup[0], function, lambda label=label: events.append(label))
    monkeypatch.setattr(os, 'execv', lambda *a: events.append('exec'))
    setup[1].main()
    expected = [label for enabled, label in zip(flags, ['catalog005007', 'publication008', 'evidence009']) if enabled]
    assert events == expected + ['exec']
    assert capsys.readouterr().out == ''.join(label + ' schema verified\n' for label in expected)


class FakePg:
    dialect = SimpleNamespace(name='postgresql')
    default_schema_name = 'public'

    def __init__(self, schema='public', workspaces=True, resolves=True, failure=None):
        self.default_schema_name, self.workspaces = schema, workspaces
        self.resolves, self.failure = resolves, failure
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
            raise RuntimeError('postgresql://SECRET@host/db SQL SECRET')
        if 'pg_advisory' in sql:
            assert params == {'lock_id': 78128005007}
            assert 0 < params['lock_id'] < 2**63
        return SimpleNamespace(scalar_one=lambda: self.resolves)

    def get_table_names(self, schema=None):
        assert schema == 'public'
        return ['workspaces'] if self.workspaces else []

    def dispose(self):
        self.events.append('dispose')


def wire(setup, monkeypatch, engine):
    monkeypatch.setenv('DATABASE_URL', 'postgresql://synthetic.invalid/unused')
    monkeypatch.setenv('APPLY_BACKLINK_CATALOG_MIGRATION', 'true')
    def create(url, **kwargs):
        assert kwargs == dict(echo=False, hide_parameters=True)
        return engine
    monkeypatch.setattr(sa, 'create_engine', create)
    monkeypatch.setattr(sa, 'inspect', lambda c: engine)
    monkeypatch.setattr(setup[0], 'check_catalog_005007',
        lambda c, **kw: engine.events.append('precheck' if kw.get('existing_only') else 'readback'))
    # Default invocation must not select 008, 009 or legacy 003.
    monkeypatch.setattr(setup[0], 'run_migrations', lambda c: engine.events.append('005006007'))
    monkeypatch.setattr(os, 'execv', lambda *a: engine.events.append('exec'))


def test_transaction_order_dispose_and_success(setup, monkeypatch, capsys):
    engine = FakePg()
    wire(setup, monkeypatch, engine)
    setup[1].main()
    assert engine.events == ['begin', "SET LOCAL lock_timeout = '5s'",
        "SET LOCAL statement_timeout = '30s'", 'SELECT pg_advisory_xact_lock(:lock_id)',
        "SELECT to_regclass('workspaces') = to_regclass('public.workspaces')",
        'SET LOCAL search_path = public', 'precheck', '005006007', 'readback',
        'commit', 'dispose', 'exec']
    assert capsys.readouterr().out == 'catalog005007 schema verified\n'


@pytest.mark.parametrize('options', [dict(schema='tenant'), dict(workspaces=False),
    dict(resolves=False), dict(failure='pg_advisory'), dict(failure='SET LOCAL')])
def test_validation_failure(setup, monkeypatch, capsys, options):
    engine = FakePg(**options)
    wire(setup, monkeypatch, engine)
    with pytest.raises(SystemExit, match='^Catalog startup migration failed; details suppressed.$'):
        setup[1].main()
    assert engine.events[-2:] == ['rollback', 'dispose']
    assert '005006007' not in engine.events and 'exec' not in engine.events
    assert capsys.readouterr().out == ''


@pytest.mark.parametrize('stage', ['precheck', 'ddl', 'readback'])
def test_failure_stops_later_migrations_and_exec(setup, monkeypatch, capsys, stage):
    engine = FakePg()
    wire(setup, monkeypatch, engine)
    monkeypatch.setenv('APPLY_WORKSPACE_PUBLICATION_MIGRATION', 'true')
    monkeypatch.setenv('APPLY_BACKLINK_EVIDENCE_MIGRATION', 'true')
    monkeypatch.setattr(setup[0], 'startup_publication_008', lambda: pytest.fail('008'))
    monkeypatch.setattr(setup[0], 'startup_evidence_009', lambda: pytest.fail('009'))
    def fail(*a, **kw):
        raise RuntimeError('postgresql://SECRET@host/db SQL SECRET')
    if stage == 'ddl':
        monkeypatch.setattr(setup[0], 'run_migrations', fail)
    else:
        def check(c, **kw):
            if kw.get('existing_only', False) == (stage == 'precheck'):
                fail()
        monkeypatch.setattr(setup[0], 'check_catalog_005007', check)
    with pytest.raises(SystemExit) as error:
        setup[1].main()
    assert str(error.value) == 'Catalog startup migration failed; details suppressed.'
    assert engine.events[-2:] == ['rollback', 'dispose']
    assert 'exec' not in engine.events
    assert capsys.readouterr().out == ''


@pytest.mark.parametrize('url', [None, 'sqlite:///:memory:', 'invalid SECRET URL'])
def test_bad_url_no_engine(setup, monkeypatch, url):
    if url:
        monkeypatch.setenv('DATABASE_URL', url)
    monkeypatch.setattr(sa, 'create_engine', lambda *a, **k: pytest.fail('engine'))
    with pytest.raises(ValueError, match='^Catalog startup migration failed; details suppressed.$'):
        setup[0].startup_catalog_005007()


def test_creation_failure_static(setup, monkeypatch, capsys):
    monkeypatch.setenv('DATABASE_URL', 'postgresql://synthetic.invalid/unused')
    def fail(*a, **kw):
        raise RuntimeError('SECRET URL credentials')
    monkeypatch.setattr(sa, 'create_engine', fail)
    with pytest.raises(ValueError, match='^Catalog startup migration failed; details suppressed.$'):
        setup[0].startup_catalog_005007()
    assert capsys.readouterr() == ('', '')


@pytest.mark.parametrize('failure', ['dialect', 'dispose'])
def test_engine_validation_and_disposal_errors_redacted(setup, monkeypatch, failure):
    engine = FakePg()
    wire(setup, monkeypatch, engine)
    if failure == 'dialect':
        engine.dialect = SimpleNamespace(name='sqlite')
    else:
        def dispose():
            engine.events.append('dispose')
            raise RuntimeError('SECRET credentials')
        monkeypatch.setattr(engine, 'dispose', dispose)
    with pytest.raises(ValueError, match='^Catalog startup migration failed; details suppressed.$'):
        setup[0].startup_catalog_005007()
    assert engine.events[-1] == 'dispose'
    assert 'exec' not in engine.events


def test_private_sqlite_actual_ddl_idempotence(setup):
    runner = setup[0]
    engine = sa.create_engine('sqlite:///:memory:')
    try:
        with engine.begin() as c:
            c.execute(sa.text('PRAGMA foreign_keys=ON'))
            c.execute(sa.text('CREATE TABLE workspaces (id INTEGER PRIMARY KEY)'))
            runner.check_catalog_005007(c, schema=None, existing_only=True)
            runner.run_migrations(c)
            runner.check_catalog_005007(c, schema=None)
            tables = set(sa.inspect(c).get_table_names())
            assert tables == {'workspaces', 'bl_catalog_revisions', 'bl_catalog_batches',
                'bl_catalog_entries', 'bl_catalog_references', 'bl_catalog_audit',
                'bl_brand_snapshots', 'bl_brand_current', 'bl_brand_audit',
                'bl_draft_current', 'bl_draft_revisions', 'bl_draft_events'}
            # Empty inventory is honest; no fake entries/seeds/default resets.
            for name in tables - {'workspaces'}:
                assert c.execute(sa.text('SELECT count(*) FROM ' + name)).scalar_one() == 0
            c.execute(sa.text('INSERT INTO bl_catalog_revisions VALUES (1, 17)'))
            before = {name: sa.inspect(c).get_columns(name) for name in tables}
            runner.run_migrations(c)
            runner.check_catalog_005007(c, schema=None)
            assert c.execute(sa.text('SELECT revision FROM bl_catalog_revisions')).scalar_one() == 17
            assert all(
                [(x['name'], str(x['type']), x['default']) for x in before[name]] ==
                [(x['name'], str(x['type']), x['default']) for x in sa.inspect(c).get_columns(name)] for name in tables)
    finally:
        engine.dispose()


@pytest.mark.parametrize('defect', ['missing_column', 'type', 'nullable', 'pk', 'fk', 'unique', 'index', 'length', 'missing_table'])
def test_metadata_mismatch_fail_not_repair(setup, defect, monkeypatch):
    runner = setup[0]
    engine = sa.create_engine('sqlite:///:memory:')
    try:
        with engine.begin() as c:
            runner.run_migrations(c)
            real = sa.inspect(c)
            class Inspector:
                def __getattr__(self, name):
                    return getattr(real, name)
                def get_table_names(self, **kw):
                    return [n for n in real.get_table_names(**kw) if defect != 'missing_table' or n != 'bl_catalog_references']
                def get_columns(self, name, **kw):
                    cols = real.get_columns(name, **kw)
                    if name == 'bl_catalog_entries':
                        if defect == 'missing_column':
                            return [x for x in cols if x['name'] != 'payload']
                        for x in cols:
                            if x['name'] == 'platform_id':
                                if defect == 'type': x['type'] = sa.Integer()
                                if defect == 'nullable': x['nullable'] = True
                                if defect == 'length': x['type'] = sa.String(2)
                    return cols
                def get_pk_constraint(self, name, **kw):
                    return {'constrained_columns': []} if defect == 'pk' and name == 'bl_catalog_entries' else real.get_pk_constraint(name, **kw)
                def get_foreign_keys(self, name, **kw):
                    return [] if defect == 'fk' and name == 'bl_draft_revisions' else real.get_foreign_keys(name, **kw)
                def get_unique_constraints(self, name, **kw):
                    return [] if defect == 'unique' and name == 'bl_catalog_entries' else real.get_unique_constraints(name, **kw)
                def get_indexes(self, name, **kw):
                    return [] if defect == 'index' and name == 'bl_catalog_references' else real.get_indexes(name, **kw)
            monkeypatch.setattr(sa, 'inspect', lambda c: Inspector())
            with pytest.raises(ValueError, match='Catalog schema mismatch'):
                runner.check_catalog_005007(c, schema=None)
            if defect != 'missing_table':
                with pytest.raises(ValueError, match='Catalog schema mismatch'):
                    runner.check_catalog_005007(c, schema=None, existing_only=True)
    finally:
        engine.dispose()


def test_imports_no_application_config_or_engine():
    script = '''
import sys
import sqlalchemy as sa
sa.create_engine = lambda *a, **kw: (_ for _ in ()).throw(AssertionError('engine'))
import deploy_start, deploy_migrations
list(deploy_migrations.modules())
assert not any(n in sys.modules for n in ('app.main', 'app.models', 'app.core.config', 'app.database'))
'''
    result = subprocess.run([sys.executable, '-c', script], cwd=ROOT,
                            env={}, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
