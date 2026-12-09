"""Linux same-container supervisor. No restart loop and no application imports."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

RSS_LIMIT = 384 * 1024 * 1024
GRACE_SECONDS = 60


def enabled():
    value = os.environ.get('START_BL3_WORKER', 'false')
    if value not in ('true', 'false'):
        raise ValueError('START_BL3_WORKER must be true or false')
    if value == 'true':
        if os.environ.get('BL3_QUEUE') != 'bl3_evidence':
            raise ValueError('START_BL3_WORKER requires BL3_QUEUE=bl3_evidence')
        if os.environ.get('BL3_PERIODIC_TICK_ENABLED', 'false') != 'false':
            raise ValueError('START_BL3_WORKER requires BL3_PERIODIC_TICK_ENABLED=false')
    return value == 'true'


def worker_command():
    return [sys.executable, str(Path(__file__).with_name('deploy_worker_exec.py')), '-A', 'app.bl3_celery:celery_app',
            'worker', '--queues=bl3_evidence', '--concurrency=1', '--pool=prefork',
            '--prefetch-multiplier=1', '--max-tasks-per-child=20',
            '--max-memory-per-child=131072', '--without-gossip', '--without-mingle',
            '--hostname=bl3@%h', '--loglevel=WARNING']


def group_rss(pgid):
    total = 0
    for path in Path('/proc').glob('[0-9]*/stat'):
        try:
            fields = path.read_text().rsplit(')', 1)[1].split()
            if int(fields[2]) == pgid:
                total += int(fields[21]) * os.sysconf('SC_PAGE_SIZE')
        except (FileNotFoundError, ProcessLookupError):
            continue
    return total


def stop_group(child, sig):
    try:
        os.killpg(child.pid, sig)
    except ProcessLookupError:
        pass


def supervise(api_args):
    children = []
    stopping = False

    def request_stop(signum, frame):
        nonlocal stopping
        stopping = True

    previous = {s: signal.signal(s, request_stop) for s in (signal.SIGINT, signal.SIGTERM)}
    result = 1
    try:
        for args in (api_args, worker_command()):
            if stopping:
                break
            children.append(subprocess.Popen(args, start_new_session=True))
        while not stopping:
            if any(child.poll() is not None for child in children):
                print('API/BL3 child exited; stopping container lifecycle.', flush=True)
                break  # Even an unexpected clean exit fails the container lifecycle.
            if group_rss(children[-1].pid) > RSS_LIMIT:
                print('BL3 worker RSS budget exceeded; stopping container lifecycle.', flush=True)
                break
            time.sleep(0.1)
        if stopping:
            result = 0
    finally:
        for child in children:
            stop_group(child, signal.SIGTERM)
        deadline = time.monotonic() + GRACE_SECONDS
        # Include descendants even when their original group leader has exited.
        while time.monotonic() < deadline:
            for child in children:
                child.poll()
            if all(group_rss(child.pid) == 0 for child in children):
                break
            time.sleep(0.1)
        for child in children:
            stop_group(child, signal.SIGKILL)
            child.wait()
        for sig, handler in previous.items():
            signal.signal(sig, handler)
    return result
