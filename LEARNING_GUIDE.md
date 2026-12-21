# Learning and Walkthrough Guide

This guide walks through how the finished deliverables in this repository trace every published figure back to the raw Statistics Canada archive (`data/35100014.zip`).

## 1. Core finding in plain language

In `2023/2024`, Ontario recorded **42,045** remand admissions out of **72,299** total custodial admissions, a remand share of **58.15%**, up **+4.83 percentage points** from **53.32%** in `2019/2020`. Over the same five-year period, Ontario's remand admission count **fell by 584 (−1.37%)**.

The count and the share moved in opposite directions because the non-remand components of the custodial denominator fell much faster: sentenced admissions dropped by **5,251 (−29.46%)** and other custodial statuses fell by **1,810 (−9.29%)**, shrinking total custodial admissions by **7,645 (−9.56%)**.

## 2. Walkthrough of the finished outputs

1. **Two-page evidence brief** — Open [reports/ontario_custodial_admissions_brief.pdf](reports/ontario_custodial_admissions_brief.pdf) (print-ready PDF) or [reports/ontario_custodial_admissions_brief.html](reports/ontario_custodial_admissions_brief.html) (accessible web version with an interactive `2019/2020` vs `2020/2021` baseline toggle).
   - **Page 1** pairs annual custodial admission counts (Panel A) with remand shares (Panel B) on aligned fiscal-year axes, followed by Table 1 showing every component, year-over-year change, endpoint change, zero accounting residual, and separate community admissions (`32,704` in `2023/2024`).
   - **Page 2** unpacks the denominator mechanics, tests baseline and denominator sensitivity, shows Ontario's disconnected 24-year survey history alongside the balanced four-province CCSS peer group (Alberta, British Columbia, Nova Scotia, Saskatchewan), summarises operational workload implications and scope limitations, and frames the follow-up stock/duration question requiring additional evidence.
2. **Methods and national context appendix** — Open [METHODS.md](METHODS.md) for the canonical methodological specification and [reports/methods_and_national_appendix.html](reports/methods_and_national_appendix.html) for the full 14-geography coverage matrix, balanced peer comparison, published aggregate audit (Note 4), reconciliation exceptions, and verbatim Statistics Canada notes.
3. **jamovi / SPSS replication package** — Open [reports/jamovi_spss_guide.md](reports/jamovi_spss_guide.md) and [reports/ontario_custodial_admissions_jamovi_spss.csv](reports/ontario_custodial_admissions_jamovi_spss.csv) to reproduce the Ontario shares using a filter (`geo == 'Ontario' and in_ontario_primary_window == 1`) and computed variables.
4. **Verification record** — Open [VERIFICATION.md](VERIFICATION.md) for the complete evidence log of unit tests, base R cross-checks, clean-directory rebuild comparisons, accessibility checks and PDF page inspection.

## 3. Step-by-step reproduction exercises

### Exercise A: Rebuild from the raw ZIP and trace in SQL

Run the full build and test suite offline:

```sh
python -m unittest -v
python pipeline.py
```

Inspect the raw observations in `build/research.sqlite` using SQL:

```sql
SELECT period, geo, measure, value, status, vector
FROM facts
WHERE geo = 'Ontario'
  AND period IN ('2019/2020', '2023/2024')
  AND measure IN ('Remand', 'Sentenced', 'Other custodial statuses', 'Total custodial admissions', 'Total community admissions')
ORDER BY period, measure;
```

Check the arithmetic by hand:
- `2019/2020`: `100 * 42629 / 79944 = 53.32357650%`
- `2023/2024`: `100 * 42045 / 72299 = 58.15433132%`
- Difference at full precision: `58.15433132 - 53.32357650 = +4.83075482 pp` (`+4.83 pp`).

### Exercise B: Verify why a `2018/2019` baseline is invalid (Note 9)

Query `2018/2019` versus `2019/2020` in `build/analysis.csv`:

```sql
SELECT period, remand, sentenced, other_custody, custody, ROUND(remand_pct, 2) AS remand_pct
FROM analysis
WHERE geo = 'Ontario' AND period IN ('2018/2019', '2019/2020');
```

In `2018/2019`, Ontario reported `4,782` admissions under `Other custodial statuses` (`63.46%` remand share). In `2019/2020`, Ontario transitioned to the Canadian Correctional Services Survey (CCSS) and added legal hold types to other temporary detention (Note 9), jumping `Other custodial statuses` to `19,493` and dropping remand share by more than 10 percentage points in a single year. Computing a continuous trend across `2018/2019`–`2019/2020` would confuse a reporting change with an operational shift.

### Exercise C: Reproduce independently in base R

Run the standalone base R script, which reads `35100014.csv` directly from `data/35100014.zip` with `unz()` and `read.csv()` and compares all 24 Ontario periods to `build/analysis.csv` within `1e-8`:

```sh
Rscript scripts/reproduce_ontario.R
```

### Exercise D: Check sensitivity to baseline and denominator

1. **Baseline shift (`2020/2021` to `2023/2024`):** Compare `2020/2021` (`30,331 / 54,087 = 56.08%`) with `2023/2024` (`42,045 / 72,299 = 58.15%`). Remand count change flips from `−584 (−1.37%)` to `+11,714 (+38.62%)`, and the share rise narrows to `+2.08 pp`.
2. **Alternative denominator (`Remand / (Remand + Sentenced)`):** Compare `2019/2020` (`70.52%`), `2020/2021` (`77.08%`), and `2023/2024` (`76.98%`). From `2020/2021` to `2023/2024`, this ratio is nearly flat (`−0.10 pp`), showing that slower rebound in `Other custodial statuses` (`+20.0%`) drove the post-2020/2021 rise in published remand share.

### Exercise E: Audit another jurisdiction and a missing cell

1. Check `Alberta` in `2000/2001` in `build/analysis.csv`: `custody` is empty (`NULL`) and `remand_pct` is empty (`NULL`), while `community` is `21,588`.
2. Inspect `build/reconciliation_exceptions.csv` to see all 52 area-periods with missing custodial components across Canada, and check why `Provinces and territories` is never summed into any provincial group (`is_aggregate = 1`).

## 4. What this dataset cannot answer

Table 35-10-0014-01 records annual **admission events** in provincial and territorial systems. It cannot answer whether **unique individuals** were admitted more often, whether **average daily remand counts** or **length of stay** increased, how **bail decisions** changed, what occurred in **federal penitentiaries**, or whether specific justice programmes reduced **recidivism**. Answering stock and duration questions requires combining admission flows with average daily custody counts (Table 35-10-0154-01) and episode-duration microdata.
