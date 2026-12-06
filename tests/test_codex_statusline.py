import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest

FIELDS = ("model-with-reasoning project-name run-state permissions approval-mode "
          "context-remaining five-hour-limit weekly-limit fast-mode task-progress "
          "git-branch current-dir").split()
SOURCE = (Path(__file__).resolve().parents[1] / "install/ccc-provision-workstation.sh").read_text()
# Exercise the per-profile sync commands between these two existing setup steps.
SYNC = SOURCE.split("\nwrite_claude_baseline\n", 1)[1].split("write_tmux_config\n", 1)[0]


class CodexStatusLineTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.path = self.home / ".codex/config.toml"
        self.path.parent.mkdir()

    def sync(self):
        return subprocess.run(["bash", "-ec", 'run_as_user() { "$@"; }\n' + SYNC],
                              env={**os.environ, "CCC_HOME": str(self.home)},
                              capture_output=True, text=True)

    def check_config(self, initial=None):
        expected = tomllib.loads(initial or "")
        expected.setdefault("tui", {})["status_line"] = FIELDS
        if initial is not None:
            self.path.write_text(initial)
            self.path.chmod(0o640)
        result = self.sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.path.exists(), "sync should create config.toml")
        self.assertEqual(tomllib.loads(self.path.read_text()), expected)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o640 if initial is not None else 0o600)
        mtime = self.path.stat().st_mtime_ns
        self.assertEqual(self.sync().returncode, 0)
        self.assertEqual(self.path.stat().st_mtime_ns, mtime)

    def test_new_config(self):
        self.check_config()

    def test_add_table(self):
        self.check_config('model = "m"\n[projects."a.b"]\ntrust_level = "trusted"\n')

    def test_replace_multiline(self):
        self.check_config('# retained comment\n[tui]\nstatus_line = [\n "model",\n]\ntheme = "x"\n'
                          '[profiles.one.tui]\nstatus_line = ["keep"]\n')
        self.assertIn('# retained comment', self.path.read_text())

    def test_inline_table(self):
        self.check_config('tui = {theme = "x"}\n')

    def test_invalid_config_preserved(self):
        self.path.write_text('[tui\n')
        self.assertNotEqual(self.sync().returncode, 0)
        self.assertEqual(self.path.read_text(), '[tui\n')
