"""Nullable observation fields. Default: DDL only, no configuration/DB import.
Operator: run_migration(connection) in a caller-owned transaction after backup.
No backfill: historical feature presence is unknowable from brand citation.
Rollback: roll back the transaction on failure; retain populated columns on downgrade.
"""
from sqlalchemy import inspect, text

COLUMNS = {
    'has_ai_overview': 'BOOLEAN',
    'measurement_status': 'VARCHAR(32)',
    'error_reason': 'VARCHAR(64)',
    'observation_provenance': 'VARCHAR(64)',
    'observed_at': 'TIMESTAMP WITH TIME ZONE',
    'references_complete': 'BOOLEAN',
    'source_references': 'JSON',
    'real_call_verified': 'BOOLEAN',
}


def run_migration(connection):
    existing = {c['name'] for c in inspect(connection).get_columns('ai_visibility_results')}
    for name, kind in COLUMNS.items():
        if name not in existing:
            connection.execute(text(f'ALTER TABLE ai_visibility_results ADD COLUMN {name} {kind}'))


if __name__ == '__main__':
    for name, kind in COLUMNS.items():
        print(f'ALTER TABLE ai_visibility_results ADD COLUMN IF NOT EXISTS {name} {kind};')
