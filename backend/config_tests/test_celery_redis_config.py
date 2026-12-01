"""Offline settings tests; no app import, env file, DB, or service startup."""
import importlib.util
import os
from pathlib import Path
import socket
import sys
import types
from unittest.mock import Mock

import pytest


@pytest.fixture
def config(monkeypatch):
    # Replace the environment without reading or inheriting real settings.
    monkeypatch.setattr(os, "environ", {})

    def deny_network(*args, **kwargs):
        raise AssertionError("Network access forbidden in config tests")

    monkeypatch.setattr(socket, "socket", deny_network)
    monkeypatch.setattr(socket, "create_connection", deny_network)
    monkeypatch.setattr(socket, "getaddrinfo", deny_network)
    path = Path(__file__).resolve().parents[1] / "app/config.py"
    spec = importlib.util.spec_from_file_location("isolated_celery_config", path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    # Disable dotenv for both direct Settings and get_settings().
    module.Settings.model_config["env_file"] = None
    return module


def settings(config, **values):
    return config.Settings(
        _env_file=None,
        JWT_SECRET_KEY="synthetic-offline-jwt-not-for-use",
        DATABASE_URL="sqlite:///synthetic-unused.db",
        **values,
    )


@pytest.mark.parametrize("redis_url", [
    "redis://synthetic:p%40ss%2Fword@cache.invalid:6380/7?socket_timeout=2",
    "rediss://synthetic:p%23ss@cache.invalid:6380/9?ssl_cert_reqs=required&ssl_ca_certs=%2Ffake%2Fca.pem",
])
@pytest.mark.parametrize("blank", [None, "", " \t\n"])
def test_server_redis_copied_verbatim(config, monkeypatch, redis_url, blank):
    monkeypatch.setenv("REDIS_URL", redis_url)
    if blank is not None:
        monkeypatch.setenv("CELERY_BROKER_URL", blank)
        monkeypatch.setenv("CELERY_RESULT_BACKEND", blank)
    actual = settings(config)
    assert actual.CELERY_BROKER_URL == redis_url
    assert actual.CELERY_RESULT_BACKEND == redis_url


@pytest.mark.parametrize("field,override", [
    ("CELERY_BROKER_URL", "amqp://synthetic:pass@broker.invalid:5672/vhost"),
    ("CELERY_RESULT_BACKEND", "rediss://synthetic:p%40ss@results.invalid:6380/3?ssl_cert_reqs=required"),
])
def test_explicit_override_preserved_independently(config, monkeypatch, field, override):
    redis_url = "rediss://cache.invalid:6380/8?ssl_cert_reqs=required"
    monkeypatch.setenv("REDIS_URL", redis_url)
    monkeypatch.setenv(field, override)
    actual = settings(config)
    assert getattr(actual, field) == override
    other = "CELERY_RESULT_BACKEND" if field == "CELERY_BROKER_URL" else "CELERY_BROKER_URL"
    assert getattr(actual, other) == redis_url


@pytest.mark.parametrize("values", [{}, {"CELERY_BROKER_URL": "", "CELERY_RESULT_BACKEND": "  "}])
def test_legacy_local_defaults(config, values):
    actual = settings(config, **values)
    assert actual.REDIS_URL == "redis://localhost:6379/0"
    assert actual.CELERY_BROKER_URL == "redis://localhost:6379/0"
    assert actual.CELERY_RESULT_BACKEND == "redis://localhost:6379/1"


def test_explicit_local_redis_keeps_its_database(config):
    actual = settings(config, REDIS_URL="redis://localhost:6379/0")
    assert actual.CELERY_RESULT_BACKEND == actual.REDIS_URL


def test_no_unrelated_secret_aliases(config, monkeypatch):
    monkeypatch.setenv("CONNECT_SECRET", "synthetic-connect-secret")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "synthetic-unrecognized-id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "synthetic-unrecognized-secret")
    actual = settings(config)
    assert actual.KEY_ENCRYPTION_SECRET is None
    assert actual.GSC_CLIENT_ID is None
    assert actual.GSC_CLIENT_SECRET is None


def test_tenant_getattribute_still_resolves_credentials(config, monkeypatch):
    credentials = types.ModuleType("app.core.credentials")
    credentials.resolve_field = Mock(return_value="synthetic-tenant-key")
    monkeypatch.setitem(sys.modules, "app.core.credentials", credentials)
    actual = settings(config, GEMINI_API_KEY="synthetic-server-key")
    assert actual.GEMINI_API_KEY == "synthetic-tenant-key"
    credentials.resolve_field.assert_called_once_with("GEMINI_API_KEY", "synthetic-server-key")


def test_both_explicit_urls_and_init_precedence(config, monkeypatch):
    monkeypatch.setenv("CELERY_BROKER_URL", "redis://env-broker.invalid/2")
    actual = settings(
        config,
        REDIS_URL="redis://cache.invalid/7",
        CELERY_BROKER_URL="amqp://synthetic:pass@broker.invalid/vhost",
        CELERY_RESULT_BACKEND="redis://results.invalid/6",
    )
    assert actual.CELERY_BROKER_URL == "amqp://synthetic:pass@broker.invalid/vhost"
    assert actual.CELERY_RESULT_BACKEND == "redis://results.invalid/6"


def test_cached_settings_entrypoint(config, monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "synthetic-offline-jwt-not-for-use")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///synthetic-unused.db")
    redis_url = "rediss://synthetic:p%40ss@cache.invalid/5?ssl_cert_reqs=required"
    monkeypatch.setenv("REDIS_URL", redis_url)
    actual = config.get_settings()
    assert actual.CELERY_BROKER_URL == redis_url
    assert actual.CELERY_RESULT_BACKEND == redis_url
    assert config.get_settings() is actual
