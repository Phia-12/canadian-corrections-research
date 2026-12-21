"""Offline reproducible pipeline for Canadian adult correctional admissions research.

Run with Python 3.11+ from any working directory:
    python pipeline.py

Rebuilds intermediate SQLite/CSV/JSON products in build/ and reviewable final
outputs (SVG figures, accessible HTML briefing, HTML methods & national context
appendix, jamovi/SPSS CSV, and two-page PDF briefing when a local headless
Chromium/Edge renderer is available) in reports/.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import zipfile

ROOT = Path(__file__).resolve().parent
TABLE = "35100014"
DIGEST = "bd030c020afd0ff0a2e33ccfd63385be5f128c0a0265a1fae8e73eab9de53c7c"
DIMENSION = "Custodial and community admissions"
AGGREGATE_GEO = "Provinces and territories"
PRIMARY_PERIODS = ("2019/2020", "2020/2021", "2021/2022", "2022/2023", "2023/2024")
CCSS_PEER_PROVINCES = ("Alberta", "British Columbia", "Nova Scotia", "Saskatchewan")

# Documented jurisdictional survey regimes and break metadata (Statistics Canada Table 35-10-0014-01)
JURISDICTION_METADATA = {
    "Newfoundland and Labrador": {
        "notes": "5, 2",
        "regime_2019_2024": "ICSS (adult)",
        "break_in_2019_2024": False,
        "peer_status": "Excluded",
        "peer_reason": "Reports adult data via ICSS rather than CCSS; Note 5 excludes short RCMP-managed remands.",
    },
    "Prince Edward Island": {
        "notes": "6, 2, 28",
        "regime_2019_2024": "ICSS -> CCSS (2022/2023)",
        "break_in_2019_2024": True,
        "peer_status": "Excluded",
        "peer_reason": "Documented mid-period survey transition to CCSS in 2022/2023 (Note 6); 2022/2023 added in 2023/2024 (Note 28).",
    },
    "Nova Scotia": {
        "notes": "7, 2",
        "regime_2019_2024": "CCSS (since 2018/2019)",
        "break_in_2019_2024": False,
        "peer_status": "Included (CCSS peer)",
        "peer_reason": "Continuous CCSS reporting with complete non-zero components across 2019/2020-2023/2024 (Note 7: remand includes federal court holds).",
    },
    "New Brunswick": {
        "notes": "8, 2",
        "regime_2019_2024": "ICSS",
        "break_in_2019_2024": False,
        "peer_status": "Excluded",
        "peer_reason": "Reports via ICSS rather than CCSS throughout 2019/2020-2023/2024 (Notes 2, 8).",
    },
    "Quebec": {
        "notes": "27, 2",
        "regime_2019_2024": "ACS (aggregate)",
        "break_in_2019_2024": False,
        "peer_status": "Excluded",
        "peer_reason": "Aggregate ACS survey (Note 2); abrupt drop in Other custodial statuses from 2,444 (2019/2020) to 1-7 (2020/2021-2023/2024); health emergency note (Note 27).",
    },
    "Ontario": {
        "notes": "9, 2",
        "regime_2019_2024": "CCSS (since 2019/2020)",
        "break_in_2019_2024": False,
        "peer_status": "Primary case",
        "peer_reason": "Focal jurisdiction; CCSS with expanded legal holds from 2019/2020 onward (Note 9).",
    },
    "Manitoba": {
        "notes": "25, 2",
        "regime_2019_2024": "ACS (aggregate)",
        "break_in_2019_2024": False,
        "peer_status": "Excluded",
        "peer_reason": "Aggregate ACS survey (Note 2); abrupt drop in Other custodial statuses from 7,849 (2019/2020) to 280-439 (2020/2021-2023/2024).",
    },
    "Saskatchewan": {
        "notes": "10, 2",
        "regime_2019_2024": "CCSS (since 2016/2017)",
        "break_in_2019_2024": False,
        "peer_status": "Included (CCSS peer)",
        "peer_reason": "Continuous CCSS reporting with complete non-zero components across 2019/2020-2023/2024 (Note 10).",
    },
    "Alberta": {
        "notes": "11, 2, 28",
        "regime_2019_2024": "CCSS (since 2015/2016)",
        "break_in_2019_2024": False,
        "peer_status": "Included (CCSS peer)",
        "peer_reason": "Continuous CCSS reporting with complete non-zero components across 2019/2020-2023/2024 (Notes 11, 28; historical revisions through 2020/2021 incorporated).",
    },
    "British Columbia": {
        "notes": "12, 2",
        "regime_2019_2024": "CCSS (since 2016/2017)",
        "break_in_2019_2024": False,
        "peer_status": "Included (CCSS peer)",
        "peer_reason": "Continuous CCSS reporting with complete non-zero components across 2019/2020-2023/2024 (Note 12).",
    },
    "Yukon": {
        "notes": "29, 2",
        "regime_2019_2024": "ACS (aggregate)",
        "break_in_2019_2024": False,
        "peer_status": "Excluded",
        "peer_reason": "Aggregate ACS survey (Note 2); small annual counts (267-439 total custody).",
    },
    "Northwest Territories": {
        "notes": "14, 2",
        "regime_2019_2024": "ACS (aggregate)",
        "break_in_2019_2024": False,
        "peer_status": "Excluded",
        "peer_reason": "Aggregate ACS survey (Note 2); CSV publishes 0 for Other custodial statuses while Note 14 states unavailable since 2007/2008.",
    },
    "Nunavut": {
        "notes": "15, 2",
        "regime_2019_2024": "ACS (aggregate)",
        "break_in_2019_2024": False,
        "peer_status": "Excluded",
        "peer_reason": "Aggregate ACS survey (Note 2); CSV publishes 0 for Other custodial statuses while Note 15 states unavailable for all years.",
    },
    AGGREGATE_GEO: {
        "notes": "3, 4, 26, 28",
        "regime_2019_2024": "Published aggregate",
        "break_in_2019_2024": True,
        "peer_status": "Published aggregate (kept separate)",
        "peer_reason": "Never included in any sum of provinces (Note 4); reflects underlying jurisdictional breaks including PEI 2022/2023.",
    },
}


def safe_share_pct(numerator: float | None, denominator: float | None) -> float | None:
    """Compute 100 * numerator / denominator, returning None for missing or non-positive denominator."""
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return 100.0 * numerator / denominator


def observations(path: Path):
    """Validate snapshot digest and yield normalised observation tuples from the pinned ZIP."""
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected snapshot. Review source revisions before changing the pin.")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        archive.getinfo(TABLE + "_MetaData.csv")
        with archive.open(TABLE + ".csv") as source:
            for r in csv.DictReader(io.TextIOWrapper(source, encoding="utf-8-sig", newline="")):
                if r["SCALAR_FACTOR"] != "units" or r["STATUS"] not in ("", ".."):
                    raise ValueError("Review units and status " + r["VECTOR"])
                value = float(r["VALUE"]) if r["VALUE"] else None
                if (value is None) != (r["STATUS"] == ".."):
                    raise ValueError("Unexpected availability " + r["VECTOR"])
                yield (
                    r["REF_DATE"],
                    r["GEO"],
                    r["DGUID"],
                    r[DIMENSION],
                    r["UOM"],
                    value,
                    r["STATUS"],
                    r["VECTOR"],
                )


def read_metadata_notes(path: Path) -> dict[int, str]:
    """Read numbered metadata notes directly from 35100014_MetaData.csv inside the pinned ZIP."""
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected snapshot. Review source revisions before changing the pin.")
    notes: dict[int, str] = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        with archive.open(TABLE + "_MetaData.csv") as source:
            in_notes = False
            for row in csv.reader(io.TextIOWrapper(source, encoding="utf-8-sig", newline="")):
                if not row:
                    if in_notes:
                        break
                    continue
                if row[0] == "Note ID":
                    in_notes = True
                    continue
                if in_notes and len(row) >= 2 and row[0].isdigit():
                    notes[int(row[0])] = row[1]
    return notes


def ontario_survey_regime(period: str) -> str:
    """Return Ontario's documented survey regime for a given fiscal year (Note 9)."""
    start_year = int(period.split("/")[0])
    if start_year < 2003:
        return "ACS"
    if start_year < 2019:
        return "ICSS"
    return "CCSS"


