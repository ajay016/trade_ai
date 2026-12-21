"""A single, portable Exness demo profile owned exclusively by P3."""

import json
import re
import shutil
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

from trading_app.p2.demo.product_source import ProductMT5Source
from trading_app.p2.storage.journal import atomic_json, utcnow
from web.operations.provisioning_files import launch_digest, verify_launch_file

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / ".secrets" / "p3"
ENV = HOME / ".env"
EXE = HOME / "terminal" / "terminal64.exe"
TEMPLATES = ROOT / "data/product_platform/terminal_provisioning/templates"


class Blocked(Exception):
    """Only fixed, non-secret explanations can be shown in the UI."""


def require(condition, reason):
    if not condition:
        raise Blocked(reason)


def local(path):
    # A junction, symlink or hard link would defeat the dedicated profile.
    for part in (path, *path.parents):
        require(not part.is_symlink() and not part.is_junction(), "Redirected P3 path.")
    if path.is_file():
        require(path.stat().st_nlink == 1, "Shared P3 file.")
    return path


@dataclass(frozen=True, repr=False)
class Login:
    number: int
    server: str
    password: str = field(repr=False)


def credentials(path=ENV):
    require(local(path).is_file(), "Create .secrets/p3/.env from p3/credentials.example.")
    values = {}
    keys = {"P3_MT5_LOGIN", "P3_MT5_PASSWORD", "P3_MT5_SERVER"}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        require(sep and key in keys and key not in values, "Check the three P3 field names.")
        values[key] = value
    require(values.keys() == keys and all(v.strip() for v in values.values()),
            "Fill in all three fields in .secrets/p3/.env and save.")
    login = values["P3_MT5_LOGIN"].strip()
    server = values["P3_MT5_SERVER"].strip()
    require(re.fullmatch(r"[1-9][0-9]{0,17}", login), "Use the numeric MT5 login.")
    require(re.fullmatch(r"Exness-(?:MT5)?(?:Trial|Demo)[0-9-]*", server, re.I),
            "Use the exact Exness MT5 demo server name. Live servers are blocked.")
    return Login(int(login), server, values["P3_MT5_PASSWORD"])


def prepare():
    """Provision from the clean template store only. No account profile is ever cloned."""
    local(HOME).mkdir(parents=True, exist_ok=True)
    marker = local(HOME / "terminal.json")
    local(EXE)
    if marker.exists():
        digest = json.loads(marker.read_text())["sha256"]
        require(EXE.is_file() and launch_digest(EXE) == digest,
                "P3 terminal build changed or is missing. Review the signed build first.")
    else:
        require(not EXE.parent.exists(), "Refusing to reuse an unmarked MT5 folder.")
        files = sorted(TEMPLATES.glob("*/terminal64.exe"))
        require(files, "No local MT5 template found.")
        source = files[0]
        digest = launch_digest(source)
        verify_launch_file(source, digest)
        EXE.parent.mkdir()
        with source.open("rb") as src, EXE.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        verify_launch_file(EXE, digest)
        atomic_json(marker, {"sha256": digest})
        return
    verify_launch_file(EXE, digest)


class DemoSource(ProductMT5Source):
    """Reuse P2's quote, specification and identity checks, with a tighter binding."""

    def __init__(self, module, login, clock=utcnow):
        settings = SimpleNamespace(
            broker_name="Exness", broker_server=login.server, account_type="demo",
            canonical_symbol="XAUUSD", broker_symbol="XAUUSD", mt5_terminal_path=EXE,
            mt5_max_tick_age_seconds=2, allow_real_mt5=True,  # native MT5 library access
        )
        super().__init__(settings, module=module, clock=clock, environment="demo")
        self._account_token = login.number

    def check_identity(self):
        term = self.module.terminal_info()
        require(term and all(Path(getattr(term, key, "")) == EXE.parent
                             for key in ("path", "data_path")),
                "MT5 portable installation or data directory does not match P3.")
        return super().check_identity()

    def select_gold(self):
        self.check_identity()
        candidates = [s for s in self.module.symbols_get(group="XAUUSD*") or ()
                      if s.name in ("XAUUSD", "XAUUSDz", "XAUUSD-z")
                      and s.currency_base == "XAU" and s.currency_profit == "USD"
                      and s.trade_mode == 4 and s.trade_contract_size == 100]
        require(len(candidates) == 1, "Expected one tradable Exness Zero gold contract.")
        self.settings.broker_symbol = candidates[0].name
        return self.specification()


def show_terminal():
    """Bring only the already-running, path-verified P3 window forward."""
    import ctypes
    from ctypes import wintypes

    from web.operations.mt5_directory import attached_process

    user = ctypes.WinDLL("user32", use_last_error=True)
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    windows = []
    with attached_process(EXE) as process:
        @callback
        def find(hwnd, _):
            pid = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            name = ctypes.create_unicode_buffer(128)
            user.GetClassNameW(hwnd, name, len(name))
            if pid.value == process.pid and name.value == "MetaQuotes::MetaTrader::5.00":
                windows.append(hwnd)
            return True

        user.EnumWindows(find, 0)
        require(len(windows) == 1 and process.poll() is None, "P3 MT5 window unavailable.")
        user.ShowWindow(windows[0], 9)
        user.SetForegroundWindow(windows[0])
    return {"status": "Check Algo Trading on the dedicated P3 demo window, then use Preview BUY + SELL."}


@contextmanager
def connection(login, module, clock=utcnow, *, attach_only=False):
    source = DemoSource(module, login, clock)
    try:
        # Never search for an installed terminal or fall back to a default login.
        def attach():
            return module.initialize(str(EXE), portable=True, timeout=30000,
                                     login=login.number, server=login.server,
                                     password=login.password)

        if attach_only:
            # Do not pass credentials to the recorder's terminal or run the
            # discovery wizard. Verify both directories and the login below.
            require(module.initialize(str(EXE), portable=True, timeout=10000),
                    "Could not attach to the active P3 recorder.")
        elif not attach():
            code = module.last_error()[0]
            module.shutdown()
            if code == -6:
                raise Blocked("Sign-in failed. Check the demo server, login and password.")
            # A blank portable profile may need MT5's company directory once.
            from web.operations.mt5_directory import attached_process, discover
            with attached_process(EXE) as process:
                discover(process, EXE, login.server)
            require(attach(), "Unable to connect the dedicated P3 terminal.")
        for _ in range(25):
            if getattr(module.terminal_info(), "connected", False):
                break
            time.sleep(.2)
        source.check_identity()
        source.select_gold()
        # Login and Market Watch can be ready before the first price arrives.
        for _ in range(80):
            tick = module.symbol_info_tick(source.settings.broker_symbol)
            if tick and tick.time_msc and tick.ask and tick.bid:
                break
            time.sleep(.25)
        source.check_identity()
        yield source
    finally:
        module.shutdown()
