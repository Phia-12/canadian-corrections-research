# jamovi and IBM SPSS Statistics Import and Replication Guide

This guide documents how to import `ontario_custodial_admissions_jamovi_spss.csv` into **jamovi** or **IBM SPSS Statistics**, preserve fiscal-year strings without date coercion, handle missing values accurately, and replicate the headline Ontario remand share finding using a filter and computed variables.

## 1. Source file

- **File:** `reports/ontario_custodial_admissions_jamovi_spss.csv`
- **Encoding:** UTF-8 (no BOM), comma-delimited, standard LF/CRLF line endings, 336 data rows (14 geographic areas &times; 24 fiscal years, `2000/2001`–`2023/2024`) plus 1 header row.
- **Source attribution:** Adapted from Statistics Canada, *Adult admissions to correctional services, 2000/2001–2023/2024*, Table 35-10-0014-01, under the Statistics Canada Open Licence. Independent calculations; no endorsement is implied.

## 2. Import instructions

### Importing into jamovi (2.3+)

1. Open jamovi and select **File &rarr; Open &rarr; Browse**, then select `ontario_custodial_admissions_jamovi_spss.csv`.
2. Immediately verify the **Data** tab column headers:
   - Confirm `fiscal_year` is set to **Measure type: Nominal** and **Data type: Text** (so values remain `"2019/2020"`, never converted to dates).
   - Confirm `geo`, `dguid`, `ontario_survey_regime`, and `reconciliation_status` are **Nominal / Text**.
   - Confirm `is_aggregate` and `in_ontario_primary_window` are **Nominal / Integer**.
   - Confirm all admission counts (`remand_admissions` through `custody_residual`) and share columns (`remand_share_pct`, `remand_share_excl_other_pct`) are **Continuous / Decimal** (or **Continuous / Integer** for counts).
3. Verify that blank cells (for example, `Alberta`, `2000/2001`, `total_custodial_admissions`) display as empty missing cells rather than `0`.

### Importing into IBM SPSS Statistics (27+)

1. Select **File &rarr; Import Data &rarr; CSV Data...** and choose `ontario_custodial_admissions_jamovi_spss.csv`.
2. Ensure **First line contains variable names** is ticked, delimiter is **Comma**, and encoding is **UTF-8**.
3. If using the Text Import Wizard (**File &rarr; Read Text Data...**), explicitly set `fiscal_year` to **String** (width 9) on Step 5 so SPSS does not attempt slash-date parsing.
4. Equivalent SPSS syntax (run from the `reports/` folder or adjust the file path):

```spss
GET DATA  /TYPE=TXT
  /FILE="ontario_custodial_admissions_jamovi_spss.csv"
  /ENCODING='UTF8'
  /DELIMITERS=","
  /QUALIFIER='"'
  /ARRANGEMENT=DELIMITED
  /FIRSTCASE=2
  /VARIABLES=
    geo A30
    dguid A16
    fiscal_year A9
    fiscal_year_start F4.0
    is_aggregate F1.0
    in_ontario_primary_window F1.0
    ontario_survey_regime A8
    remand_admissions F10.0
    sentenced_admissions F10.0
    other_custodial_admissions F10.0
    total_custodial_admissions F10.0
    total_community_admissions F10.0
    custody_residual F10.0
    remand_share_pct F12.8
    remand_share_excl_other_pct F12.8
    reconciliation_status A24.
VARIABLE LEVEL geo dguid fiscal_year is_aggregate in_ontario_primary_window
  ontario_survey_regime reconciliation_status (NOMINAL).
VARIABLE LEVEL fiscal_year_start remand_admissions sentenced_admissions
  other_custodial_admissions total_custodial_admissions total_community_admissions
  custody_residual remand_share_pct remand_share_excl_other_pct (SCALE).
EXECUTE.
```

## 3. Variable dictionary

