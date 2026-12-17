import sys
import time
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, close_old_connections
from django.utils import timezone


class Command(BaseCommand):
    help = "Interpret eligible unfamiliar instructions independently of account workers."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--check-api", action="store_true", help="Send one synthetic message without accessing channel receipts.")

    def handle(self, *args, **options):
        sys.path.insert(0, str(settings.BASE_DIR.parent / "src"))
        if options["check_api"]:
            from operations.fallback_api import FallbackFailure, propose
            from trading_app.p2.signals.fallback import agreed_intent
            sample = "Square those longs here"
            start = time.monotonic()
            try:
                result = propose(sample, None, settings.SIGNAL_FALLBACK_API_KEY,
                                 settings.SIGNAL_FALLBACK_MODEL, 9)
            except FallbackFailure as exc:
                raise CommandError(f"{exc} after {time.monotonic() - start:.3f}s") from None
            if not agreed_intent(sample, result):
                raise CommandError("Synthetic proposal did not pass worker validation.")
            return f"Synthetic proposal passed worker validation in {time.monotonic() - start:.3f}s."
        if settings.SIGNAL_FALLBACK_MODE == "off":
            return "Signal fallback is off."
        if settings.SIGNAL_FALLBACK_MODE not in {"observe", "execute", "demo"}:
            raise CommandError("WEB_SIGNAL_FALLBACK_MODE must be off, observe or execute.")
        # Only this interpreter imports the local grammar in the product Python environment.
        started = timezone.now()
        from operations.fallback_api import proposal_session
        with proposal_session() as request:
            return self.run_interpreter(started, request, options["once"])

    def run_interpreter(self, started, request, once):
        from operations.fallback_service import process_once
        while True:
            try:
                close_old_connections()
                state = process_once(started, request=request)
            except OperationalError:
                state = "database_unavailable"
            if once:
                return state
            if state == "database_unavailable":
                self.stderr.write("Signal fallback database unavailable.")
                time.sleep(5)
            elif state in {"idle", "busy"}:
                time.sleep(0.5)
