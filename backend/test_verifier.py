"""Unit tests for Step 04 deterministic Python verifier and pipeline."""

import asyncio
import unittest

from models import LedgerCandidate
from pipeline import run_reality_check
from verifier import parse_iso_date, verify_and_sort_ledger, verify_quote_in_content


class VerifierTests(unittest.TestCase):
    def test_quote_matching_exact_and_normalized(self) -> None:
        page = "In a new report, “workers were 18% less productive”   in data entry."
        ok_exact, kind_exact = verify_quote_in_content("workers were 18% less productive", page)
        self.assertTrue(ok_exact)
        self.assertEqual(kind_exact, "exact")

        ok_norm, kind_norm = verify_quote_in_content(
            '"workers were 18% less productive" in data entry.', page
        )
        self.assertTrue(ok_norm)
        self.assertEqual(kind_norm, "normalized")

        ok_miss, kind_miss = verify_quote_in_content("90% of remote workers failed", page)
        self.assertFalse(ok_miss)
        self.assertEqual(kind_miss, "not_found")

    def test_parse_iso_date(self) -> None:
        self.assertEqual(parse_iso_date("2023-07-24T12:00:00Z"), "2023-07-24")
        self.assertEqual(parse_iso_date("August 14, 2023"), "2023-08-14")
        self.assertIsNone(parse_iso_date("not-a-date"))

    def test_verify_drops_bad_entries_and_sorts_chronologically(self) -> None:
        candidates = [
            LedgerCandidate(
                publisher="Later Blog",
                published_date="2024-02-19",
                url="https://example.com/later",
                exact_wording="almost every remote team is underperforming",
                fetched_content="Article text: almost every remote team is underperforming right now.",
            ),
            LedgerCandidate(
                publisher="Hallucinated Source",
                published_date="2024-05-01",
                url="https://example.com/fake",
                exact_wording="Harvard confirmed 90% failed.",
                fetched_content="Completely unrelated content here.",
            ),
            LedgerCandidate(
                publisher="Primary Paper",
                published_date="2023-07-24",
                url="https://example.com/primary",
                exact_wording="workers are 18% less productive",
                fetched_content="Abstract: workers are 18% less productive in this experiment.",
                is_primary_candidate=True,
            ),
        ]

        verified, dropped = asyncio.run(verify_and_sort_ledger(candidates, verify_http=False))
        self.assertEqual(len(verified), 2)
        self.assertEqual(len(dropped), 1)
        self.assertEqual(dropped[0].publisher, "Hallucinated Source")
        self.assertEqual(verified[0].publisher, "Primary Paper")
        self.assertEqual(verified[1].publisher, "Later Blog")

    def test_pipeline_mock_mode_end_to_end(self) -> None:
        res = asyncio.run(
            run_reality_check(
                "A Harvard study proved that 90% of remote workers are less productive and burnout doubled in 2024.",
                mock_mode=True,
            )
        )
        self.assertEqual(res.verdict, "ROUNDED")
        self.assertTrue(res.primary_source.found)
        self.assertEqual(res.timeline[0].role, "PRIMARY_SOURCE")
        self.assertEqual(res.timeline[-1].role, "USER_CLAIM")
        self.assertEqual(res.verification_summary.dropped_count, 1)


if __name__ == "__main__":
    unittest.main()