| Variable name | Description | Units | jamovi level / type | SPSS level / format | Missing value rule |
| --- | --- | --- | --- | --- | --- |
| `geo` | Official Statistics Canada geographic area label | Text label | Nominal / Text | Nominal / `A30` | Never missing |
| `dguid` | Statistics Canada Dissemination Geography Unique Identifier | Text code | Nominal / Text | Nominal / `A16` | Never missing |
| `fiscal_year` | Fiscal year spanning 1 April to 31 March (`YYYY/YYYY`) | Text label | Nominal / Text | Nominal / `A9` | Never missing; keep as text |
| `fiscal_year_start` | Starting calendar year of the fiscal year (e.g., `2019` for `2019/2020`) | Year | Continuous / Integer | Scale / `F4.0` | Never missing; for sorting only |
| `is_aggregate` | Indicator: `1` = published `Provinces and territories` aggregate; `0` = individual province/territory | Indicator (`0`/`1`) | Nominal / Integer | Nominal / `F1.0` | Never missing; exclude `1` from provincial sums |
| `in_ontario_primary_window` | Indicator: `1` = Ontario `2019/2020`–`2023/2024`; `0` = all other rows | Indicator (`0`/`1`) | Nominal / Integer | Nominal / `F1.0` | Never missing |
| `ontario_survey_regime` | Ontario survey regime (`ACS`, `ICSS`, `CCSS`; blank for other jurisdictions) | Text label | Nominal / Text | Nominal / `A8` | Blank outside Ontario |
| `remand_admissions` | Adult admissions to remand | Admission events | Continuous / Integer | Scale / `F10.0` | Empty cell = system-missing (`..` in source) |
| `sentenced_admissions` | Adult admissions to sentenced custody (includes intermittent sentences) | Admission events | Continuous / Integer | Scale / `F10.0` | Empty cell = system-missing (`..` in source) |
| `other_custodial_admissions` | Adult admissions to other custodial statuses | Admission events | Continuous / Integer | Scale / `F10.0` | Empty cell = system-missing (`..` or absent in source); literal `0` retained where published |
| `total_custodial_admissions` | Published total adult custodial admissions | Admission events | Continuous / Integer | Scale / `F10.0` | Empty cell = system-missing |
| `total_community_admissions` | Published total adult community admissions (kept strictly separate from custody) | Admission events | Continuous / Integer | Scale / `F10.0` | Empty cell = system-missing |
| `custody_residual` | `total_custodial_admissions - remand_admissions - sentenced_admissions - other_custodial_admissions` | Admission events | Continuous / Integer | Scale / `F10.0` | Empty cell whenever any of the 4 custodial terms is missing |
| `remand_share_pct` | Published remand share: `100 * remand_admissions / total_custodial_admissions` | Percent (%) | Continuous / Decimal | Scale / `F12.8` | Empty cell if input missing or denominator `<= 0` |
| `remand_share_excl_other_pct` | Diagnostic share: `100 * remand_admissions / (remand_admissions + sentenced_admissions)` | Percent (%) | Continuous / Decimal | Scale / `F12.8` | Empty cell if input missing or denominator `<= 0` |
| `reconciliation_status` | Audit flag (`reconciled`, `missing_component`, `all_custody_missing`) | Text label | Nominal / Text | Nominal / `A24` | Never missing |

## 4. Missing value rules

- **System-missing representation:** Unavailable Statistics Canada values (`STATUS=".."`) and physically absent CSV rows are encoded as empty cells (`""`), which jamovi and SPSS import as system-missing (`SYSMIS`). Do **not** recode missing values to `0` or sentinel numbers such as `-99`.
- **Retained zeroes:** Reported numeric `0` values (24 rows in `other_custodial_admissions`) remain `0`. Refer to `METHODS.md` and Statistics Canada Notes 11, 14 and 15 before interpreting zeroes in Alberta (`2005/2006–2011/2012`), Northwest Territories (`2016/2017–2023/2024`), or Nunavut (`2019/2020–2023/2024`).
- **Non-positive denominators:** Any computed share must evaluate to system-missing when the denominator is missing or `<= 0`.

## 5. Worked replication using a filter and computed variables

### Option A: jamovi steps

