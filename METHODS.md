# Methodology

## 1. Research question and scope

**Primary research question:** *How did the composition of adult custodial admissions change in Ontario between 2019/2020 and 2023/2024, and how can remand admission counts and remand share move in opposite directions?*

- **Observation unit:** Adult correctional admission events recorded by fiscal year (1 April through 31 March). Under Statistics Canada Note 16, each entry to a custodial or community supervision status counts as a separate admission event; one individual can contribute multiple admissions in the same fiscal year when moving between statuses (for example, from remand to sentenced custody) or re-entering supervision later in the year.
- **System scope:** Provincial and territorial adult correctional services reported in Statistics Canada Table 35-10-0014-01. Federal penitentiary admissions (sentences of two years or more) are outside scope, except where federal inmates are admitted to provincial or territorial custody prior to transfer (Note 3).
- **Primary analysis window:** Ontario, fiscal years `2019/2020` through `2023/2024` (five annual observations). Fiscal years are preserved strictly as text labels (`YYYY/YYYY`) throughout all code, tables, figures and exports.
- **Historical context window:** Ontario, `2000/2001` through `2023/2024` (24 fiscal years), presented solely as contextual background with survey breaks explicitly marked and never connected across the 2019/2020 break.

## 2. Source data and integrity controls

All calculations read exclusively from the pinned offline snapshot `data/35100014.zip` (Statistics Canada Table 35-10-0014-01, *Adult admissions to correctional services, 2000/2001–2023/2024*, retrieved 20 December 2026).

- **Archive contents:** `35100014.csv` (3,345 rows; 3,176 numeric values; 169 unavailable `STATUS=".."` rows; 14 geographic areas across 24 fiscal years = 336 area-period records) and `35100014_MetaData.csv`.
- **Integrity verification:** `pipeline.py` checks the SHA-256 digest (`bd030c020afd0ff0a2e33ccfd63385be5f128c0a0265a1fae8e73eab9de53c7c`), verifies `SCALAR_FACTOR == "units"`, confirms `STATUS` is strictly `""` or `".."`, and enforces a one-to-one match between missing values and `STATUS=".."`.
- **Missingness versus zero:** Physically absent CSV rows (15 cells, all Nunavut `Other custodial statuses` from `2000/2001` to `2014/2015`) and published `STATUS=".."` cells (169 rows) are preserved as `NULL`/missing and never coerced to zero. Literal zeroes published in the CSV (24 custodial cells, all in `Other custodial statuses`) are retained as numeric `0` while documenting where Statistics Canada notes describe the category as unavailable (Alberta `2005/2006–2011/2012`, Note 11; Northwest Territories `2016/2017–2023/2024`, Note 14; Nunavut `2019/2020–2023/2024`, Note 15).

## 3. Definitions, denominators and exact arithmetic

All official Statistics Canada category labels are retained verbatim:

- **`Remand`** (Note 19): Detention in provincial or territorial custody while awaiting a further court appearance (unsentenced).
- **`Sentenced`** (Note 18): Detention of convicted offenders, including intermittent sentences.
- **`Other custodial statuses`** (Note 20): Lock-ups, parole violations or suspensions, immigration holds, and temporary detentions without warrants.
- **`Total custodial admissions`** (Note 17): Published total of `Sentenced`, `Remand`, and `Other custodial statuses`.
- **`Total community admissions`** (Note 21): Published total of `Probation`, `Conditional sentence`, and `Other community programs`. Community admissions are reported strictly separately from custodial admissions, and community subtotals (`Probation and conditional sentences`, `Probation`, `Conditional sentence`) are never summed onto their parent categories.

### Derived metrics

1. **Published remand share (primary measure):**
   $$\text{Remand share (\%)} = \frac{100 \times \text{Remand}}{\text{Total custodial admissions}}$$
   Computed only when both inputs are non-missing and $\text{Total custodial admissions} > 0$; otherwise left missing (`NULL`). Using the published custodial total preserves full accounting of all custodial entries in the provincial system.
