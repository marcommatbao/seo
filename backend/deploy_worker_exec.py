"""Apply inherited Linux worker-only limits before importing Celery."""
import os
import resource
import sys


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    # Per-process address space hard ceiling (parent AND prefork child).
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    os.execv(sys.executable, [sys.executable, '-m', 'celery', *sys.argv[1:]])


if __name__ == '__main__':
    main()
