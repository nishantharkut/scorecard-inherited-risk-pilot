import socket

import pytest


@pytest.fixture(scope="session", autouse=True)
def offline():
    def unexpected_connection(*args, **kwargs):
        raise AssertionError("Tests must use fake API responses or local snapshots")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket.socket, "connect", unexpected_connection)
        patch.setattr(socket.socket, "connect_ex", unexpected_connection)
        yield
