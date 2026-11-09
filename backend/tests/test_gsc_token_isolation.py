"""Audit C02: a workspace without its own GSC connection must not silently
use workspace 1's Google account (sharing removed in SaaS Phase 3); non-positive
workspace ids never load a token."""
import json
from types import SimpleNamespace

import pytest

import app.config as config
import app.core.key_manager as km


@pytest.fixture()
def manager(tmp_path, monkeypatch):
    monkeypatch.setattr(km, "_get_token_dir", lambda: tmp_path)
    (tmp_path / "gsc_token_ws1.json").write_text(json.dumps({"token": "WS1"}))
    (tmp_path / "gsc_token_ws4.json").write_text(json.dumps({"token": "WS4"}))
    m = km.KeyManager()
    m._cipher = None

    def share(value):
        monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(GSC_SHARED_TOKEN_WORKSPACES=value))
    share("")
    return m, share


def test_own_token_is_used(manager):
    m, _ = manager
    assert m.load_token(4) == {"token": "WS4"}
    assert m.load_token(1) == {"token": "WS1"}


def test_no_fallback_to_ws1_by_default(manager):
    m, _ = manager
    assert m.load_token(5) is None


@pytest.mark.parametrize("ws", [0, -1, -999])
def test_non_positive_workspace_never_loads_a_token(manager, ws):
    m, share = manager
    share("1,2,3")
    assert m.load_token(ws) is None


def test_no_sharing_of_ws1_token_even_if_old_setting_present(manager):
    """SaaS Phase 3: bỏ GSC_SHARED_TOKEN_WORKSPACES — website dùng chung tài khoản Google
    trỏ cùng một kết nối trong google_connections, không mượn token file của ws1."""
    m, share = manager
    share("5, 6")
    assert m.load_token(5) is None
    assert m.load_token(7) is None
