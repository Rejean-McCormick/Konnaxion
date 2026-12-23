"""Exercise the local startup profile guard without Django or a database."""
from pathlib import Path
import os
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent
GUARD = ROOT / "check-launch-profile.py"


class LaunchProfileTests(unittest.TestCase):
    def run_guard(self, profile, settings="config.settings.local"):
        env = {k: v for k, v in os.environ.items() if k.upper() in {"PATH", "WINDIR", "SYSTEMROOT"}}
        env["DJANGO_SETTINGS_MODULE"] = settings
        env["DATABASE_URL"] = "synthetic-value-must-not-be-logged"
        if profile is not None:
            env["KOALI_KX_TEST_PROFILE"] = profile
        result = subprocess.run([sys.executable, "-I", "-B", str(GUARD)], env=env,
                                capture_output=True, text=True, timeout=10)
        self.assertNotIn(env["DATABASE_URL"], result.stdout + result.stderr)
        return result.returncode

    def test_ambiguous_values_fail_before_falling_back_to_normal(self):
        for value in ["true", "oui", "01", " 1", "false", "2"]:
            with self.subTest(value=value):
                self.assertEqual(self.run_guard(value), 1)

    def test_known_profiles_and_production_context(self):
        for profile in [None, "", "0", "1"]:
            self.assertEqual(self.run_guard(profile), 0)
        for profile in [None, "0"]:
            self.assertEqual(self.run_guard(profile, "config.settings.production"), 1)
        # The isolated branch must still verify the effective test endpoints separately.
        self.assertEqual(self.run_guard("1", "config.settings.production"), 0)

    def test_api_checks_profile_and_never_prepares(self):
        script = (ROOT / "start-api.ps1").read_text(encoding="utf-8-sig")
        guard = script.index("check-launch-profile.py")
        local = script.index("$env:DJANGO_SETTINGS_MODULE = 'config.settings.local'")
        isolated = script.index("Set-KoaliKonnaxionTestEnvironment")
        self.assertTrue(guard < local < isolated)
        for keyword in ("manage.py migrate", "--promote", "--prepare", "worlds_apply_universe"):
            self.assertNotIn(keyword, script)
        self.assertIn("if ($LASTEXITCODE -ne 0)", script[guard:local])
