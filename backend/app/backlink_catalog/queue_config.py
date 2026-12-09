"""BL3 queue selection shared by producers and read-only diagnostics."""
import os

DEDICATED_QUEUE = 'bl3_evidence'


def queue_name():
    value = os.environ.get('BL3_QUEUE', 'low_priority')
    if value not in ('low_priority', DEDICATED_QUEUE):
        raise ValueError('BL3_QUEUE must be low_priority or bl3_evidence')
    return value
