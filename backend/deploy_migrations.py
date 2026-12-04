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


EVIDENCE_009_LOCK_ID = 78128009009


def check_evidence_009(connection):
    """Scoped structural verification, not a proof of arbitrary DDL equivalence."""
    from sqlalchemy import inspect, text
    from app.backlink_catalog.fetch_models import TABLES
    inspector = inspect(connection)
    for table in TABLES:
        actual = {c['name']: c for c in inspector.get_columns(table.name, schema='public')}
        for column in table.columns:
            found = actual.get(column.name)
            if (found is None or found['nullable'] != column.nullable
                    or found['type']._type_affinity != column.type._type_affinity):
                raise ValueError('Evidence schema mismatch')
        pk = inspector.get_pk_constraint(table.name, schema='public')['constrained_columns']
        if pk != [c.name for c in table.primary_key]:
            raise ValueError('Evidence schema mismatch')
        indexes = inspector.get_indexes(table.name, schema='public')
        uniques = inspector.get_unique_constraints(table.name, schema='public')
        for index in table.indexes:
            if not any(i['column_names'] == [c.name for c in index.columns] for i in indexes):
                raise ValueError('Evidence schema mismatch')
        from sqlalchemy import UniqueConstraint, ForeignKeyConstraint
        for constraint in table.constraints:
            if isinstance(constraint, UniqueConstraint):
                if not any(u['column_names'] == [c.name for c in constraint.columns] for u in uniques):
                    raise ValueError('Evidence schema mismatch')
            if isinstance(constraint, ForeignKeyConstraint):
                elements = list(constraint.elements)
                if not any(f['constrained_columns'] == [e.parent.name for e in elements]
                           and f['referred_table'] == elements[0].column.table.name
                           and f.get('referred_schema') in (None, 'public')
                           and f['referred_columns'] == [e.column.name for e in elements]
                           and f.get('options', {}).get('ondelete') == 'RESTRICT'
                           for f in inspector.get_foreign_keys(table.name, schema='public')):
                    raise ValueError('Evidence schema mismatch')
    if connection.execute(text("""SELECT EXISTS (
        SELECT 1 FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
        JOIN pg_namespace n ON n.oid=c.relnamespace
        JOIN pg_proc p ON p.oid=t.tgfoid JOIN pg_namespace pn ON pn.oid=p.pronamespace
        WHERE n.nspname='public' AND c.relname='bl_fetch_captures'
          AND t.tgname='bl_fetch_capture_immutable' AND NOT t.tgisinternal
          AND t.tgenabled='O' AND t.tgtype=27 AND pn.nspname='public'
          AND p.proname='bl_fetch_capture_immutable'
          AND p.prosrc LIKE '%RAISE EXCEPTION ''immutable_evidence_capture''%'
    )""")).scalar_one() is not True:
        raise ValueError('Evidence schema mismatch')


