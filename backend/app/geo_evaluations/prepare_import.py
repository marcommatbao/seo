"""Offline conversion only. No database/network/provider imports.
python3 -m app.geo_evaluations.prepare_import --name NAME --output PATH batch-*.json
"""
import argparse
import json
from pathlib import Path
from .contracts import EvaluationCreate, Observation


def convert(paths, name):
    batches = []
    for path in paths:
        raw = json.loads(Path(path).read_text())
        rows = [{k: v for k, v in r.items() if k in Observation.model_fields} for r in raw['results']]
        batches.append({'source_id': Path(path).stem, 'source': 'imported_scan_response',
                        'workspace_id': raw['workspace_id'], 'brand_name': raw['brand_name'],
                        'domain': raw.get('domain'), 'scan_date': raw.get('scan_date'),
                        'expected_platforms': sorted({r['platform'] for r in rows}), 'observations': rows})
    return EvaluationCreate(name=name, batches=batches)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('files', nargs='+')
    args = parser.parse_args()
    data = convert(args.files, args.name)
    Path(args.output).write_text(data.model_dump_json(indent=2))
    print(f'{len(data.batches)} batches; {sum(len(b.observations) for b in data.batches)} observations → {args.output}')
