"""Isolated tests: run with --confcutdir=tests/bl3_fetch."""
import socket
import pytest

@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def deny(*a, **kw):
        raise AssertionError('real network forbidden')
    monkeypatch.setattr(socket, 'getaddrinfo', deny)
    original = socket.socket
    def guarded(family=socket.AF_INET, *a, **kw):
        if family == socket.AF_UNIX:
            return original(family, *a, **kw)
        return deny()
    monkeypatch.setattr(socket, 'socket', guarded)
