"""Review 005–007 DDL offline; --apply explicitly uses existing DATABASE_URL.

No Settings/app.main import, dotenv loading, URL fallback, or boot integration.
"""
import argparse
import importlib.util
import os
from pathlib import Path

MIGRATIONS = ('005_backlink_catalog', '006_backlink_brand_profiles',
              '007_backlink_content_workflow')


def modules():
    for name in MIGRATIONS:
        spec = importlib.util.spec_from_file_location(
            name, Path(__file__).parent / 'migrations' / f'{name}.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module


def run_migrations(connection):
    """Caller owns commit/rollback. No engine or transaction is created here."""
    for module in modules():
        module.run_migration(connection)


def print_ddl():
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable, CreateIndex
    for module in modules():
        tables = module.TABLES if hasattr(module, 'TABLES') else module.metadata.sorted_tables
        for table in tables:
            print(str(CreateTable(table).compile(dialect=postgresql.dialect())) + ';')
            for index in sorted(table.indexes, key=lambda item: item.name):
                print(str(CreateIndex(index).compile(dialect=postgresql.dialect())) + ';')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    if not args.apply:
        print_ddl()
        return
    url = os.environ.get('DATABASE_URL')
    if not url:
        parser.error('--apply requires existing DATABASE_URL')
    # Suppress exception details: drivers may include connection credentials.
    try:
        from sqlalchemy import create_engine
        engine = create_engine(url, echo=False, hide_parameters=True)
        try:
            with engine.begin() as connection:
                run_migrations(connection)
        finally:
            engine.dispose()
    except Exception:
        raise SystemExit('Migration failed; connection details suppressed. Verify schema and backup before retry.') from None
    print('Migrations 005–007 completed.')


if __name__ == '__main__':
    main()
