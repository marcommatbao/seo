"""Offline AST drift check. No app/provider imports, environment reads or network.

Candidates are heuristics, not a complete call graph or runtime spending cap.
Review the manifest explicitly; this tool never auto-accepts new callsites.
"""
import ast
import hashlib
import json
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name('paid_sinks_manifest.json')
SDK_METHODS = {'generate_content', 'generate_content_async', 'generate_content_stream',
               'generate_images', 'embed_content', 'predict'}
HTTP_METHODS = {'get', 'post', 'put', 'patch', 'delete', 'request', 'send'}
HTTP_RECEIVERS = {'client', 'c', 'http', 'httpx', 'requests', 'session', 'http_client'}
CLASSES = {'paid', 'potential-paid', 'metadata', 'external-review', 'false-positive'}


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return dotted(node.value) + '.' + node.attr
    if isinstance(node, ast.Call):
        return dotted(node.func) + '()'
    return ''


def scan_source(source, path):
    tree = ast.parse(source, filename=path)
    rows, counts = [], {}

    class Visitor(ast.NodeVisitor):
        scope = []

        def visit_FunctionDef(self, node):
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

        visit_AsyncFunctionDef = visit_FunctionDef
        visit_ClassDef = visit_FunctionDef

        def visit_Call(self, node):
            name = dotted(node.func)
            method = name.rsplit('.', 1)[-1]
            receiver = name.split('.')[-2] if '.' in name else ''
            kind = None
            if method in SDK_METHODS:
                kind = 'model'
            elif name.endswith(('.completions.create', '.responses.create', '.caches.create')):
                kind = 'cache' if '.caches.' in name else 'model'
            elif method == 'query' and any(k.arg == 'job_config' for k in node.keywords):
                kind = 'bigquery'
            elif method in HTTP_METHODS and (receiver in HTTP_RECEIVERS or re.fullmatch(r'_?client[0-9]*', receiver)
                                             or receiver.endswith('_client')):
                # Dictionary .get('field') is a common false positive. Dynamic
                # URLs remain candidates; no runtime values are evaluated.
                first = node.args[0] if node.args else None
                if not (method == 'get' and isinstance(first, ast.Constant)
                        and isinstance(first.value, str) and '://' not in first.value):
                    kind = 'http-candidate'
            if kind:
                scope = '.'.join(self.scope) or '<module>'
                base = f'{path}:{scope}:{name}'
                counts[base] = counts.get(base, 0) + 1
                rows.append({'id': f'{base}:{counts[base]}', 'path': path,
                             'line': node.lineno, 'kind': kind,
                             'sha256': hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()})
            self.generic_visit(node)

    Visitor().visit(tree)
    return rows


def scan(root=ROOT):
    rows = []
    for folder in ('backend/app', 'connect'):
        for path in sorted((root / folder).rglob('*.py')):
            if any(p in {'tests', '.venv', 'venv', '__pycache__'} for p in path.parts):
                continue
            rows.extend(scan_source(path.read_text(encoding='utf-8'), path.relative_to(root).as_posix()))
    return sorted(rows, key=lambda r: r['id'])


def audit(rows, manifest):
    reviewed = {r['id']: r for r in manifest['callsites']}
    if len(reviewed) != len(manifest['callsites']):
        raise ValueError('Duplicate manifest IDs')
    result = []
    for row in rows:
        entry = reviewed.get(row['id'], {})
        status = ('unclassified' if not entry else
                  'changed' if entry.get('sha256') != row['sha256'] else
                  'invalid' if entry.get('classification') not in CLASSES or not entry.get('sink_id') else
                  'reviewed')
        result.append({**row, 'status': status, 'sink_id': entry.get('sink_id'),
                       'classification': entry.get('classification')})
    present = {r['id'] for r in rows}
    stale = sorted(set(reviewed) - present)
    return {'schema': 1, 'runtime_cap': False, 'completeness': 'heuristic; human review required',
            'callsites': result, 'stale_ids': stale}


def main():
    report = audit(scan(), json.loads(MANIFEST.read_text(encoding='utf-8')))
    print(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2))
    return int(bool(report['stale_ids']) or any(r['status'] != 'reviewed' for r in report['callsites']))


if __name__ == '__main__':
    sys.exit(main())