def startup_evidence_009():
    """Only 009, injected DSN, bounded transaction; never imports app models/config."""
    engine = None
    try:
        from sqlalchemy import create_engine, inspect, text
        from sqlalchemy.engine import make_url
        url = os.environ.get('DATABASE_URL')
        if not url or make_url(url).get_backend_name() != 'postgresql':
            raise ValueError()
        engine = create_engine(url, echo=False, hide_parameters=True)
        if engine.dialect.name != 'postgresql':
            raise ValueError()
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            connection.execute(text("SET LOCAL statement_timeout = '30s'"))
            connection.execute(text('SELECT pg_advisory_xact_lock(:lock_id)'),
                               {'lock_id': EVIDENCE_009_LOCK_ID})
            inspector = inspect(connection)
            if (inspector.default_schema_name != 'public'
                    or 'workspaces' not in inspector.get_table_names(schema='public')
                    or connection.execute(text(
                        "SELECT to_regclass('workspaces') = to_regclass('public.workspaces')"
                    )).scalar_one() is not True):
                raise ValueError()
            connection.execute(text('SET LOCAL search_path = public'))
            spec = importlib.util.spec_from_file_location('startup_evidence_009',
                Path(__file__).parent / 'migrations' / '009_backlink_evidence_jobs.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.run_migration(connection)
            check_evidence_009(connection)
    except Exception:
        raise ValueError('Evidence startup migration failed; details suppressed.') from None
    finally:
        if engine is not None:
            engine.dispose()


CATALOG_005007_LOCK_ID = 78128005007


def check_catalog_005007(connection, schema='public', *, existing_only=False):
    """Check model columns/PKs/FKs and unique/index keys, not all DDL semantics.

    External FK stubs in 007 are resolved by its metadata, never created here.
    No defaults, seeds, check expressions or ORM immutability are changed/proven.
    """
    from sqlalchemy import ForeignKeyConstraint, UniqueConstraint, inspect
    inspector = inspect(connection)
    existing = set(inspector.get_table_names(schema=schema))
    for module in modules():
        tables = module.TABLES if hasattr(module, 'TABLES') else module.metadata.sorted_tables
        for table in tables:
            if table.name not in existing:
                if existing_only:
                    continue
                raise ValueError('Catalog schema mismatch')
            actual = {c['name']: c for c in inspector.get_columns(table.name, schema=schema)}
            for column in table.columns:
                found = actual.get(column.name)
                if (found is None or found['nullable'] != column.nullable
                        or found['type']._type_affinity != column.type._type_affinity
                        or (getattr(column.type, 'length', None) is not None
                            and getattr(found['type'], 'length', None) != column.type.length)):
                    raise ValueError('Catalog schema mismatch')
            if inspector.get_pk_constraint(table.name, schema=schema)['constrained_columns'] != [c.name for c in table.primary_key]:
                raise ValueError('Catalog schema mismatch')
            indexes = inspector.get_indexes(table.name, schema=schema)
            uniques = inspector.get_unique_constraints(table.name, schema=schema)
            for index in table.indexes:
                if not any(i['column_names'] == [c.name for c in index.columns]
                           and bool(i.get('unique')) == bool(index.unique) for i in indexes):
                    raise ValueError('Catalog schema mismatch')
            for constraint in table.constraints:
                if isinstance(constraint, UniqueConstraint):
                    if not any(u['column_names'] == [c.name for c in constraint.columns] for u in uniques):
                        raise ValueError('Catalog schema mismatch')
                if isinstance(constraint, ForeignKeyConstraint):
                    elements = list(constraint.elements)
                    if not any(f['constrained_columns'] == [e.parent.name for e in elements]
                               and f['referred_table'] == elements[0].column.table.name
                               and f.get('referred_schema') in (None, schema)
                               and f['referred_columns'] == [e.column.name for e in elements]
                               and f.get('options', {}).get('ondelete') == constraint.ondelete
                               for f in inspector.get_foreign_keys(table.name, schema=schema)):
                        raise ValueError('Catalog schema mismatch')


def startup_catalog_005007():
    """Only 005–007, explicit injected PostgreSQL URL, bounded atomic startup."""
    engine = None
    try:
        from sqlalchemy import create_engine, inspect, text
        from sqlalchemy.engine import make_url
        url = os.environ.get('DATABASE_URL')
        if not url or make_url(url).get_backend_name() != 'postgresql':
            raise ValueError()
        engine = create_engine(url, echo=False, hide_parameters=True)
        if engine.dialect.name != 'postgresql':
            raise ValueError()
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            connection.execute(text("SET LOCAL statement_timeout = '30s'"))
            connection.execute(text('SELECT pg_advisory_xact_lock(:lock_id)'),
                               {'lock_id': CATALOG_005007_LOCK_ID})
            inspector = inspect(connection)
            if (inspector.default_schema_name != 'public'
                    or 'workspaces' not in inspector.get_table_names(schema='public')
                    or connection.execute(text(
                        "SELECT to_regclass('workspaces') = to_regclass('public.workspaces')"
                    )).scalar_one() is not True):
                raise ValueError()
            connection.execute(text('SET LOCAL search_path = public'))
            check_catalog_005007(connection, existing_only=True)
            run_migrations(connection)
            check_catalog_005007(connection)
    except Exception:
        raise ValueError('Catalog startup migration failed; details suppressed.') from None
    finally:
        if engine is not None:
            try:
                engine.dispose()
            except Exception:
                raise ValueError('Catalog startup migration failed; details suppressed.') from None


if __name__ == '__main__':
    main()
