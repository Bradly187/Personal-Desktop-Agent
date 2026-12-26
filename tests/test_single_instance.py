"""D040 — only one agent may run per user, and a crash never leaves a stale lock."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

from core import single_instance

_ROOT = Path(__file__).resolve().parent.parent

# Child: take the lock at argv[1], report the result, hold it until stdin closes.
_CHILD = """
import sys
from pathlib import Path
from core import single_instance as si
si._lock_path = lambda: Path(sys.argv[1])
print(si.acquire(), flush=True)
sys.stdin.read()
"""


@pytest.fixture
def lock(tmp_path, monkeypatch):
    path = tmp_path / "state" / "agent.lock"
    monkeypatch.setattr(single_instance, "_lock_path", lambda: path)
    monkeypatch.setattr(single_instance, "_fd", None)
    yield path
    single_instance.release()


@pytest.fixture
def other_agent(lock):
    procs = []

    def start():
        proc = subprocess.Popen(
            [sys.executable, "-c", _CHILD, str(lock)], cwd=_ROOT,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        )
        procs.append(proc)
        return proc, proc.stdout.readline().strip()

    yield start
    for proc in procs:
        proc.kill()
        proc.communicate()


def test_second_process_is_refused_and_can_name_the_holder(lock, other_agent):
    proc, got = other_agent()
    assert got == "True"
    assert single_instance.acquire() is False
    # Read by the loser while the lock is held (Windows locks are mandatory).
    assert single_instance.holder_pid() is not None


def test_killed_holder_leaves_no_stale_lock(lock, other_agent):
    proc, got = other_agent()
    assert got == "True"
    proc.kill()
    proc.wait(timeout=10)
    # A Windows venv python.exe is a launcher; its child can outlive it briefly.
    deadline = time.monotonic() + 5
    while not single_instance.acquire():
        assert time.monotonic() < deadline, "lock survived its holder"
        time.sleep(0.05)


def test_acquire_is_idempotent_and_blocks_others(lock, other_agent):
    assert single_instance.acquire() is True
    assert single_instance.acquire() is True
    assert other_agent()[1] == "False"


def test_unusable_lock_path_fails_open(tmp_path, monkeypatch):
    blocker = tmp_path / "file"
    blocker.write_text("not a directory")
    monkeypatch.setattr(single_instance, "_lock_path", lambda: blocker / "agent.lock")
    monkeypatch.setattr(single_instance, "_fd", None)
    assert single_instance.acquire() is True


def test_main_exits_cleanly_without_starting_a_second_pipeline(monkeypatch):
    import main
    monkeypatch.setattr(sys, "argv", ["main.py"])
    monkeypatch.setattr(main, "_configure_logging", lambda debug: None)
    monkeypatch.setattr(main, "_raise_windows_timer_resolution", lambda: None)
    monkeypatch.setattr(single_instance, "acquire", lambda: False)

    def _must_not_run(*_a, **_k):
        raise AssertionError("second pipeline started")
    monkeypatch.setattr(main, "_run_pipeline", _must_not_run)

    assert main.main() is None   # returns normally → exit code 0
