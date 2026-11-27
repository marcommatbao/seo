"""
GenSeo AI — Scheduler Guard
===========================
Two cross-cutting rules every APScheduler in this app must follow. Both were
found the hard way in Aug 2026, from ops Telegram messages arriving at 15:30
in pairs when the job was configured for 08:30 ICT.

1. `SCHEDULER_TZ` — pass it to EVERY trigger you construct.

   `AsyncIOScheduler(timezone="Asia/Ho_Chi_Minh")` only applies to triggers the
   scheduler builds itself, i.e. `add_job(func, "cron", hour=8)`. When you hand
   `add_job` an already-instantiated `CronTrigger(hour=8, minute=30)`, that
   object froze its own timezone at construction time from `get_localzone()` —
   which inside the container is **UTC**. The scheduler never overrides it, so
   the job silently ran 7 hours late (08:30 UTC = 15:30 ICT) while the code,
   the comments and the scheduler config all said 08:30 ICT.

2. `should_run_schedulers()` — call it once before starting any scheduler.

   The api container runs `uvicorn --workers 2` (backend/Dockerfile CMD) and
   every uvicorn worker is a separate process running the FastAPI lifespan, so
   each worker used to start its own copy of all ~7 schedulers. Every cron job
   fired twice per schedule, doubling every paid API call they make
   (Perplexity/DataForSEO/Gemini) — visible in ops as two identical
   "Telegram connection test OK" messages per daily health sweep.
   APScheduler's `replace_existing` dedupes within ONE scheduler instance only,
   so it cannot help across processes.

   Election is an exclusive flock on a file the workers share via the container
   filesystem: first process in wins and runs the schedulers, the rest skip.
   The lock dies with the process, so killing the elected worker lets the next
   boot re-elect. Override the path with SCHEDULER_LOCK_PATH if the workers
   ever stop sharing /tmp.
"""
from __future__ import annotations

import atexit
import fcntl
import logging
import os

logger = logging.getLogger(__name__)

SCHEDULER_TZ = "Asia/Ho_Chi_Minh"

SCHEDULER_LOCK_PATH = os.getenv("SCHEDULER_LOCK_PATH", "/tmp/genseo-scheduler.lock")

# Module-level so the fd (and therefore the lock) lives as long as the process.
_lock_fd = None
_decision: bool | None = None


def should_run_schedulers() -> bool:
    """True if THIS process won the right to run the scheduled jobs.

    Idempotent: the first call decides, later calls repeat that decision, so
    every scheduler in one process agrees without racing for the lock again.
    """
    global _lock_fd, _decision
    if _decision is not None:
        return _decision
    try:
        fd = os.open(SCHEDULER_LOCK_PATH, os.O_CREAT | os.O_RDWR, 0o644)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        logger.info(
            "Process %s không giữ được scheduler lock — bỏ qua mọi scheduler "
            "(một process khác đang chạy chúng)", os.getpid(),
        )
        _decision = False
        return False
    except OSError as e:
        # Can't create/lock the file at all (read-only fs, odd mount): do NOT
        # silently disable every scheduled job — fall back to running them.
        logger.warning("Không lock được scheduler (%s) — vẫn chạy ở process này", e)
        _decision = True
        return True
    os.write(fd, f"{os.getpid()}\n".encode())
    _lock_fd = fd
    _decision = True
    atexit.register(release_scheduler_lock)
    logger.info("Process %s được bầu chạy scheduler", os.getpid())
    return True


def release_scheduler_lock() -> None:
    global _lock_fd, _decision
    if _lock_fd is not None:
        try:
            fcntl.flock(_lock_fd, fcntl.LOCK_UN)
            os.close(_lock_fd)
        except Exception:
            pass
        _lock_fd = None
    _decision = None