def compute_balanced_group(
    rows_by_geo_period: dict[tuple[str, str], dict],
    jurisdictions: tuple[str, ...],
    periods: tuple[str, ...],
) -> list[dict]:
    """Compute ratio-of-summed-counts metrics for a balanced non-aggregate jurisdiction group.

    Explicitly rejects the published aggregate and requires complete non-missing
    custodial cells for every jurisdiction and fiscal year.
    """
    if AGGREGATE_GEO in jurisdictions:
        raise ValueError("Published 'Provinces and territories' aggregate must never be included in a provincial sum.")
    if len(set(jurisdictions)) != len(jurisdictions):
        raise ValueError("Duplicate jurisdictions are not permitted in a balanced group.")

    result: list[dict] = []
    for period in periods:
        remand_sum = 0.0
        sentenced_sum = 0.0
        other_sum = 0.0
        custody_sum = 0.0
        community_sum = 0.0
        for geo in jurisdictions:
            row = rows_by_geo_period.get((geo, period))
            if row is None:
                raise ValueError(f"Missing row for {geo} in {period}.")
            for field in ("remand", "sentenced", "other_custody", "custody", "community"):
                if row[field] is None:
                    raise ValueError(f"Incomplete balanced cell: {geo} {period} missing {field}.")
            remand_sum += row["remand"]
            sentenced_sum += row["sentenced"]
            other_sum += row["other_custody"]
            custody_sum += row["custody"]
            community_sum += row["community"]
        result.append(
            {
                "period": period,
                "remand": remand_sum,
                "sentenced": sentenced_sum,
                "other_custody": other_sum,
                "custody": custody_sum,
                "community": community_sum,
                "remand_pct": safe_share_pct(remand_sum, custody_sum),
                "remand_pct_excl_other": safe_share_pct(remand_sum, remand_sum + sentenced_sum),
                "residual": custody_sum - remand_sum - sentenced_sum - other_sum,
            }
        )
    return result