1. **Apply filter (Data &rarr; Filters):**
   Enter the filter formula:
   ```
   geo == 'Ontario' and in_ontario_primary_window == 1
   ```
   Confirm that exactly **5 rows** remain active (`2019/2020` through `2023/2024`).
2. **Create computed variable `remand_share_check` (Data &rarr; Compute):**
   ```
   IF(total_custodial_admissions > 0, 100 * remand_admissions / total_custodial_admissions, NULL)
   ```
3. **Create diagnostic computed variable `remand_excl_other_check` (Data &rarr; Compute):**
   ```
   IF((remand_admissions + sentenced_admissions) > 0, 100 * remand_admissions / (remand_admissions + sentenced_admissions), NULL)
   ```
4. **Create reconciliation check `residual_check` (Data &rarr; Compute):**
   ```
   total_custodial_admissions - remand_admissions - sentenced_admissions - other_custodial_admissions
   ```
5. **Inspect results (Exploration &rarr; Descriptives, or read the 5 active rows in the Data tab)** and compare against the expected table below.

### Option B: IBM SPSS Statistics syntax

```spss
COMPUTE filter_ont = (geo = "Ontario" AND in_ontario_primary_window = 1).
FILTER BY filter_ont.

DO IF (NOT MISSING(remand_admissions) AND NOT MISSING(total_custodial_admissions) AND total_custodial_admissions > 0).
  COMPUTE remand_share_check = 100 * remand_admissions / total_custodial_admissions.
END IF.

DO IF (NOT MISSING(remand_admissions) AND NOT MISSING(sentenced_admissions) AND (remand_admissions + sentenced_admissions) > 0).
  COMPUTE remand_excl_other_check = 100 * remand_admissions / (remand_admissions + sentenced_admissions).
END IF.

COMPUTE residual_check = total_custodial_admissions - remand_admissions - sentenced_admissions - other_custodial_admissions.
FORMATS remand_share_check remand_excl_other_check (F8.4) residual_check (F8.0).
LIST VARIABLES = fiscal_year remand_admissions sentenced_admissions other_custodial_admissions
  total_custodial_admissions total_community_admissions remand_share_check remand_excl_other_check residual_check.
FILTER OFF.
```

### Expected verification output (Ontario, 2019/2020–2023/2024)

| `fiscal_year` | `remand_admissions` | `sentenced_admissions` | `other_custodial_admissions` | `total_custodial_admissions` | `total_community_admissions` | `remand_share_check` | `remand_excl_other_check` | `residual_check` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `2019/2020` | 42,629 | 17,822 | 19,493 | 79,944 | 29,409 | 53.3236% | 70.5183% | 0 |
| `2020/2021` | 30,331 | 9,020 | 14,736 | 54,087 | 19,362 | 56.0782% | 77.0781% | 0 |
| `2021/2022` | 30,508 | 9,955 | 15,209 | 55,672 | 28,219 | 54.7995% | 75.3973% | 0 |
| `2022/2023` | 35,258 | 10,625 | 15,741 | 61,624 | 29,700 | 57.2147% | 76.8433% | 0 |
| `2023/2024` | 42,045 | 12,571 | 17,683 | 72,299 | 32,704 | 58.1543% | 76.9829% | 0 |

Subtracting unrounded `2019/2020` from `2023/2024` confirms:
- Remand admissions: `42,045 - 42,629 = -584` (`-1.37%`)
- Total custodial admissions: `72,299 - 79,944 = -7,645` (`-9.56%`)
- Published remand share: `58.154331 - 53.323577 = +4.8308 pp` (`+4.83 pp`)
- Diagnostic share (excluding other custody): `76.982935 - 70.518271 = +6.4647 pp` (`+6.46 pp`)
- Separate community admissions: `32,704 - 29,409 = +3,295` (`+11.20%`)

### Optional missing-value verification check

Remove the Ontario filter and filter instead to `geo == 'Alberta' and fiscal_year == '2000/2001'`. Confirm that `remand_admissions`, `total_custodial_admissions`, and `remand_share_check` are all system-missing, while `total_community_admissions` equals `21,588`.
