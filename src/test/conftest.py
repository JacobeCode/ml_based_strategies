import os
import socket
import time
import uuid
from pathlib import Path

import pytest


def make_socket(path: Path, mtime: float | None = None) -> Path:
    sock = socket.socket(socket.AF_UNIX)
    sock.bind(str(path))  # creates the socket file; it stays after close
    sock.close()
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


@pytest.fixture
def tmp_sockets_fxt():
    """An older and a newer fake VS Code agent socket directly in /tmp, where the snippet searches."""
    tag = uuid.uuid4().hex
    # the newer socket sorts last by name, so only a sort by time picks it
    old = Path(f"/tmp/vscode-ssh-auth-pytest-{tag}-a-old.sock")
    new = Path(f"/tmp/vscode-ssh-auth-pytest-{tag}-b-new.sock")
    try:
        now = time.time()
        make_socket(old, now - 3600)
        make_socket(new, now + 60)  # future mtime so it beats any real VS Code socket
        yield old, new
    finally:
        old.unlink(missing_ok=True)  # only the two files this fixture created
        new.unlink(missing_ok=True)