def _endpoint_comparison(start_row: dict, end_row: dict) -> dict:
    """Compute exact full-precision endpoint count, percent, and percentage-point differences."""
    remand_diff = end_row["remand"] - start_row["remand"]
    sentenced_diff = end_row["sentenced"] - start_row["sentenced"]
    other_diff = end_row["other_custody"] - start_row["other_custody"]
    custody_diff = end_row["custody"] - start_row["custody"]
    community_diff = end_row["community"] - start_row["community"]
    share_diff_pp = end_row["remand_pct"] - start_row["remand_pct"]
    alt_share_diff_pp = end_row["remand_pct_excl_other"] - start_row["remand_pct_excl_other"]

    return {
        "start_period": start_row["period"],
        "end_period": end_row["period"],
        "remand_diff": remand_diff,
        "remand_pct_change": 100.0 * remand_diff / start_row["remand"],
        "sentenced_diff": sentenced_diff,
        "sentenced_pct_change": 100.0 * sentenced_diff / start_row["sentenced"],
        "other_custody_diff": other_diff,
        "other_custody_pct_change": 100.0 * other_diff / start_row["other_custody"],
        "custody_diff": custody_diff,
        "custody_pct_change": 100.0 * custody_diff / start_row["custody"],
        "community_diff": community_diff,
        "community_pct_change": 100.0 * community_diff / start_row["community"],
        "remand_share_start_pct": start_row["remand_pct"],
        "remand_share_end_pct": end_row["remand_pct"],
        "remand_share_diff_pp": share_diff_pp,
        "remand_share_excl_other_start_pct": start_row["remand_pct_excl_other"],
        "remand_share_excl_other_end_pct": end_row["remand_pct_excl_other"],
        "remand_share_excl_other_diff_pp": alt_share_diff_pp,
        "opposite_direction_count_vs_share": (remand_diff < 0 < share_diff_pp) or (remand_diff > 0 > share_diff_pp),
    }


