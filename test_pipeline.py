import csv
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import unittest

from pipeline import (
    AGGREGATE_GEO,
    CCSS_PEER_PROVINCES,
    PRIMARY_PERIODS,
    ROOT,
    build,
    build_all,
    compute_balanced_group,
    observations,
    safe_share_pct,
)
from report_builder import count_pdf_pages


def _find_rscript() -> str | None:
    found = shutil.which("Rscript")
    if found:
        return found
    for base in (Path.home() / "AppData/Local/Programs/R", Path(r"C:\Program Files\R")):
        if base.exists():
            matches = sorted(base.rglob("Rscript.exe"))
            if matches:
                return str(matches[-1])
    return None


class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.out = Path(folder.name) / "build"
        cls.reports = Path(folder.name) / "reports"
        cls.summary = build_all(cls.out, cls.reports, render_pdf=False)
        cls.db = sqlite3.connect(cls.out / "research.sqlite")
        cls.addClassCleanup(cls.db.close)

    def test_integrity(self):
        path = self.out / "corrupt.zip"
        path.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            list(observations(path))

    def test_coverage(self):
        result = self.db.execute("SELECT COUNT(*), COUNT(value) FROM facts").fetchone()
        self.assertEqual(result, (3345, 3176))
        with (self.out / "analysis.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 336)
        self.assertEqual(len({(r["period"], r["geo"]) for r in rows}), len(rows))

    def test_ontario_2023_2024_and_2019_2020_exact(self):
        row23 = self.db.execute(
            """SELECT remand, sentenced, other_custody, custody, community,
                      remand_pct, residual
               FROM analysis WHERE period='2023/2024' AND geo='Ontario'"""
        ).fetchone()
        self.assertEqual(row23[:5], (42045.0, 12571.0, 17683.0, 72299.0, 32704.0))
        self.assertAlmostEqual(row23[5], 100.0 * 42045 / 72299, places=10)
        self.assertEqual(round(row23[5], 2), 58.15)
        self.assertEqual(row23[6], 0.0)

        row19 = self.db.execute(
            """SELECT remand, sentenced, other_custody, custody, community,
                      remand_pct, residual
               FROM analysis WHERE period='2019/2020' AND geo='Ontario'"""
        ).fetchone()
        self.assertEqual(row19[:5], (42629.0, 17822.0, 19493.0, 79944.0, 29409.0))
        self.assertAlmostEqual(row19[5], 100.0 * 42629 / 79944, places=10)
        self.assertEqual(round(row19[5], 2), 53.32)
        self.assertEqual(row19[6], 0.0)

        # Verify full precision before rounding & opposite signs of count vs share
        ch = self.summary["ontario_change_2019_2023"]
        expected_diff_pp = (100.0 * 42045 / 72299) - (100.0 * 42629 / 79944)
        self.assertEqual(ch["remand_diff"], -584.0)
        self.assertEqual(ch["custody_diff"], -7645.0)
        self.assertAlmostEqual(ch["remand_share_diff_pp"], expected_diff_pp, places=12)
        self.assertEqual(round(ch["remand_share_diff_pp"], 2), 4.83)
        self.assertLess(ch["remand_diff"], 0)
        self.assertGreater(ch["remand_share_diff_pp"], 0)
        self.assertTrue(ch["opposite_direction_count_vs_share"])

    def test_unavailable_and_zero_denominator(self):
        self.assertEqual(
            self.db.execute(
                "SELECT custody, remand_pct, community FROM analysis WHERE geo='Alberta' AND period='2000/2001'"
            ).fetchone(),
            (None, None, 21588.0),
        )
        # Python helper zero and negative denominators
        self.assertIsNone(safe_share_pct(100, 0))
        self.assertIsNone(safe_share_pct(100, -5))
        self.assertIsNone(safe_share_pct(None, 100))
        self.assertIsNone(safe_share_pct(100, None))

        # SQL view zero denominator check on an isolated in-memory copy
        mem = sqlite3.connect(":memory:")
        self.addCleanup(mem.close)
        mem.execute(
            """CREATE TABLE facts (
            period TEXT, geo TEXT, dguid TEXT, measure TEXT, unit TEXT,
            value REAL, status TEXT, vector TEXT, PRIMARY KEY(period, geo, measure))"""
        )
        mem.executemany(
            "INSERT INTO facts VALUES (?,?,?,?,?,?,?,?)",
            [
                ("2023/2024", "TestArea", "T1", "Remand", "Number", 0.0, "", "v1"),
                ("2023/2024", "TestArea", "T1", "Sentenced", "Number", 0.0, "", "v2"),
                ("2023/2024", "TestArea", "T1", "Other custodial statuses", "Number", 0.0, "", "v3"),
                ("2023/2024", "TestArea", "T1", "Total custodial admissions", "Number", 0.0, "", "v4"),
            ],
        )
        mem.executescript((ROOT / "analysis.sql").read_text(encoding="utf-8"))
        row = mem.execute(
            "SELECT remand_pct, remand_pct_excl_other FROM analysis_extended WHERE geo='TestArea'"
        ).fetchone()
        self.assertEqual(row, (None, None))

    def test_baseline_sensitivity_2020_2021(self):
        sens = self.summary["ontario_sensitivity_2020_2023"]
        self.assertEqual(sens["remand_diff"], 42045.0 - 30331.0)
        self.assertEqual(sens["custody_diff"], 72299.0 - 54087.0)
        expected_pp = (100.0 * 42045 / 72299) - (100.0 * 30331 / 54087)
        self.assertAlmostEqual(sens["remand_share_diff_pp"], expected_pp, places=12)
        self.assertEqual(round(sens["remand_share_diff_pp"], 2), 2.08)
        self.assertGreater(sens["remand_diff"], 0)
        self.assertGreater(sens["remand_share_diff_pp"], 0)
        self.assertFalse(sens["opposite_direction_count_vs_share"])

    def test_alternative_denominator_diagnostic(self):
        ch19 = self.summary["ontario_change_2019_2023"]
        ch20 = self.summary["ontario_sensitivity_2020_2023"]
        exp19 = 100.0 * 42629 / (42629 + 17822)
        exp20 = 100.0 * 30331 / (30331 + 9020)
        exp23 = 100.0 * 42045 / (42045 + 12571)
        self.assertAlmostEqual(ch19["remand_share_excl_other_start_pct"], exp19, places=10)
        self.assertAlmostEqual(ch19["remand_share_excl_other_end_pct"], exp23, places=10)
        self.assertAlmostEqual(ch19["remand_share_excl_other_diff_pp"], exp23 - exp19, places=10)
        self.assertEqual(round(ch19["remand_share_excl_other_diff_pp"], 2), 6.46)
        self.assertAlmostEqual(ch20["remand_share_excl_other_diff_pp"], exp23 - exp20, places=10)
        self.assertEqual(round(ch20["remand_share_excl_other_diff_pp"], 2), -0.10)

    def test_aggregate_exclusion_and_balanced_peers(self):
        with (self.out / "analysis_extended.csv").open(encoding="utf-8", newline="") as f:
            ext_rows = list(csv.DictReader(f))
        by_gp = {}
        for r in ext_rows:
            by_gp[(r["geo"], r["period"])] = {
                k: (float(r[k]) if r[k] != "" else None)
                for k in ("remand", "sentenced", "other_custody", "custody", "community")
            }

        # Aggregate must raise ValueError if passed to balanced sum
        with self.assertRaises(ValueError):
            compute_balanced_group(by_gp, (AGGREGATE_GEO, "Ontario"), PRIMARY_PERIODS)

        # Incomplete cell (Alberta 2000/2001) must raise ValueError
        with self.assertRaises(ValueError):
            compute_balanced_group(by_gp, ("Alberta", "Ontario"), ("2000/2001",))

        # Balanced 4-province CCSS peers use ratio of summed counts
        peers = self.summary["ccss_peer_series"]
        self.assertEqual(len(peers), 5)
        self.assertEqual(peers[0]["remand"], 39630.0)
        self.assertEqual(peers[0]["custody"], 69212.0)
        self.assertEqual(peers[-1]["remand"], 36071.0)
        self.assertEqual(peers[-1]["custody"], 55998.0)
        expected_peer_diff = (100.0 * 36071 / 55998) - (100.0 * 39630 / 69212)
        self.assertAlmostEqual(
            self.summary["ccss_peer_change_2019_2023"]["remand_share_diff_pp"],
            expected_peer_diff,
            places=10,
        )
        # Confirm aggregate rows are flagged is_aggregate = 1
        agg_flags = self.db.execute(
            "SELECT DISTINCT is_aggregate FROM analysis_extended WHERE geo=?",
            (AGGREGATE_GEO,),
        ).fetchall()
        self.assertEqual(agg_flags, [(1,)])

    def test_reconciliation_exceptions_logged(self):
        with (self.out / "reconciliation_exceptions.csv").open(encoding="utf-8", newline="") as f:
            exc = list(csv.DictReader(f))
        self.assertEqual(len(exc), 52)
        statuses = {r["reconciliation_status"] for r in exc}
        self.assertEqual(statuses, {"all_custody_missing", "missing_component"})
        self.assertNotIn("nonzero_residual", statuses)
        self.assertEqual(len(self.summary["absent_core_rows"]), 15)
        self.assertEqual(len(self.summary["reported_zero_custodial"]), 24)

    def test_jamovi_spss_csv_preserves_fiscal_years_as_text(self):
        csv_path = self.reports / "ontario_custodial_admissions_jamovi_spss.csv"
        self.assertTrue(csv_path.is_file())
        with csv_path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 336)
        for r in rows:
            self.assertRegex(r["fiscal_year"], r"^\d{4}/\d{4}$")
        ab2000 = [r for r in rows if r["geo"] == "Alberta" and r["fiscal_year"] == "2000/2001"][0]
        self.assertEqual(ab2000["total_custodial_admissions"], "")
        self.assertEqual(ab2000["remand_share_pct"], "")
        self.assertEqual(ab2000["total_community_admissions"], "21588")
        ont_prim = [r for r in rows if r["in_ontario_primary_window"] == "1"]
        self.assertEqual(len(ont_prim), 5)

    def test_html_and_svg_exports_offline_and_accessible(self):
        brief = (self.reports / "ontario_custodial_admissions_brief.html").read_text(encoding="utf-8")
        appendix = (self.reports / "methods_and_national_appendix.html").read_text(encoding="utf-8")

        for doc in (brief, appendix):
            self.assertIn("Skip to main content", doc)
            self.assertIn("Statistics Canada", doc)
            self.assertIn("open-licence", doc)
            self.assertIn("35-10-0014-01", doc)
            # No external remote scripts, fonts, or stylesheets
            self.assertNotRegex(doc, r'<script[^>]+src=["\']https?://')
            self.assertNotRegex(doc, r'<link[^>]+href=["\']https?://')
            self.assertNotIn("@import", doc)

        self.assertIn("42,045", brief)
        self.assertIn("72,299", brief)
        self.assertIn("58.15%", brief)
        self.assertIn("+4.83", brief)
        self.assertIn("32,704", brief)

        for svg_name in (
            "ontario_remand_count_vs_share.svg",
            "ontario_historical_and_peer_context.svg",
            "national_remand_share_overview.svg",
        ):
            svg = (self.reports / "figures" / svg_name).read_text(encoding="utf-8")
            self.assertIn('role="img"', svg)
            self.assertIn("<title", svg)
            self.assertIn("<desc", svg)

    def test_deterministic_clean_rebuild(self):
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            b1, r1 = Path(d1) / "build", Path(d1) / "reports"
            b2, r2 = Path(d2) / "build", Path(d2) / "reports"
            build_all(b1, r1, render_pdf=False)
            build_all(b2, r2, render_pdf=False)
            for rel in (
                "analysis.csv",
                "analysis_extended.csv",
                "national_coverage.csv",
                "reconciliation_exceptions.csv",
                "ontario_summary.json",
            ):
                self.assertEqual((b1 / rel).read_bytes(), (b2 / rel).read_bytes(), f"Diff in {rel}")
            for rel in (
                "ontario_custodial_admissions_jamovi_spss.csv",
                "ontario_custodial_admissions_brief.html",
                "methods_and_national_appendix.html",
            ):
                self.assertEqual((r1 / rel).read_bytes(), (r2 / rel).read_bytes(), f"Diff in {rel}")

    def test_base_r_independent_replication(self):
        rscript = _find_rscript()
        if not rscript:
            self.skipTest("Rscript not installed in this environment")
        r_out = self.out / "r_test_check.csv"
        proc = subprocess.run(
            [
                rscript,
                str(ROOT / "scripts" / "reproduce_ontario.R"),
                str(ROOT / "data" / "35100014.zip"),
                str(self.out / "analysis.csv"),
                str(r_out),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"R script failed:\n{proc.stdout}\n{proc.stderr}")
        self.assertIn("Python comparison PASS", proc.stdout)
        self.assertTrue(r_out.is_file())

    def test_committed_pdf_has_exactly_two_pages(self):
        pdf_path = ROOT / "reports" / "ontario_custodial_admissions_brief.pdf"
        if not pdf_path.is_file():
            self.skipTest("PDF not yet rendered in reports/")
        self.assertEqual(count_pdf_pages(pdf_path), 2)


if __name__ == "__main__":
    unittest.main()
