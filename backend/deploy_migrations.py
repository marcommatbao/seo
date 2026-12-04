"""Review 005–007 DDL offline; 008 requires --include-publication-008.

--apply and --check-publication-008 use only injected DATABASE_URL.

No Settings/app.main import, dotenv loading, or URL fallback.
Startup uses the separate opt-in 008-only function below.
"""
import argparse
import importlib.util
import os
import re
from pathlib import Path

MIGRATIONS = ('005_backlink_catalog', '006_backlink_brand_profiles',
              '007_backlink_content_workflow')


def modules(include_publication_008=False):
    names = MIGRATIONS + (('008_workspace_publishing_permission',) if include_publication_008 else ())
    for name in names:
        spec = importlib.util.spec_from_file_location(
            name, Path(__file__).parent / 'migrations' / f'{name}.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module


def run_migrations(connection, include_publication_008=False):
    """Caller owns commit/rollback. No engine or transaction is created here."""
    for module in modules(include_publication_008):
        module.run_migration(connection)


def print_ddl(include_publication_008=False):
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable, CreateIndex
    for module in modules(include_publication_008):
        if hasattr(module, 'DDL'):
            print(module.DDL + ';')
            continue
        tables = module.TABLES if hasattr(module, 'TABLES') else module.metadata.sorted_tables
        for table in tables:
            print(str(CreateTable(table).compile(dialect=postgresql.dialect())) + ';')
            for index in sorted(table.indexes, key=lambda item: item.name):
                print(str(CreateIndex(index).compile(dialect=postgresql.dialect())) + ';')


def check_publication_008(connection, schema=None):
    """Inspect metadata only; mismatch raises without SQL/schema details."""
    from sqlalchemy import Boolean, inspect
    columns = inspect(connection).get_columns('workspaces', schema=schema)
    column = next((c for c in columns if c['name'] == 'publishing_enabled'), None)
    if column is None:
        raise ValueError('Publication schema mismatch')
    default = str(column.get('default', '')).strip().lower()
    default = re.sub(r'::(?:pg_catalog\.)?boolean$', '', default).strip()
    default = default.strip('()').strip().strip("'")
    if (not isinstance(column['type'], Boolean)
            or column['nullable'] is not False or default not in ('false', '0')):
        raise ValueError('Publication schema mismatch')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--include-publication-008', action='store_true')
    parser.add_argument('--check-publication-008', action='store_true')
    args = parser.parse_args(argv)
    if args.check_publication_008 and (args.apply or args.include_publication_008):
        parser.error('--check-publication-008 must be used alone')
    if not args.apply and not args.check_publication_008:
        print_ddl(args.include_publication_008)
        return
    url = os.environ.get('DATABASE_URL')
    if not url:
        parser.error(('--check-publication-008' if args.check_publication_008 else '--apply')
                     + ' requires existing DATABASE_URL')
    # Suppress exception details: drivers may include connection credentials.
    try:
        from sqlalchemy import create_engine
        engine = create_engine(url, echo=False, hide_parameters=True)
        try:
            if args.check_publication_008:
                with engine.connect() as connection:
                    check_publication_008(connection)
            else:
                if args.include_publication_008 and engine.dialect.name != 'postgresql':
                    raise ValueError('Publication live apply requires PostgreSQL')
                with engine.begin() as connection:
                    run_migrations(connection, args.include_publication_008)
                    if args.include_publication_008:
                        check_publication_008(connection)
        finally:
            engine.dispose()
    except Exception:
        message = ('Publication schema check failed; details suppressed.'
                   if args.check_publication_008 else
                   'Migration failed; connection details suppressed. Verify schema and backup before retry.')
        raise SystemExit(message) from None
    if args.check_publication_008:
        print('Publication 008 schema check passed.')
    else:
        print('Migrations 005–008 completed.' if args.include_publication_008
              else 'Migrations 005–007 completed.')


# Stable application-specific transaction lock shared by startup replicas.
PUBLICATION_008_LOCK_ID = 78128008008


def startup_publication_008():
    """Injected URL only; one bounded transaction applying only 008."""
    url = os.environ.get('DATABASE_URL')
    if not url:
        raise ValueError('Publication startup migration failed')
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.engine import make_url
    if make_url(url).get_backend_name() != 'postgresql':
        raise ValueError('Publication startup migration failed')
    engine = create_engine(url, echo=False, hide_parameters=True)
    try:
        if engine.dialect.name != 'postgresql':
            raise ValueError('Publication startup migration failed')
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            connection.execute(text("SET LOCAL statement_timeout = '30s'"))
            connection.execute(text('SELECT pg_advisory_xact_lock(:lock_id)'),
                               {'lock_id': PUBLICATION_008_LOCK_ID})
            inspector = inspect(connection)
            if (inspector.default_schema_name != 'public'
                    or 'workspaces' not in inspector.get_table_names(schema='public')
                    or connection.execute(text(
                        "SELECT to_regclass('workspaces') = to_regclass('public.workspaces')"
                    )).scalar_one() is not True):
                raise ValueError('Publication startup migration failed')
            names = {c['name'] for c in inspector.get_columns('workspaces', schema='public')}
            if 'publishing_enabled' not in names:
                spec = importlib.util.spec_from_file_location(
                    'startup_publication_008', Path(__file__).parent / 'migrations' /
                    '008_workspace_publishing_permission.py')
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                module.run_migration(connection, schema='public')
            check_publication_008(connection, schema='public')
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
