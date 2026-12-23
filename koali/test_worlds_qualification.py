"""The Koali API launcher must perform a release-pin check even outside CI."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class KoaliWorldsTests(unittest.TestCase):
    def test_marker_does_not_defer_pinned_qualification(self):
        ps = (ROOT / "koali/start-api.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("& $venvPython $worldsChecker $worldsRepo --qualification", ps.splitlines())
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            checker = home / "scripts/check_worlds_dependency.py"
            checker.parent.mkdir()
            shutil.copyfile(ROOT / "scripts" / checker.name, checker)
            backend = home / "Worlds/backend"
            apps = backend / "konnaxion/worlds/apps.py"
            apps.parent.mkdir(parents=True)
            apps.write_text("# fixture", encoding="utf-8")
            (backend / "pyproject.toml").write_text(
                "[project]\nname='konnaxion-worlds'\nversion='1.0'\n", encoding="utf-8"
            )
            fingerprint, _ = runpy.run_path(str(checker))["tree_digest"](backend)
            lock = {"version": "1.0", "distribution": "konnaxion-worlds", "tree_sha256": fingerprint}
            (home / "WORLD_ENGINE.lock.json").write_text(json.dumps(lock), encoding="utf-8")
            marker = home / "backend/.venv/worlds-development.flag"
            marker.parent.mkdir(parents=True)
            marker.touch()
            env = {k: v for k, v in os.environ.items() if k not in {"CI", "GITHUB_ACTIONS"}}

            def check(*args):
                return subprocess.run(
                    [sys.executable, "-B", str(checker), str(backend.parent), *args],
                    env=env, cwd=home, capture_output=True, text=True, timeout=10,
                )

            clean = check("--qualification")
            self.assertEqual(clean.returncode, 0, clean.stderr)
            self.assertIn("PASS", clean.stdout)
            apps.write_text("# different version of the fixture", encoding="utf-8")
            self.assertIn("DEVELOPMENT", check().stdout)
            changed = check("--qualification")
            self.assertEqual(changed.returncode, 1)
            self.assertIn("tree digest", changed.stderr)
