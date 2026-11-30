"""Offline deployment entrypoint checks; never start app or connect externally."""
import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize('port', ['1', '3000', '8000', '65535', '08000'])
def test_launcher_valid_port(port):
    command = load('deploy_start').command(port)
    assert command[-1] == str(int(port))
    assert command[1:4] == ['-m', 'uvicorn', 'app.main:app']
    assert '--forwarded-allow-ips' not in command


@pytest.mark.parametrize('port', ['', '0', '65536', '-1', '8.0', '8000;echo secret', ' 8000', 'abc'])
def test_launcher_rejects_invalid_port(port):
    with pytest.raises(ValueError):
        load('deploy_start').command(port)


def test_launcher_default(monkeypatch):
    monkeypatch.delenv('PORT', raising=False)
    assert load('deploy_start').command()[-1] == '8000'


def test_ddl_default_is_offline(monkeypatch, capsys):
    import sqlalchemy
    monkeypatch.setattr(sqlalchemy, 'create_engine', lambda *a, **kw: pytest.fail('DDL must not connect'))
    load('deploy_migrations').main([])
    text = capsys.readouterr().out
    assert 'CREATE TABLE' in text
    assert 'DROP TABLE' not in text


def test_apply_missing_url_fails_closed(monkeypatch, capsys):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    with pytest.raises(SystemExit):
        load('deploy_migrations').main(['--apply'])
    assert 'requires existing DATABASE_URL' in capsys.readouterr().err


def test_apply_error_redacts_connection(monkeypatch, capsys):
    import sqlalchemy
    monkeypatch.setenv('DATABASE_URL', 'postgresql://test:SECRET_TEST_ONLY@invalid.test/db')
    def fail(*a, **kw):
        raise RuntimeError('SECRET_TEST_ONLY')
    monkeypatch.setattr(sqlalchemy, 'create_engine', fail)
    with pytest.raises(SystemExit) as error:
        load('deploy_migrations').main(['--apply'])
    assert 'SECRET_TEST_ONLY' not in str(error.value)
    assert 'suppressed' in str(error.value)
    assert 'SECRET_TEST_ONLY' not in capsys.readouterr().out


def test_migrations_private_sqlite_idempotent():
    module = load('deploy_migrations')
    engine = create_engine('sqlite:///:memory:')
    try:
        with engine.begin() as connection:
            module.run_migrations(connection)
            before = set(inspect(connection).get_table_names())
            module.run_migrations(connection)
            assert set(inspect(connection).get_table_names()) == before
            assert len(before) >= 8
    finally:
        engine.dispose()
