# Canadian Corrections Research: Ontario Adult Custodial Admissions (2019/2020–2023/2024)

**How did the composition of adult custodial admissions change in Ontario?**

In `2023/2024`, Ontario recorded **42,045** remand admissions out of **72,299** total custodial admissions—a remand share of **58.15%**, up **+4.83 percentage points** from **53.32%** in `2019/2020`. Yet Ontario's remand admission count **fell by 584 (−1.37%)** over the same period. Count and share moved in opposite directions because non-remand admissions fell far more sharply: sentenced admissions declined by **5,251 (−29.46%)** and other custodial statuses fell by **1,810 (−9.29%)**, shrinking total custodial admissions by **7,645 (−9.56%)**. Total community admissions (`32,704` in `2023/2024`, `+11.20%` since `2019/2020`) are tracked strictly separately.

**Start here:** Read the two-page evidence brief in [reports/ontario_custodial_admissions_brief.pdf](reports/ontario_custodial_admissions_brief.pdf) or the accessible HTML equivalent in [reports/ontario_custodial_admissions_brief.html](reports/ontario_custodial_admissions_brief.html).

![Ontario adult custodial admission counts and remand share, 2019/2020 to 2023/2024](reports/figures/ontario_remand_count_vs_share.png)

## Key deliverables

| Deliverable | Path | Description |
| --- | --- | --- |
| Two-page PDF briefing | [reports/ontario_custodial_admissions_brief.pdf](reports/ontario_custodial_admissions_brief.pdf) | Print-ready executive brief with paired count/share charts, annual breakdown table, sensitivity checks, workload implications and limitations |
| Accessible HTML briefing | [reports/ontario_custodial_admissions_brief.html](reports/ontario_custodial_admissions_brief.html) | Responsive offline HTML briefing with keyboard-accessible baseline comparison (`2019/2020` vs `2020/2021`), SVG charts and full table alternatives |
| Methods & national appendix | [reports/methods_and_national_appendix.html](reports/methods_and_national_appendix.html) | 14-geography coverage audit, balanced 4-province CCSS peer group (AB, BC, NS, SK), published aggregate audit (Note 4), reconciliation log and verbatim metadata notes |
| Canonical methods note | [METHODS.md](METHODS.md) | Research design, definitions, exact formulas, Note 9 survey break analysis, sensitivity checks and scope boundaries |
| Independent base R check | [scripts/reproduce_ontario.R](scripts/reproduce_ontario.R) | Standalone base R (`unz` + `read.csv`) replication from the raw ZIP, verified against Python within `1e-8` |
| jamovi / SPSS package | [reports/jamovi_spss_guide.md](reports/jamovi_spss_guide.md) | Import instructions, variable dictionary, missing-value rules and worked filter/computed-variable replication for [ontario_custodial_admissions_jamovi_spss.csv](reports/ontario_custodial_admissions_jamovi_spss.csv) |
| Walkthrough & verification | [LEARNING_GUIDE.md](LEARNING_GUIDE.md) / [VERIFICATION.md](VERIFICATION.md) | Step-by-step SQL/Python/R/jamovi walkthrough and recorded acceptance-test evidence |

## Scope and limitations

- **Admission events, not unique individuals:** Each entry or status transfer (e.g., remand to sentenced custody) counts as an event; one person can contribute multiple admissions in a fiscal year (Statistics Canada Note 16).
- **Provincial and territorial scope only:** Excludes federal penitentiary populations (except federal inmates temporarily held prior to transfer, Note 3).
- **Survey break in 2019/2020 (Note 9):** Ontario transitioned to the Canadian Correctional Services Survey (CCSS) and expanded legal hold types in `Other custodial statuses` in `2019/2020`. Longer history (`2000/2001–2018/2019`) is shown strictly as disconnected context.
- **Descriptive evidence only:** Five annual aggregate totals support exact compositional decomposition, not causal claims about pandemic effects, bail decisions, length of stay, recidivism or programme effectiveness.

## Reproduce all results offline

Requirements: **Python 3.11+** (standard library only; no `pip` packages, API keys, hosted databases or network connection required). Optional: **R** (base R only) for independent cross-checking, and a local Chromium/Chrome/Edge binary for PDF/PNG export (HTML reports and SVG figures build cleanly without a browser).

```sh
# 1. Run the automated verification and unit test suite
python -m unittest -v

# 2. Rebuild build/ (SQLite, CSVs, audit JSON) and reports/ (SVGs, HTML, jamovi/SPSS CSV, PDF)
python pipeline.py

# 3. Independently reproduce Ontario counts and shares in base R and compare within 1e-8
Rscript scripts/reproduce_ontario.R
```

On Windows, substitute `py -3` for `python` if `python` is not on `PATH`. To regenerate HTML/SVG/CSV outputs without invoking a headless PDF renderer, run `python pipeline.py --no-pdf`.

## Source attribution

Adapted from Statistics Canada, *Adult admissions to correctional services, 2000/2001–2023/2024*, [Table 35-10-0014-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3510001401) (retrieved 20 December 2026; bundled offline archive `data/35100014.zip`, SHA-256 `bd030c020afd0ff0a2e33ccfd63385be5f128c0a0265a1fae8e73eab9de53c7c`), made available under the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence). See [DATA_SOURCES.md](DATA_SOURCES.md) for full provenance. All derived calculations, charts and reports are independent; no endorsement by Statistics Canada is implied.