def _export_query_csv(db: sqlite3.Connection, sql: str, target_path: Path) -> list[dict]:
    query = db.execute(sql)
    headers = [col[0] for col in query.description]
    rows = query.fetchall()
    with target_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)
    return [dict(zip(headers, row)) for row in rows]


def _audit_absent_core_rows(db: sqlite3.Connection) -> list[dict]:
    """Identify core measure cells absent from the source CSV (distinct from STATUS='..')."""
    core_measures = (
        "Total custodial admissions",
        "Remand",
        "Sentenced",
        "Other custodial statuses",
        "Total community admissions",
    )
    existing = set(
        db.execute(
            "SELECT period, geo, measure FROM facts WHERE measure IN (?,?,?,?,?)",
            core_measures,
        ).fetchall()
    )
    geos = [r[0] for r in db.execute("SELECT DISTINCT geo FROM facts ORDER BY geo").fetchall()]
    periods = [r[0] for r in db.execute("SELECT DISTINCT period FROM facts ORDER BY period").fetchall()]
    absent = []
    for geo in geos:
        for period in periods:
            for measure in core_measures:
                if (period, geo, measure) not in existing:
                    absent.append({"period": period, "geo": geo, "measure": measure})
    return absent


def build(out: Path) -> dict:
    """Build SQLite database, core CSV exports, reconciliation logs, and analytical summary JSON."""
    out.mkdir(exist_ok=True, parents=True)
    zip_path = ROOT / "data" / (TABLE + ".zip")
    db = sqlite3.connect(":memory:")
    try:
        db.execute(
            """CREATE TABLE facts (
            period TEXT, geo TEXT, dguid TEXT, measure TEXT, unit TEXT,
            value REAL, status TEXT, vector TEXT, PRIMARY KEY(period, geo, measure))"""
        )
        db.executemany(
            "INSERT INTO facts VALUES (?,?,?,?,?,?,?,?)",
            observations(zip_path),
        )
        db.executescript((ROOT / "analysis.sql").read_text(encoding="utf-8"))

        # Primary backward-compatible analysis.csv (336 rows)
        _export_query_csv(db, "SELECT * FROM analysis ORDER BY geo, period", out / "analysis.csv")

        # Extended analysis rows for downstream reporting
        ext_rows = _export_query_csv(
            db,
            "SELECT * FROM analysis_extended ORDER BY geo, period",
            out / "analysis_extended.csv",
        )
        exceptions = _export_query_csv(
            db,
            "SELECT * FROM reconciliation_exceptions ORDER BY geo, period",
            out / "reconciliation_exceptions.csv",
        )

        # Audit absent rows & reported-zero custodial cells
        absent_core = _audit_absent_core_rows(db)
        reported_zero_custodial = [
            {"period": r[0], "geo": r[1], "measure": r[2], "value": r[3]}
            for r in db.execute(
                """SELECT period, geo, measure, value FROM facts
                   WHERE value = 0.0
                     AND measure IN ('Total custodial admissions','Remand','Sentenced','Other custodial statuses')
                   ORDER BY geo, period, measure"""
            ).fetchall()
        ]

        rows_by_geo_period = {(r["geo"], r["period"]): r for r in ext_rows}
        periods = sorted({r["period"] for r in ext_rows})
        geos = sorted({r["geo"] for r in ext_rows})
        non_agg_geos = [g for g in geos if g != AGGREGATE_GEO]

        # Build Ontario primary series with exact YoY deltas
        ont_primary = []
        for idx, period in enumerate(PRIMARY_PERIODS):
            r = dict(rows_by_geo_period[("Ontario", period)])
            if idx == 0:
                r["remand_yoy"] = None
                r["sentenced_yoy"] = None
                r["other_custody_yoy"] = None
                r["custody_yoy"] = None
                r["community_yoy"] = None
                r["remand_pct_yoy_pp"] = None
                r["remand_pct_excl_other_yoy_pp"] = None
            else:
                prev = rows_by_geo_period[("Ontario", PRIMARY_PERIODS[idx - 1])]
                r["remand_yoy"] = r["remand"] - prev["remand"]
                r["sentenced_yoy"] = r["sentenced"] - prev["sentenced"]
                r["other_custody_yoy"] = r["other_custody"] - prev["other_custody"]
                r["custody_yoy"] = r["custody"] - prev["custody"]
                r["community_yoy"] = r["community"] - prev["community"]
                r["remand_pct_yoy_pp"] = r["remand_pct"] - prev["remand_pct"]
                r["remand_pct_excl_other_yoy_pp"] = r["remand_pct_excl_other"] - prev["remand_pct_excl_other"]
            ont_primary.append(r)

        ont_history = []
        for period in periods:
            r = dict(rows_by_geo_period[("Ontario", period)])
            r["survey_regime"] = ontario_survey_regime(period)
            ont_history.append(r)

        # Balanced 4-province CCSS peer group (never includes aggregate)
        ccss_peer_series = compute_balanced_group(rows_by_geo_period, CCSS_PEER_PROVINCES, PRIMARY_PERIODS)
        ccss_five_series = compute_balanced_group(
            rows_by_geo_period, ("Ontario",) + CCSS_PEER_PROVINCES, PRIMARY_PERIODS
        )

        # Published aggregate series (kept strictly separate)
        published_agg_primary = [dict(rows_by_geo_period[(AGGREGATE_GEO, p)]) for p in PRIMARY_PERIODS]

        # National coverage summary by jurisdiction across all 24 years and 5-year primary window
        coverage_rows = []
        for geo in non_agg_geos + [AGGREGATE_GEO]:
            meta = JURISDICTION_METADATA[geo]
            cust_24 = sum(1 for p in periods if rows_by_geo_period[(geo, p)]["custody"] is not None)
            full_comp_24 = sum(
                1
                for p in periods
                if rows_by_geo_period[(geo, p)]["reconciliation_status"] == "reconciled"
            )
            comm_24 = sum(1 for p in periods if rows_by_geo_period[(geo, p)]["community"] is not None)
            full_5 = sum(
                1
                for p in PRIMARY_PERIODS
                if rows_by_geo_period[(geo, p)]["reconciliation_status"] == "reconciled"
            )
            r19 = rows_by_geo_period[(geo, "2019/2020")]
            r23 = rows_by_geo_period[(geo, "2023/2024")]
            coverage_rows.append(
                {
                    "geo": geo,
                    "is_aggregate": 1 if geo == AGGREGATE_GEO else 0,
                    "custody_years_24": cust_24,
                    "complete_components_24": full_comp_24,
                    "community_years_24": comm_24,
                    "complete_2019_2024": full_5,
                    "regime_2019_2024": meta["regime_2019_2024"],
                    "notes": meta["notes"],
                    "peer_status": meta["peer_status"],
                    "peer_reason": meta["peer_reason"],
                    "remand_2019_2020": r19["remand"],
                    "custody_2019_2020": r19["custody"],
                    "share_2019_2020_pct": r19["remand_pct"],
                    "remand_2023_2024": r23["remand"],
                    "custody_2023_2024": r23["custody"],
                    "share_2023_2024_pct": r23["remand_pct"],
                    "remand_change_19_23": (
                        r23["remand"] - r19["remand"]
                        if r19["remand"] is not None and r23["remand"] is not None
                        else None
                    ),
                    "share_change_19_23_pp": (
                        r23["remand_pct"] - r19["remand_pct"]
                        if r19["remand_pct"] is not None and r23["remand_pct"] is not None
                        else None
                    ),
                }
            )

        with (out / "national_coverage.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(coverage_rows[0].keys()))
            writer.writeheader()
            writer.writerows(coverage_rows)

        # Aggregate-vs-provincial-sum reconciliation by year (audit of Note 4 omissions)
        aggregate_audit = []
        for period in periods:
            agg = rows_by_geo_period[(AGGREGATE_GEO, period)]
            missing_custody_geos = [
                g for g in non_agg_geos if rows_by_geo_period[(g, period)]["custody"] is None
            ]
            missing_other_geos = [
                g
                for g in non_agg_geos
                if rows_by_geo_period[(g, period)]["custody"] is not None
                and rows_by_geo_period[(g, period)]["other_custody"] is None
            ]
            sum_cust = sum(
                rows_by_geo_period[(g, period)]["custody"] or 0.0 for g in non_agg_geos
            )
            sum_rem = sum(
                rows_by_geo_period[(g, period)]["remand"] or 0.0 for g in non_agg_geos
            )
            aggregate_audit.append(
                {
                    "period": period,
                    "published_custody": agg["custody"],
                    "sum_reporting_provinces_custody": sum_cust,
                    "diff_custody": (agg["custody"] or 0.0) - sum_cust,
                    "published_remand": agg["remand"],
                    "sum_reporting_provinces_remand": sum_rem,
                    "diff_remand": (agg["remand"] or 0.0) - sum_rem,
                    "reporting_jurisdictions_count": len(non_agg_geos) - len(missing_custody_geos),
                    "missing_custody_jurisdictions": missing_custody_geos,
                    "missing_other_custody_jurisdictions": missing_other_geos,
                }
            )

        source_counts = db.execute("SELECT COUNT(*), COUNT(value) FROM facts").fetchone()
        summary = {
            "source_table": "35-10-0014-01",
            "snapshot_sha256": DIGEST,
            "source_rows": source_counts[0],
            "available_values": source_counts[1],
            "area_period_rows": len(ext_rows),
            "ontario_primary": ont_primary,
            "ontario_change_2019_2023": _endpoint_comparison(ont_primary[0], ont_primary[-1]),
            "ontario_sensitivity_2020_2023": _endpoint_comparison(ont_primary[1], ont_primary[-1]),
            "ontario_history": ont_history,
            "ccss_peer_provinces": list(CCSS_PEER_PROVINCES),
            "ccss_peer_series": ccss_peer_series,
            "ccss_peer_change_2019_2023": _endpoint_comparison(ccss_peer_series[0], ccss_peer_series[-1]),
            "ccss_five_series": ccss_five_series,
            "ccss_five_change_2019_2023": _endpoint_comparison(ccss_five_series[0], ccss_five_series[-1]),
            "published_aggregate_primary": published_agg_primary,
            "published_aggregate_change_2019_2023": _endpoint_comparison(
                published_agg_primary[0], published_agg_primary[-1]
            ),
            "national_coverage": coverage_rows,
            "aggregate_audit": aggregate_audit,
            "reconciliation_exceptions": exceptions,
            "absent_core_rows": absent_core,
            "reported_zero_custodial": reported_zero_custodial,
            "metadata_notes": read_metadata_notes(zip_path),
        }

        (out / "ontario_summary.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )

        db.commit()
        target = sqlite3.connect(out / "research.sqlite")
        try:
            db.backup(target)
        finally:
            target.close()
        print("Source rows, available values", source_counts)
        return summary
    finally:
        db.close()


def export_jamovi_spss_csv(build_dir: Path, reports_dir: Path) -> Path:
    """Create a jamovi/SPSS-ready UTF-8 CSV preserving fiscal years strictly as text."""
    reports_dir.mkdir(exist_ok=True, parents=True)
    ext_path = build_dir / "analysis_extended.csv"
    out_path = reports_dir / "ontario_custodial_admissions_jamovi_spss.csv"

    with ext_path.open("r", encoding="utf-8", newline="") as src:
        rows = list(csv.DictReader(src))

    fieldnames = [
        "geo",
        "dguid",
        "fiscal_year",
        "fiscal_year_start",
        "is_aggregate",
        "in_ontario_primary_window",
        "ontario_survey_regime",
        "remand_admissions",
        "sentenced_admissions",
        "other_custodial_admissions",
        "total_custodial_admissions",
        "total_community_admissions",
        "custody_residual",
        "remand_share_pct",
        "remand_share_excl_other_pct",
        "reconciliation_status",
    ]

    def fmt_int_or_blank(val: str) -> str:
        if val == "" or val is None:
            return ""
        f = float(val)
        return str(int(round(f))) if f.is_integer() else val

    with out_path.open("w", encoding="utf-8", newline="") as dst:
        writer = csv.DictWriter(dst, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            period = r["period"]
            geo = r["geo"]
            in_primary = 1 if (geo == "Ontario" and period in PRIMARY_PERIODS) else 0
            regime = ontario_survey_regime(period) if geo == "Ontario" else ""
            writer.writerow(
                {
                    "geo": geo,
                    "dguid": r["dguid"],
                    "fiscal_year": period,
                    "fiscal_year_start": int(period.split("/")[0]),
                    "is_aggregate": r["is_aggregate"],
                    "in_ontario_primary_window": in_primary,
                    "ontario_survey_regime": regime,
                    "remand_admissions": fmt_int_or_blank(r["remand"]),
                    "sentenced_admissions": fmt_int_or_blank(r["sentenced"]),
                    "other_custodial_admissions": fmt_int_or_blank(r["other_custody"]),
                    "total_custodial_admissions": fmt_int_or_blank(r["custody"]),
                    "total_community_admissions": fmt_int_or_blank(r["community"]),
                    "custody_residual": fmt_int_or_blank(r["residual"]),
                    "remand_share_pct": r["remand_pct"],
                    "remand_share_excl_other_pct": r["remand_pct_excl_other"],
                    "reconciliation_status": r["reconciliation_status"],
                }
            )
    return out_path


def build_all(
    build_dir: Path = ROOT / "build",
    reports_dir: Path = ROOT / "reports",
    render_pdf: bool = True,
) -> dict:
    """Single cross-platform build command for all intermediate and final deliverables."""
    summary = build(build_dir)
    export_jamovi_spss_csv(build_dir, reports_dir)

    from report_builder import generate_reports

    report_info = generate_reports(summary, reports_dir, render_pdf=render_pdf)
    summary["report_info"] = report_info
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rebuild all intermediate and report outputs from the bundled Statistics Canada archive."
    )
    parser.add_argument("--build-dir", type=Path, default=ROOT / "build")
    parser.add_argument("--reports-dir", type=Path, default=ROOT / "reports")
    parser.add_argument(
        "--no-pdf",
        action="store_true",
        help="Skip headless browser PDF and PNG rendering.",
    )
    args = parser.parse_args()
    info = build_all(args.build_dir, args.reports_dir, render_pdf=not args.no_pdf)
    report_info = info.get("report_info", {})
    print("Reports written to", args.reports_dir)
    if report_info.get("pdf_path"):
        print("PDF generated:", report_info["pdf_path"], f"(pages: {report_info.get('pdf_pages')})")
    elif not args.no_pdf:
        print("PDF renderer unavailable; print-ready HTML generated at", report_info.get("brief_html"))


if __name__ == "__main__":
    main()
