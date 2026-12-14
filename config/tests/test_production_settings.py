import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings


class HomeProductionSettingsTests(SimpleTestCase):
    def run_settings_probe(self, **environment):
        with TemporaryDirectory() as temporary_directory:
            probe_environment = os.environ.copy()
            probe_environment.pop("TIME_ZONE", None)
            probe_environment.update(
                {
                    "DJANGO_SETTINGS_MODULE": "config.settings.production",
                    "DJANGO_SECRET_KEY": "home-test-secret-" + "x" * 64,
                    "ALLOWED_HOSTS": "localhost,127.0.0.1",
                    # Keep probes independent of the developer's active .env.
                    "SIGNUP_ENABLED": "False",
                    "SQLITE_DATABASE_PATH": os.path.join(
                        temporary_directory, "production.sqlite3"
                    ),
                    **environment,
                }
            )
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import json; import django; django.setup(); "
                        "from django.conf import settings; from django.db import connection; "
                        "connection.ensure_connection(); connection.close(); "
                        "print(json.dumps({"
                        "'engine': settings.DATABASES['default']['ENGINE'], "
                        "'redirect': settings.SECURE_SSL_REDIRECT, "
                        "'csrf_secure': settings.CSRF_COOKIE_SECURE, "
                        "'session_secure': settings.SESSION_COOKIE_SECURE, "
                        "'signup': settings.SIGNUP_ENABLED, "
                        "'time_zone': settings.TIME_ZONE}))"
                    ),
                ],
                cwd=settings.BASE_DIR,
                env=probe_environment,
                capture_output=True,
                check=True,
                text=True,
            )
        return json.loads(result.stdout)

    def test_home_uses_sqlite_plain_local_http_and_closed_signup(self):
        configuration = self.run_settings_probe(HOME_HTTPS="False")

        self.assertEqual(configuration["engine"], "django.db.backends.sqlite3")
        self.assertFalse(configuration["redirect"])
        self.assertFalse(configuration["csrf_secure"])
        self.assertFalse(configuration["session_secure"])
        self.assertFalse(configuration["signup"])
        self.assertEqual(configuration["time_zone"], "Europe/Istanbul")

    def test_home_can_deliberately_enable_signup(self):
        configuration = self.run_settings_probe(SIGNUP_ENABLED="True")

        self.assertTrue(configuration["signup"])

    def test_home_enables_transport_security_as_one_switch(self):
        configuration = self.run_settings_probe(HOME_HTTPS="True")

        self.assertTrue(configuration["redirect"])
        self.assertTrue(configuration["csrf_secure"])
        self.assertTrue(configuration["session_secure"])

    def test_time_zone_can_be_configured_via_environment(self):
        configuration = self.run_settings_probe(TIME_ZONE="UTC")

        self.assertEqual(configuration["time_zone"], "UTC")

    def test_blank_time_zone_falls_back_to_default(self):
        configuration = self.run_settings_probe(TIME_ZONE="   ")

        self.assertEqual(configuration["time_zone"], "Europe/Istanbul")

    def test_production_collectstatic_succeeds_with_compressed_manifest_storage(self):
        with TemporaryDirectory() as static_root:
            with override_settings(
                STATIC_ROOT=static_root,
                STORAGES={
                    **settings.STORAGES,
                    "staticfiles": {
                        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
                    },
                },
            ):
                call_command("collectstatic", interactive=False, verbosity=0)

            manifest_path = os.path.join(static_root, "staticfiles.json")
            self.assertTrue(os.path.exists(manifest_path))
            with open(manifest_path, encoding="utf-8") as manifest_file:
                manifest = json.load(manifest_file)
            self.assertIn("js/vendor/htmx.min.js", manifest["paths"])
            self.assertIn("js/vendor/lucide.min.js", manifest["paths"])
