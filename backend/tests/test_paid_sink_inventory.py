"""Run with unittest directly: avoids app conftest/startup and provider imports."""
import importlib.util
import json
from pathlib import Path
import unittest

TOOL = Path(__file__).resolve().parents[1] / 'scripts' / 'audit_paid_sinks.py'
spec = importlib.util.spec_from_file_location('paid_sink_audit', TOOL)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class PaidSinkInventoryTests(unittest.TestCase):
    def test_provider_patterns(self):
        source = '''
async def probe():
    await client.aio.models.generate_content(contents='PRIVATE')
    await client.chat.completions.create(model='example')
    await client.responses.create(input='PRIVATE')
    await client.aio.caches.create(config={})
    client.query(sql, job_config=config)
    await client.post('https://example.test', headers={'Authorization': 'SECRET'})
    await requests.get(url)
    data.get('field')
    db.query(Model)
'''
        rows = audit.scan_source(source, 'synthetic.py')
        self.assertEqual([r['kind'] for r in rows],
                         ['model', 'model', 'model', 'cache', 'bigquery', 'http-candidate', 'http-candidate'])
        self.assertNotIn('SECRET', json.dumps(rows))
        self.assertNotIn('PRIVATE', json.dumps(rows))

    def test_drift_and_review(self):
        rows = audit.scan_source('client.models.generate_content(x)', 'sample.py')
        manifest = {'callsites': [{**rows[0], 'sink_id': 'GEMINI-TEXT', 'classification': 'paid'}]}
        self.assertEqual(audit.audit(rows, manifest)['callsites'][0]['status'], 'reviewed')
        changed = audit.scan_source('client.models.generate_content(y)', 'sample.py')
        self.assertEqual(audit.audit(changed, manifest)['callsites'][0]['status'], 'changed')
        new = audit.scan_source('client.post(url)', 'new.py')
        self.assertEqual(audit.audit(new, manifest)['callsites'][0]['status'], 'unclassified')
        self.assertTrue(audit.audit([], manifest)['stale_ids'])
        manifest['callsites'][0]['classification'] = 'free-assumed'
        self.assertEqual(audit.audit(rows, manifest)['callsites'][0]['status'], 'invalid')
        manifest['callsites'] *= 2
        with self.assertRaises(ValueError):
            audit.audit(rows, manifest)

    def test_actual_reviewed_locations(self):
        rows = audit.scan()
        manifest = json.loads(audit.MANIFEST.read_text())
        report = audit.audit(rows, manifest)
        self.assertFalse(report['stale_ids'])
        self.assertEqual({r['status'] for r in report['callsites']}, {'reviewed'})
        expected = {
            ('backend/app/services/content_engine.py', 'cache'),
            ('backend/app/services/ai_visibility_service.py', 'model'),
            ('backend/app/services/competitive_intel_service.py', 'http-candidate'),
            ('backend/app/services/imagen_service.py', 'model'),
            ('backend/app/cdp/service.py', 'bigquery'),
            ('backend/app/services/content_quality.py', 'http-candidate'),
            ('backend/app/services/api_health_service.py', 'model'),
        }
        self.assertTrue(expected <= {(r['path'], r['kind']) for r in rows})
        self.assertFalse(report['runtime_cap'])

    def test_deterministic_and_line_shift(self):
        source = 'client.post(url)'
        first = audit.scan_source(source, 'example.py')
        second = audit.scan_source('\n\n' + source, 'example.py')
        self.assertEqual(first[0]['id'], second[0]['id'])
        self.assertEqual(first[0]['sha256'], second[0]['sha256'])
        self.assertNotEqual(first[0]['line'], second[0]['line'])
        self.assertEqual(audit.scan(), audit.scan())


if __name__ == '__main__':
    unittest.main()
