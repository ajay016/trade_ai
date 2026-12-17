import configparser
import re
import runpy
import unittest
from unittest.mock import patch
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
    def test_only_dedicated_gateway_uses_connection_reuse_factory(self):
        launcher = str(UNITS.parent / "central.py")
        for role, target in (("gateway", "worker_gateway.api:private_app"),
                             ("web", "config.central_asgi:application")):
            with (self.subTest(role=role), patch("sys.argv", [launcher, role]),
                  patch.dict("os.environ", WEB_LOCAL_COMPOSE="0"),
                  patch("os.chdir"), patch("os.execv") as execute):
                runpy.run_path(launcher, run_name="__main__")
                args = execute.call_args.args[1]
                self.assertIn(target, args)
                self.assertEqual("--factory" in args, role == "gateway")

    def test_installed_unit_names(self):
        self.assertEqual({unit.stem for unit in UNITS.glob("*.service")}, set(SERVICES) | {"tradehum_gateway_leases"})

    def test_lease_pool_shares_gateway_settings_and_lifecycle(self):
        unit = configparser.ConfigParser(interpolation=None)
        unit.read(UNITS / "tradehum_gateway_leases.service", encoding="utf-8")
        main = configparser.ConfigParser(interpolation=None)
        main.read(UNITS / "tradehum_worker_gateway.service", encoding="utf-8")
        self.assertEqual(unit["Unit"]["PartOf"], "tradehum_worker_gateway.service")
        self.assertEqual(unit["Install"]["WantedBy"], "tradehum_worker_gateway.service")
        for option in ("User", "Group", "EnvironmentFile", "UMask", "NoNewPrivileges",
                       "ProtectSystem", "ProtectHome", "PrivateTmp", "ReadWritePaths"):
            self.assertEqual(unit["Service"][option], main["Service"][option])
        self.assertEqual(unit["Service"]["ExecStart"].split(), [
            "/opt/tradehum/.venv/bin/python", "-m", "uvicorn", "worker_gateway.api:private_app",
            "--factory", "--host", "127.0.0.1", "--port", "8002", "--workers", "2",
            "--forwarded-allow-ips", "127.0.0.1",
        ])

    def test_only_runtime_leases_leave_the_signal_wakeup_process(self):
        routes = (UNITS / "tradehum_gateway_routes.conf").read_text(encoding="utf-8")
        self.assertIn("server 127.0.0.1:8002;", routes)
        self.assertIn("server 127.0.0.1:8001 backup;", routes)
        self.assertIn("default 127.0.0.1:8001;", routes)
        rules = re.findall(r"^\s*~(\S+) tradehum_renewals;", routes, re.M)
        self.assertEqual(len(rules), 1)
        route = re.compile(rules[0])
        base = "/v1/accounts/11223344-5566-7788-99aa-bbccddeeff00/"
        self.assertTrue(route.search(base + "runtime-lease/"))
        for path in ("message-claim/", "message-ack/", "native-grant/", "close-lease/", "runtime-lease/more/"):
            self.assertFalse(route.search(base + path))
        for path in ("/v1/hosts/abcdef/sync/", "/v1/streams/123/receipts/"):
            self.assertFalse(route.search(path))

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
