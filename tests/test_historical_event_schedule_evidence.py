"""Tests for official historical schedule parsing, coverage, and storage."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.historical_event_schedule_evidence import (
    load_historical_event_schedule_evidence,
)
from trading_app.data_storage.historical_event_schedule_protocols import (
    write_historical_event_schedule_protocol,
)
from trading_app.data_storage.regime_adaptive_datasets import (
    write_regime_adaptive_dataset,
)
from trading_app.event_data.historical_schedules import (
    BlsHistoricalMonthlyAdapter,
    FomcHistoricalAnnouncementAdapter,
    HistoricalScheduleError,
    HistoricalSchedulePage,
)
from trading_app.research.historical_event_schedule_coverage import (
    audit_historical_schedule_coverage,
)
from trading_app.research.historical_event_schedule_protocol import (
    build_historical_event_schedule_protocol,
)
from trading_app.services.historical_event_schedule_evidence import (
    collect_historical_event_schedule_evidence,
)

FLAGS = {
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


class HistoricalEventScheduleEvidenceTests(TestCase):
    def test_bls_parser_uses_next_midnight_for_date_only_evidence(self) -> None:
        evidence = _bls_evidence(2026, 5, "May 06, 2026")
        self.assertEqual(
            evidence.evidence_effective_from.isoformat(),
            "2026-05-07T04:00:00+00:00",
        )
        self.assertEqual(
            [event.event_family for event in evidence.events],
            ["EMPLOYMENT_SITUATION", "PPI", "CPI"],
        )
        self.assertEqual(evidence.events[0].scheduled_at.hour, 12)

    def test_bls_parser_rejects_incomplete_selected_family_coverage(self) -> None:
        payload = _bls_html(2026, 4, "March 18, 2026").replace(
            "Producer Price Index", "Not a selected release"
        )
        with self.assertRaisesRegex(HistoricalScheduleError, "exactly one"):
            BlsHistoricalMonthlyAdapter().parse(
                _page("BLS_OFFICIAL", _bls_url(2026, 4), payload),
                expected_year=2026,
                expected_month=4,
            )

    def test_fomc_parser_requires_the_dated_contract_and_eight_meetings(self) -> None:
        evidence = _fomc_evidence()
        self.assertEqual(len(evidence.meetings), 8)
        self.assertEqual(
            evidence.meetings[0].scheduled_at.isoformat(),
            "2026-01-28T19:00:00+00:00",
        )
        bad = _fomc_html().replace("policy statement at 2 p.m. Eastern Time", "")
        with self.assertRaisesRegex(HistoricalScheduleError, "contract text"):
            FomcHistoricalAnnouncementAdapter().parse(
                _page("FEDERAL_RESERVE_OFFICIAL", _fomc_url(), bad),
                expected_published_at=datetime(2024, 8, 9, 17, 30, tzinfo=UTC),
            )

    def test_coverage_is_unknown_before_month_evidence_and_locks_events(self) -> None:
        bls = [_bls_evidence(2026, 5, "May 06, 2026")]
        annotations = [
            _annotation("2026-05-01T12:00:00+00:00"),
            _annotation("2026-05-08T12:20:00+00:00"),
            _annotation("2026-05-11T12:00:00+00:00"),
        ]
        rows, report = audit_historical_schedule_coverage(
            annotation_rows=annotations,
            bls_months=bls,
            fomc=_fomc_evidence(),
        )
        self.assertEqual(rows[0]["eligibility_reason"], "NO_TRADE_EVENT_CONTEXT_UNKNOWN")
        self.assertEqual(rows[1]["eligibility_reason"], "NO_TRADE_EVENT_LOCKOUT")
        self.assertEqual(rows[2]["eligibility_reason"], "STRICT_ASOF_NORMAL")
        self.assertEqual(report["strict_known_in_fold_annotations"], 2)
        self.assertEqual(
            report["interpretation"]["status"],
            "PARTIAL_STRICT_ASOF_EVENT_COVERAGE_AVAILABLE",
        )

    def test_service_collects_frozen_pages_without_prices_or_training(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            adapter = _write_adapter(root)
            protocol = _write_protocol(root, adapter)
            payloads = {_fomc_url(): _fomc_html().encode("utf-8")}
            for month, modified in {
                4: "March 18, 2026",
                5: "May 06, 2026",
                6: "June 10, 2026",
                7: "February 18, 2026",
            }.items():
                payloads[_bls_url(2026, month)] = _bls_html(
                    2026, month, modified
                ).encode("utf-8")

            manifest_path = collect_historical_event_schedule_evidence(
                protocol_path=protocol,
                audit_id="evidence-01",
                output_root=root / "evidence",
                transport=lambda url, _timeout: payloads[url],
                clock=lambda: datetime(2026, 8, 2, tzinfo=UTC),
            )
            manifest = load_historical_event_schedule_evidence(manifest_path)
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["files"]["raw_pages"]["bls_2026_04.html"]["source_id"], "BLS_OFFICIAL")
            self.assertEqual(report["official_page_count"], 5)
            self.assertEqual(report["normalized_event_count"], 20)
            self.assertEqual(report["strict_known_in_fold_annotations"], 3)
            self.assertEqual(report["strict_unknown_in_fold_annotations"], 1)
            self.assertFalse(report["price_values_used"])
            self.assertFalse(report["ml_training_performed"])
            self.assertFalse(report["orders_enabled"])
            with self.assertRaises(FileExistsError):
                collect_historical_event_schedule_evidence(
                    protocol_path=protocol,
                    audit_id="evidence-01",
                    output_root=root / "evidence",
                    transport=lambda url, _timeout: payloads[url],
                    clock=lambda: datetime(2026, 8, 2, tzinfo=UTC),
                )

            raw = manifest_path.parent / "raw_pages" / "bls_2026_04.html"
            raw.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "raw_pages hash mismatch"):
                load_historical_event_schedule_evidence(manifest_path)


def _write_adapter(root: Path) -> Path:
    rows = [
        _annotation("2026-04-10T12:00:00+00:00"),
        _annotation("2026-05-01T12:00:00+00:00"),
        _annotation("2026-06-15T12:00:00+00:00"),
        _annotation("2026-07-02T12:00:00+00:00"),
    ]
    manifest = write_regime_adaptive_dataset(
        output_root=root / "adapter",
        dataset_id="adapter-01",
        request={**FLAGS},
        annotations=rows,
        support_reference={"fit_only": True},
        quality_report={
            "usable_chronology_annotations": 4,
            "event_context_unknown_annotations": 4,
            "interpretation": {
                "status": "BLOCKED_EVENT_CONTEXT_UNKNOWN_FOR_ALL_DEVELOPMENT_ROWS"
            },
            **FLAGS,
        },
    )
    return manifest.parent


def _write_protocol(root: Path, adapter: Path) -> Path:
    protocol = build_historical_event_schedule_protocol(
        protocol_id="protocol-01",
        reviewed_on="2026-08-01T00:00:00+00:00",
        regime_protocol="unused-in-this-gate",
        regime_protocol_manifest_sha256="a" * 64,
        regime_protocol_sha256="b" * 64,
        blocked_adapter=str(adapter),
        blocked_adapter_manifest_sha256=_sha256(adapter / "manifest.json"),
        blocked_adapter_quality_sha256=_sha256(adapter / "quality_report.json"),
        source_first_time="2026-04-10T12:00:00+00:00",
        source_last_time="2026-07-02T12:00:00+00:00",
        usable_chronology_annotations=4,
        event_context_unknown_annotations=4,
    )
    return write_historical_event_schedule_protocol(
        output_root=root / "protocol",
        protocol=protocol,
    ).parent


def _annotation(timestamp: str) -> dict[str, object]:
    return {
        "record_type": "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION",
        "feature_checkpoint_time": timestamp,
        "fold": "fold_1",
        "horizon_minutes": 60,
        "role": "FIT",
    }


def _bls_evidence(year: int, month: int, modified: str):
    return BlsHistoricalMonthlyAdapter().parse(
        _page("BLS_OFFICIAL", _bls_url(year, month), _bls_html(year, month, modified)),
        expected_year=year,
        expected_month=month,
    )


def _fomc_evidence():
    return FomcHistoricalAnnouncementAdapter().parse(
        _page("FEDERAL_RESERVE_OFFICIAL", _fomc_url(), _fomc_html()),
        expected_published_at=datetime(2024, 8, 9, 17, 30, tzinfo=UTC),
    )


def _page(source: str, url: str, html: str) -> HistoricalSchedulePage:
    return HistoricalSchedulePage(
        source_id=source,
        source_url=url,
        payload=html.encode("utf-8"),
        retrieved_at=datetime(2026, 8, 2, tzinfo=UTC),
    )


def _bls_url(year: int, month: int) -> str:
    return f"https://www.bls.gov/schedule/{year}/{month:02d}_sched.htm"


def _fomc_url() -> str:
    return "https://www.federalreserve.gov/newsevents/pressreleases/monetary20240809a.htm"


def _bls_html(year: int, month: int, modified: str) -> str:
    month_name = datetime(year, month, 1).strftime("%B")
    # The dates are deliberately synthetic; parser correctness and as-of rules
    # are tested without depending on the live provider.
    return f"""
    <html><body><h1>{month_name} {year}</h1><table><tr>
      <td id="d{month:02d}08"><p class="day">8</p><p><strong>Employment Situation<br></strong>Prior month<br>08:30 AM</p></td>
      <td id="d{month:02d}14"><p class="day">14</p><p><strong>Producer Price Index<br></strong>Prior month<br>08:30 AM</p></td>
      <td id="d{month:02d}15"><p class="day">15</p><p><strong>Consumer Price Index<br></strong>Prior month<br>08:30 AM</p></td>
    </tr></table>
    <p class="update"><strong>Last Modified Date: </strong>{modified}</p>
    </body></html>
    """


def _fomc_html() -> str:
    meetings = (
        "Tuesday, January 27, and Wednesday, January 28; "
        "Tuesday, March 17, and Wednesday, March 18; "
        "Tuesday, April 28, and Wednesday, April 29; "
        "Tuesday, June 16, and Wednesday, June 17; "
        "Tuesday, July 28, and Wednesday, July 29; "
        "Tuesday, September 15, and Wednesday, September 16; "
        "Tuesday, October 27, and Wednesday, October 28; "
        "Tuesday, December 8, and Wednesday, December 9; "
        "Tuesday, January 26, and Wednesday, January 27, 2027."
    )
    return f"""
    <html><body>August 09, 2024 For release at 1:30 p.m. EDT
    tentative meeting schedule for 2025 and 2026. For 2026: {meetings}
    The Committee releases a policy statement at 2 p.m. Eastern Time.
    </body></html>
    """


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()
