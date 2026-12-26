"""Single-instance guard: at most one agent per user session.

The watchdog task and the Electron shell can both launch ``main.py`` at logon.
Their own "already running?" checks probe a port or ``/health``, neither of which
is up until the pipeline finishes loading, so both used to win. The result was
two agents sharing one microphone, GPU, ``agent.db`` and mouse.

This is an OS file lock rather than a pidfile: the kernel drops it when the
process dies for any reason, so a crash can never leave a stale lock behind.
The lock is per user, not per checkout, because the contended resources are the
machine's mouse, microphone and ports. (Windows and WSL have separate home
directories, so an agent in each is not detected here.)

Fail-open: if the lock file cannot be used at all, the agent still starts. Losing
desktop control is worse for this user than losing duplicate detection.
"""

from __future__ import annotations

import errno
import logging
import os
import sys
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

# Windows byte locks are mandatory, so lock a byte far past the PID text to keep
# the file readable by a process that lost the race.
_LOCK_OFFSET = 1 << 20

# Module-level on purpose: the lock lives as long as this descriptor is open.
_fd: Optional[int] = None


def _lock_path() -> Path:
    return Path.home() / ".claude" / "desktop_agent" / "agent.lock"


def _try_lock(fd: int) -> bool:
    """Take the lock without blocking. False if held; OSError if unsupported."""
    if sys.platform == "win32":
        import msvcrt
        os.lseek(fd, _LOCK_OFFSET, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EDEADLK):
                return False
            raise
        return True
    import fcntl
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def acquire() -> bool:
    """Return False only when another live agent holds the lock. Never raises."""
    global _fd
    if _fd is not None:
        return True
    fd = None
    try:
        path = _lock_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        if not _try_lock(fd):
            os.close(fd)
            return False
    except OSError as exc:
        log.warning("Single-instance lock unavailable (%s) — starting without it", exc)
        if fd is not None:
            os.close(fd)
        return True
    _fd = fd
    try:
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, str(os.getpid()).encode("ascii"))
    except OSError as exc:
        log.debug("Could not record pid in the instance lock: %s", exc)
    return True


def holder_pid() -> Optional[int]:
    """PID recorded by the current holder, for log messages only."""
    try:
        return int(_lock_path().read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None


def release() -> None:
    """Drop the lock early (tests). Process exit releases it automatically."""
    global _fd
    if _fd is not None:
        os.close(_fd)
        _fd = None
