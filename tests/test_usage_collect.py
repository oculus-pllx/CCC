import importlib.machinery
import json
import os
from pathlib import Path
import tempfile
import unittest

script = Path(__file__).resolve().parents[1] / 'install/ccc-usage-collect'
collector = importlib.machinery.SourceFileLoader('usage_collect', str(script)).load_module()
NOW = 1800000000


class UsageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)

    def record(self, minutes=300, age=0, reset=100, secondary=True):
        path = self.home / '.codex/sessions/a.jsonl'
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {'limit_id': 'codex', 'plan_type': 'plus',
                'primary': {'used_percent': 11, 'window_minutes': minutes, 'resets_at': NOW+reset},
                'secondary': {'used_percent': 42, 'window_minutes': 10080, 'resets_at': NOW+reset} if secondary else None}
        with path.open('a') as f:
            print(json.dumps({'timestamp': NOW-age, 'payload': {'rate_limits': data}}), file=f)
        os.utime(path, (NOW, NOW))
        return path

    def codex(self):
        return collector.read_codex(self.home, NOW)

    def test_codex_two_windows(self):
        self.record()
        self.assertEqual([self.codex()[w]['used'] for w in ('five_hour','weekly')], [11,42])

    def test_single_weekly_window(self):
        self.record(10080, secondary=False)
        self.assertIsNone(self.codex()['five_hour'])
        self.assertEqual(self.codex()['weekly']['used'], 11)

    def test_reset_passed(self):
        self.record(reset=-1)
        self.assertIsNone(self.codex()['weekly']['used'])
        self.assertEqual(self.codex()['weekly']['note'], 'reset since last reading')

    def test_stale_flags(self):
        self.record(age=7200)
        self.assertTrue(self.codex()['five_hour']['stale'])
        self.assertFalse(self.codex()['weekly']['stale'])

    def test_corrupt_lines_skipped(self):
        with self.record().open('ab') as f:
            f.write(b'broken\n\xff')
        os.utime(f.name, (NOW, NOW))
        self.assertEqual(self.codex()['weekly']['used'], 42)

    def test_user_without_any_data(self):
        self.assertEqual(collector.build_usage([('test',self.home)], NOW)['users']['test'], {'claude':[], 'codex':None})

    def test_claude_account_rows(self):
        cache = self.home / '.cache/ccc'
        (cache/'accounts').mkdir(parents=True)
        for path, uuid in [(cache/'claude-usage.json','one'), (cache/'accounts/two.json','two')]:
            path.write_text(json.dumps({'seen_at':NOW,'account':{'uuid':uuid,'extra':'PRIVATE'},
                'seven_day':{'used':80,'resets_at':NOW+100}}))
        data = collector.build_usage([('test',self.home)], NOW)['users']['test']['claude']
        self.assertEqual({a['account']['uuid'] for a in data}, {'one','two'})
        self.assertNotIn('PRIVATE', str(data))

    def test_claude_window_age_and_reset(self):
        cache = self.home / '.cache/ccc'
        cache.mkdir(parents=True)
        data = {'seen_at': NOW, 'five_hour': {'used':18,'resets_at':NOW+1,'seen_at':NOW-7200},
                'seven_day': {'used':94,'resets_at':NOW-1}}
        (cache/'claude-usage.json').write_text(json.dumps(data))
        result = collector.read_claude(self.home,NOW)
        self.assertFalse(result['five_hour']['stale'])
        self.assertEqual(result['five_hour']['seen_at'],NOW-7200)
        self.assertTrue(result['weekly']['stale'])
        self.assertIsNone(result['weekly']['used'])

    def test_never_reads_auth_json(self):
        self.record()
        (self.home/'.codex/auth.json').write_text('PRIVATE')
        self.assertNotIn('PRIVATE', str(self.codex()))


class AlertTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.conf = self.dir/'conf'
        self.state = self.dir/'state'
        self.bearer = self.dir/'bearer'
        self.conf.write_text(f'enabled=true\nbearer_file={self.bearer}\n')
        self.bearer.touch()
        self.reading = {'used':94,'resets_at':1796893200,'stale':False}
        self.usage = {'generated_at':1796800000,'users':{'terminus':{'claude':[{'weekly':self.reading}], 'codex':None}}}
        self.sent = []

    def run_alerts(self, send=None):
        collector.run_alerts(self.usage,self.conf,self.state,send or self.sent.append)

    def test_crossing_posts_once(self):
        self.run_alerts()
        self.run_alerts()
        self.assertEqual(self.sent, ['Usage low: terminus Claude weekly 94% used, resets Thu 10 Dec 4:00 AM ET.'])

    def test_reset_posts_recovery(self):
        self.run_alerts()
        self.reading.update(used=None, resets_at=1, stale=True)
        self.run_alerts()
        self.run_alerts()
        self.assertEqual(self.sent[1:], ['Usage back: terminus Claude weekly has reset.'])

    def test_stale_never_alerts(self):
        self.reading['stale'] = True
        self.run_alerts()
        self.assertEqual(self.sent, [])

    def test_disabled_is_noop(self):
        self.bearer.unlink()
        self.run_alerts()
        self.conf.write_text('enabled=false')
        self.run_alerts()
        self.assertEqual(self.sent, [])

    def test_send_failure_keeps_state(self):
        import contextlib
        import io
        def failed(_):
            raise OSError('PRIVATE')
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.run_alerts(failed)
        self.assertNotIn('PRIVATE',errors.getvalue())
        self.run_alerts()
        self.assertEqual(len(self.sent), 1)
