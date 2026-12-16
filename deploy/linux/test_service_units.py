import configparser
import unittest
from pathlib import Path


UNITS = Path(__file__).resolve().parent
SERVICES = {
    **{"tradehum_celery_" + role: "celery_" + role for role in ("beat", "finance", "reporting", "communications", "capacity")},
    "tradehum_web": "web",
    "tradehum_billing": "billing",
    "tradehum_worker_gateway": "gateway",
    "tradehum_signal_interpreter": "interpreter",
    "tradehum_signal_collector": "collector",
}


class NativeServiceTests(unittest.TestCase):
    def test_installed_unit_names(self):
        self.assertEqual({unit.stem for unit in UNITS.glob("*.service")}, set(SERVICES))

    def test_service_configuration(self):
        for name, role in SERVICES.items():
            with self.subTest(service=name):
                unit = configparser.ConfigParser(interpolation=None)
                unit.read(UNITS / f"{name}.service", encoding="utf-8")
                service = unit["Service"]
                prefix = "-" if role == "collector" else ""
                self.assertEqual(service["EnvironmentFile"], f"{prefix}/etc/tradehum/{'web' if role.startswith('celery_') else role}.env")
                self.assertEqual(service["ExecStart"].split(), [
                    "/opt/tradehum/.venv/bin/python", "/opt/tradehum/deploy/central.py", role,
                ] + (["--prepared-publisher"] if role == "collector" else []))
                if role == "collector":
                    self.assertEqual(service["BindReadOnlyPaths"], "-/etc/tradehum/collector-hosts:/etc/hosts")
                self.assertEqual(service["User"], "tradehum")
                self.assertEqual(service["Group"], "tradehum")
                self.assertEqual(service["ProtectSystem"], "strict")
                if role == "web" or role.startswith("celery_"):
                    self.assertIn("/opt/tradehum/data", service["ReadWritePaths"].split())
                    self.assertEqual(service["UMask"], "0077")
                self.assertTrue(service.getboolean("ProtectHome"))
                self.assertTrue(service.getboolean("NoNewPrivileges"))
                legacy = f"tradehum@{role}.service"
                if role.startswith("celery_"):
                    self.assertIn("rabbitmq-server.service", unit["Unit"]["After"].split())
                else:
                    self.assertIn(legacy, unit["Unit"]["Conflicts"].split())
                    self.assertIn(legacy, unit["Unit"]["After"].split())
                self.assertEqual(unit["Install"]["WantedBy"], "multi-user.target")
