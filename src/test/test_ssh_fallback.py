import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

DEVCONTAINER = Path(__file__).resolve().parents[2] / ".devcontainer"
POST_CREATE = DEVCONTAINER / "post-create.sh"
SNIPPET = DEVCONTAINER / "ssh-agent-fallback.sh"

# no rc files, so only the block under test runs
SHELL_CMD = {"bash": ["bash", "--noprofile", "--norc", "-c"], "zsh": ["zsh", "-f", "-c"]}

# checks which shells are available and skips the test if not installed
SHELLS = [
    pytest.param(shell, marks=pytest.mark.skipif(shutil.which(shell) is None, reason=f"{shell} not installed"))
    for shell in SHELL_CMD
]


def fallback_section() -> str:
    """The SSH AGENT FALLBACK section of post-create.sh, up to the next `# ----------` header."""
    match = re.search(r"^# -+ SSH AGENT FALLBACK -+\n(.*?)^# -+ ", POST_CREATE.read_text(), re.S | re.M)
    assert match, "SSH AGENT FALLBACK section not found in post-create.sh"
    return "log() { :; }\n" + match.group(1)  # log comes from scripts/logging.sh, not needed here


def resolved_sock(shell: str, sock: str | None) -> str:
    """Source the snippet in a fresh shell and return the SSH_AUTH_SOCK it ends up with."""
    env = {k: v for k, v in os.environ.items() if k not in ("SSH_AUTH_SOCK", "BASH_ENV")}
    if sock is not None:
        env["SSH_AUTH_SOCK"] = sock
    cmd = SHELL_CMD[shell] + [f'. "{SNIPPET}"; printf %s "$SSH_AUTH_SOCK"']
    return subprocess.run(cmd, env=env, capture_output=True, text=True, check=True).stdout


def test_snippet_added_once_per_rc_file(tmp_path: Path):
    for _ in range(2):  # a rerun must not append it again
        # cwd: under `bash -c`, BASH_SOURCE is empty, so the section finds the snippet relative to "."
        subprocess.run(
            ["bash", "-c", fallback_section()],
            env={**os.environ, "HOME": str(tmp_path)},
            cwd=DEVCONTAINER,
            check=True,
        )
    for rc in (".bashrc", ".zshrc"):
        assert (tmp_path / rc).read_text().count(SNIPPET.read_text()) == 1


@pytest.mark.parametrize("shell", SHELLS)
def test_working_sock_is_kept(shell: str, tmp_sockets_fxt):
    old, _ = tmp_sockets_fxt
    assert resolved_sock(shell, str(old)) == str(old)  # not swapped for the newer one


@pytest.mark.parametrize("shell", SHELLS)
def test_newest_vscode_sock_is_picked(shell: str, tmp_path: Path, tmp_sockets_fxt):
    _, new = tmp_sockets_fxt
    assert resolved_sock(shell, None) == str(new)
    assert resolved_sock(shell, str(tmp_path / "gone.sock")) == str(new)  # stale value is replaced
