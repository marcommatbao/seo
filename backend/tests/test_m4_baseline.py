"""Synthetic fixtures only. Runs with unittest without app/main or providers."""
import copy
import importlib.util
import json
import stat
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    'm4_baseline', Path(__file__).parents[1] / 'app/services/m4_baseline.py')
m4 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m4)


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.evidence = self.root / 'evidence'
        self.evidence.mkdir()
        self.row = dict(prompt='Synthetic public question', platform='fixture-engine',
                        model=None, is_mentioned=True, is_cited=False,
                        has_ai_overview=None)
        self.geo = {'batches': [dict(workspace_id=2, domain='matbao.net',
                    source_id='fixture', source='synthetic', scan_date='2026-01-01T12:00:00',
                    expected_platforms=['fixture-engine'], observations=[self.row]),
                    dict(workspace_id=1, domain='matbao.in', observations=[{'secret': 'excluded'}])]}
        self.put('geo.json', self.geo)
        self.put('draft.json', dict(id='synthetic-id', workspace_id=2, status='draft',
                                  content_html='Synthetic body', published_at=None))
        self.put('initial.json', [dict(article_id='synthetic-id', hash='old-hash')])
        self.put('evidence/gsc.json', dict(workspace_id=2, site='matbao.net',
                 status='failed', reason_code='budget_exceeded'))

    def put(self, name, value):
        (self.root / name).write_text(json.dumps(value))

    def build(self):
        return m4.build(self.root / 'geo.json', self.root / 'draft.json',
                        self.root / 'initial.json', self.evidence)

    def test_counts_privacy_and_unknowns(self):
        baseline = self.build()
        self.assertTrue(m4.validate(baseline))
        self.assertEqual(baseline['observation_count'], 1)
        self.assertEqual(baseline['dimensions']['has_ai_overview']['denominator'], 0)
        self.assertEqual(baseline['dimensions']['has_ai_overview']['unknown'], 1)
        self.assertEqual(baseline['dimensions']['is_cited']['known'], 1)
        self.assertEqual(baseline['dimensions']['is_cited']['positive'], 0)
        self.assertIsNone(baseline['observations'][0]['model'])
        self.assertIsNone(baseline['gsc']['actual_period'])
        encoded = json.dumps(baseline)
        self.assertNotIn('Synthetic body', encoded)
        self.assertNotIn('matbao.in', encoded)
        self.assertIn('budget_exceeded', encoded)
        self.assertEqual(baseline['batches'][0]['scan_date'], '2026-01-01T12:00:00')

    def test_duplicate_rejected(self):
        self.geo['batches'][0]['observations'].append(self.row)
        self.put('geo.json', self.geo)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.build()

    def test_scope_rejected(self):
        self.geo['batches'][0]['domain'] = 'matbao.in'
        self.put('geo.json', self.geo)
        with self.assertRaisesRegex(ValueError, 'mixed'):
            self.build()

    def test_source_change_rejected(self):
        baseline = self.build()
        self.put('initial.json', {})
        with self.assertRaisesRegex(ValueError, 'source changed'):
            m4.validate(baseline)

    def test_tampering_rejected(self):
        baseline = self.build()
        for mutate in (lambda b: b.update(observation_count=100),
                       lambda b: b['observations'][0].update(workspace_id=1),
                       lambda b: b['observations'][0].update(model='drift'),
                       lambda b: b.update(intervention_date='2026-02-01')):
            altered = copy.deepcopy(baseline)
            mutate(altered)
            with self.assertRaises(ValueError):
                m4.validate(altered)

    def test_no_intervention_comparison_rejected(self):
        baseline = self.build()
        with self.assertRaisesRegex(ValueError, 'no intervention'):
            m4.compare(baseline, baseline)

    def test_unknown_and_model_drift_cannot_be_compared(self):
        baseline = self.build()
        self.assertEqual(baseline['gsc']['coverage'], 'unknown')
        with self.assertRaises(ValueError):
            m4.compare(baseline, baseline)
        drifted = copy.deepcopy(baseline)
        drifted['observations'][0]['model'] = 'different-synthetic-model'
        with self.assertRaises(ValueError):
            m4.compare(baseline, drifted)

    def test_evidence_scope_and_published_draft_rejected(self):
        self.put('evidence/gsc.json', dict(workspace_id=1, site='matbao.in'))
        with self.assertRaisesRegex(ValueError, 'mixed evidence'):
            self.build()
        self.put('draft.json', dict(id='synthetic-id', workspace_id=2,
                 status='published', content_html='Synthetic', published_at='2026-01-02'))
        with self.assertRaisesRegex(ValueError, 'unpublished'):
            self.build()

    def test_private_exclusive_artifact(self):
        path = self.root / 'baseline.json'
        m4.write_private(path, self.build())
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        with self.assertRaises(FileExistsError):
            m4.write_private(path, self.build())


if __name__ == '__main__':
    unittest.main()