2. **Alternative denominator diagnostic (excluding `Other custodial statuses`):**
   $$\text{Remand share excluding other custody (\%)} = \frac{100 \times \text{Remand}}{\text{Remand} + \text{Sentenced}}$$
   Computed only when both inputs are non-missing and $(\text{Remand} + \text{Sentenced}) > 0$. Clearly labelled throughout as answering a different question: remand's share among remand and sentenced admissions only, excluding temporary detentions, lock-ups, parole holds and immigration holds.
3. **Accounting residual:**
   $$\text{Residual} = \text{Total custodial admissions} - \text{Remand} - \text{Sentenced} - \text{Other custodial statuses}$$
   Across all 336 area-period records, all 284 complete records reconcile with `Residual = 0` (including every Ontario fiscal year from `2000/2001` to `2023/2024`). All 52 logged exceptions stem from missing custodial series (12 area-periods missing all custodial measures; 40 missing `Other custodial statuses` where `Total custodial admissions = Remand + Sentenced` exactly).
4. **Full-precision rounding rule:** All endpoint differences and year-over-year percentage-point changes are calculated in full double precision before rounding to two decimal places for display. For Ontario `2019/2020` to `2023/2024`:
   - `2019/2020`: $100 \times 42{,}629 / 79{,}944 = 53.3235765036\%$
   - `2023/2024`: $100 \times 42{,}045 / 72{,}299 = 58.1543313186\%$
   - Unrounded difference: $+4.8307548150\text{ percentage points}$ (displayed as `+4.83 pp`).

## 4. Source breaks and metadata review

Metadata notes 1–4, 5–12, 14–21 and 25–29 in `35100014_MetaData.csv` govern period comparability:

- **Ontario (Note 9):** Ontario transitioned from the aggregate Adult Correctional Services Survey (ACS) to the Integrated Correctional Services Survey (ICSS) in `2003/2004`, and from ICSS to the Canadian Correctional Services Survey (CCSS) in `2019/2020`. At the 2019/2020 transition, additional legal hold status types were added to the "other temporary detention" category, causing `Other custodial statuses` to jump from `4,782` (`2018/2019`) to `19,493` (`2019/2020`) and `Remand share` to step down from `63.46%` to `53.32%`. Consequently, no continuous trend is calculated across `2018/2019`–`2019/2020`, and `2019/2020` is the earliest valid baseline under current CCSS definitions.
- **Pandemic period (`2020/2021`):** Ontario custodial admissions fell sharply in `2020/2021` (`Total custodial admissions`: `79,944` to `54,087`, `−32.34%`; `Sentenced`: `−49.39%`; `Remand`: `−28.85%`; `Other custodial statuses`: `−24.40%`). These shifts are described chronologically without attributing causality to specific public-health or justice-system interventions.
- **National aggregate (Notes 3, 4, 26, 28):** The published `Provinces and territories` total omits non-reporting jurisdictions in earlier years (e.g., Alberta `2000/2001–2004/2005` and `2012/2013–2014/2015`; New Brunswick `2000/2001`; Prince Edward Island `2004/2005–2006/2007`; note also that Note 2 states Alberta is unavailable through `2015/2016`, whereas Notes 11 and 28 document the later release of Alberta's `2015/2016` CCSS data). The published aggregate is never added to individual provinces or territories.

## 5. Sensitivity analyses

1. **Baseline sensitivity (`2020/2021` to `2023/2024`):** Shifting the baseline one year forward to the pandemic trough flips the sign of Ontario remand count change from `−584 (−1.37%)` to `+11,714 (+38.62%)`, narrows the published remand share gain from `+4.83 pp` to `+2.08 pp` (`56.08%` to `58.15%`), and brings count and share movements into the same upward direction.
2. **Denominator sensitivity (`Remand / (Remand + Sentenced)`):** Excluding `Other custodial statuses` yields a larger share rise from `2019/2020` to `2023/2024` (`70.52%` to `76.98%`, `+6.46 pp`), but reveals a nearly flat (`−0.10 pp`, `77.08%` to `76.98%`) change from `2020/2021` to `2023/2024`—demonstrating that the post-2020/2021 rise in published remand share was driven by slower rebound in `Other custodial statuses` (`+20.00%`) relative to remand (`+38.62%`) and sentenced (`+39.37%`) admissions.

## 6. National context and balanced peer comparison

Over `2000/2001–2023/2024`, survey transitions across provinces prevent any break-free Canada-wide panel. Over `2019/2020–2023/2024`, all 13 individual jurisdictions have numeric cells, but only **four peer provinces**—**Alberta, British Columbia, Nova Scotia and Saskatchewan**—reported continuously under CCSS with complete non-zero components and no mid-period survey break:

- **Included in balanced CCSS peer group (4 provinces):** Alberta (Notes 11, 28), British Columbia (Note 12), Nova Scotia (Note 7; caveat: remand includes federal court holds), Saskatchewan (Note 10).
- **Focal jurisdiction (reported separately):** Ontario (Note 9).
- **Excluded jurisdictions (8):** Prince Edward Island (2022/2023 transition to CCSS, Note 6); Newfoundland and Labrador and New Brunswick (ICSS reporting, Notes 2, 5, 8; NL excludes short RCMP remands); Quebec, Manitoba, Yukon, Northwest Territories and Nunavut (aggregate ACS survey, Notes 2, 14, 15, 27; abrupt 2020/2021 drops in `Other custodial statuses` in Quebec and Manitoba; literal zeroes published where Notes 14–15 report `Other custodial statuses` unavailable in NWT and Nunavut).
- **Published `Provinces and territories` aggregate:** Kept strictly separate; never summed with any province.

The balanced peer share is calculated strictly as the **ratio of summed counts**:
$$\text{Peer remand share (\%)} = \frac{100 \times \sum_{j \in \text{peers}} \text{Remand}_j}{\sum_{j \in \text{peers}} \text{Total custodial admissions}_j}$$

## 7. Why descriptive decomposition fits this research question

The dataset provides five annual aggregate totals for Ontario under consistent CCSS definitions (`2019/2020`–`2023/2024`). Five aggregate observations are insufficient for econometric causal identification, time-series modelling, or individual-level inference. Moreover, Table 35-10-0014-01 represents a complete administrative census of reported provincial admissions rather than a probability sample, making inferential significance tests decorative and potentially misleading. Exact accounting decomposition, paired count-and-share visualisation, sensitivity checks and cross-platform numerical replication directly answer the policy question without overstating what administrative counts can establish.

## 8. Independent replication architecture

1. **Primary Python + SQLite pipeline (`pipeline.py`, `analysis.sql`, `report_builder.py`):** Python 3.11+ standard library only; validates archive hash, loads facts into SQLite, computes all metrics, generates SVG figures, accessible HTML reports, jamovi/SPSS CSV, and two-page PDF briefing.
2. **Independent base R replication (`scripts/reproduce_ontario.R`):** Uses only base R (`unz`, `read.csv`) directly on `data/35100014.zip` and verifies all 24 Ontario fiscal years across 7 metrics against Python within `1e-8`.
3. **jamovi / SPSS replication package (`reports/ontario_custodial_admissions_jamovi_spss.csv`, `reports/jamovi_spss_guide.md`):** UTF-8 CSV preserving fiscal years as text, with variable dictionary, missing-value rules, and a worked filter + computed-variable replication.

## 9. Limitations

- **Flow, not stock or duration:** Admission counts cannot determine average daily remand populations or length of stay.
- **No individual-level attribution:** Data cannot isolate unique persons, repeat admissions, bail outcomes, judicial discretion, recidivism, or programme effectiveness.
- **Administrative classification differences:** Even among CCSS provinces, operational definitions differ across provincial ministries (Notes 2, 7, 9, 12).
