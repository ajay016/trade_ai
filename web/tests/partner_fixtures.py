"""Successful preflight for unrelated offline registration tests only."""
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5


def eligible_partner_report(cls):
    original = cls.setUp

    def setUp(self):
        def eligible(broker, server, fingerprint):
            return uuid5(NAMESPACE_URL, fingerprint)
        report = patch('trading.exness_report.lookup_fingerprint', side_effect=eligible)
        report.start()
        self.addCleanup(report.stop)
        original(self)

    cls.setUp = setUp
    return cls
