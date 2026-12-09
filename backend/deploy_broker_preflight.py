"""Bounded read-only Redis gate. Never opens a Kombu channel (which can mutate).

Queue provenance is inspected only at a point in time. Ordinary producers are
trusted: this is not a broker ACL and offers no absolute race guarantee.
No broker payload or URL is logged.
"""
import json
import time

QUEUE = 'bl3_evidence'
MAX_ENTRIES = 1000
MAX_BYTES = 1024 * 1024


def verify(client, channel, deadline=None):
    deadline = time.monotonic() + 5 if deadline is None else deadline
    prefix = channel.global_keyprefix

    def check():
        if time.monotonic() >= deadline:
            raise ValueError('inspection budget exceeded')

    def empty_queues():
        for priority in channel.priority_steps:
            check()
            if client.llen(prefix + channel._q_for_pri(QUEUE, priority)):
                raise ValueError('dedicated queue backlog')

    empty_queues()
    # CLIENT LIST exposes command but not BRPOP arguments. Unknown blocking
    # consumers cannot establish provenance and therefore cannot be admitted.
    clients = client.client_list()
    if len(clients) > MAX_ENTRIES:
        raise ValueError('consumer inventory exceeds budget')
    for consumer in clients:
        check()
        # Ordinary API/cache/Connect clients are allowed. A blocked flag alone
        # also covers unrelated stream/sorted-set reads, not list consumers.
        if str(consumer.get('cmd', '')).lower() in ('brpop', 'blpop', 'blmove', 'brpoplpush', 'blmpop'):
            raise ValueError('unknown blocking consumer provenance')
    key = prefix + channel.unacked_key
    if client.hlen(key) > MAX_ENTRIES or client.zcard(prefix + channel.unacked_index_key) > MAX_ENTRIES:
        raise ValueError('delivery inventory exceeds budget')
    cursor, seen, size = 0, set(), 0
    while True:
        check()
        cursor, entries = client.hscan(key, cursor=cursor, count=50)
        for tag, raw in entries.items():
            check()
            if client.zscore(prefix + channel.unacked_index_key, tag) is None:
                raise ValueError('orphan delivery')
            seen.add(tag)
            size += len(raw)
            if len(seen) > MAX_ENTRIES or size > MAX_BYTES:
                raise ValueError('delivery inventory exceeds budget')
            try:
                message, exchange, routing = json.loads(raw)
                info = message['properties']['delivery_info']
                if not isinstance(exchange, str) or not isinstance(routing, str) or not isinstance(info, dict):
                    raise ValueError()
                # Only direct/default routing with consistent delivery metadata
                # establishes that an entry belongs to an unrelated legacy queue.
                if routing == QUEUE or info.get('routing_key') == QUEUE or exchange == QUEUE:
                    raise ValueError()
                if exchange not in ('', routing) or info.get('routing_key') != routing or info.get('exchange') != exchange or not routing:
                    raise ValueError()
            except Exception:
                raise ValueError('matching or unknown delivery provenance') from None
        if not cursor:
            break
    # Orphan reservation indexes cannot establish queue provenance.
    if client.zcard(prefix + channel.unacked_index_key) != len(seen) or client.hlen(key) != len(seen):
        raise ValueError('inconsistent delivery inventory')
    empty_queues()
    check()


def _run():
    client = None
    try:
        from app.config import get_settings
        from kombu import Connection
        from kombu.transport.redis import Channel
        from redis import Redis
        url = get_settings().CELERY_BROKER_URL
        connection = Connection(url)
        if connection.transport.driver_type != 'redis' or connection.transport_options:
            raise ValueError('unsupported broker transport')
        # Read library defaults and its actual priority-key builder without
        # instantiating Channel: __init__ may restore deliveries/write keys.
        channel = Channel.__new__(Channel)
        client = Redis.from_url(url, socket_timeout=1, socket_connect_timeout=1,
                                retry_on_timeout=False)
        verify(client, channel)
    except Exception:
        raise ValueError('BL3 broker preflight failed; provenance/empty broker state not proven; details suppressed.') from None
    finally:
        if client is not None:
            client.close()


def run():
    # Wall-clock bound includes settings/imports, DNS and Redis response parsing.
    import subprocess
    import sys
    from pathlib import Path
    try:
        subprocess.run([sys.executable, str(Path(__file__).resolve())],
                       check=True, timeout=8, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    except Exception:
        raise ValueError('BL3 broker preflight failed; details suppressed.') from None


if __name__ == '__main__':
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    _run()
