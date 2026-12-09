"""Foreground API launcher. Importing this module never imports the application."""
import os
import re
import sys


def command(port=None):
    value = os.environ.get('PORT', '8000') if port is None else port
    if not re.fullmatch(r'[0-9]{1,5}', value) or not 1 <= int(value) <= 65535:
        raise ValueError('PORT must be an integer from 1 to 65535')
    return [sys.executable, '-m', 'uvicorn', 'app.main:app',
            '--host', '0.0.0.0', '--port', str(int(value))]


def publication_migration_enabled():
    value = os.environ.get('APPLY_WORKSPACE_PUBLICATION_MIGRATION', 'false')
    if value not in ('true', 'false'):
        raise ValueError('APPLY_WORKSPACE_PUBLICATION_MIGRATION must be true or false')
    return value == 'true'


def evidence_migration_enabled():
    value = os.environ.get('APPLY_BACKLINK_EVIDENCE_MIGRATION', 'false')
    if value not in ('true', 'false'):
        raise ValueError('APPLY_BACKLINK_EVIDENCE_MIGRATION must be true or false')
    return value == 'true'


def catalog_migration_enabled():
    value = os.environ.get('APPLY_BACKLINK_CATALOG_MIGRATION', 'false')
    if value not in ('true', 'false'):
        raise ValueError('APPLY_BACKLINK_CATALOG_MIGRATION must be true or false')
    return value == 'true'


def main():
    try:
        from deploy_worker import enabled as worker_enabled
        start_worker = worker_enabled()
        args = command()
        catalog_enabled = catalog_migration_enabled()
        enabled = publication_migration_enabled()
        evidence_enabled = evidence_migration_enabled()
    except ValueError as error:
        raise SystemExit(str(error)) from None
    if start_worker:
        try:
            from deploy_broker_preflight import run
            run()
        except Exception:
            raise SystemExit('BL3 broker preflight failed; details suppressed.') from None
    if catalog_enabled:
        try:
            from deploy_migrations import startup_catalog_005007
            startup_catalog_005007()
        except Exception:
            raise SystemExit('Catalog startup migration failed; details suppressed.') from None
        print('catalog005007 schema verified', flush=True)
    if enabled:
        try:
            from deploy_migrations import startup_publication_008
            startup_publication_008()
        except Exception:
            raise SystemExit('Publication startup migration failed; details suppressed.') from None
        print('publication008 schema verified', flush=True)
    if evidence_enabled:
        try:
            from deploy_migrations import startup_evidence_009
            startup_evidence_009()
        except Exception:
            raise SystemExit('Evidence startup migration failed; details suppressed.') from None
        print('evidence009 schema verified', flush=True)
    if start_worker:
        from deploy_worker import supervise
        raise SystemExit(supervise(args))
    os.execv(sys.executable, args)


if __name__ == '__main__':
    main()
