# How did the composition of adult custodial admissions change in Ontario?

Prepare an evidence brief for a justice policy analyst. Explain how the number of remand admissions and their share of all custodial admissions can move in different directions. Use Ontario from 2019/2020 to 2023/2024 as the primary case. Preserve fiscal years as labels. Add the longer history only as context with breaks clearly marked.

## Research design

1. Read metadata notes 1–4, 9, 11 and all jurisdiction-specific notes used. Record the research question, observation unit, inclusion criteria, source breaks and denominator in METHODS.md. Ontario changed survey and legal hold coverage in 2019/2020. Do not calculate a continuous trend across this break. Discuss pandemic-period changes without attributing causality.
2. Produce annual counts for remand, sentenced, other custodial statuses and total custody. Separately show total community admissions. Compare end points and consecutive years in counts and percentage points. Define remand share as 100 × remand / total custodial admissions. Keep the published denominator. Report residuals when categories fail to reconcile. Do not add community subtotals to their parents.
3. Test sensitivity by changing the baseline to 2020/2021. Explain what changes. As a separate diagnostic, show the effect of excluding other custody from the denominator, clearly labelled as a different question. Leave ratios missing when inputs are missing or denominators non-positive.
4. Add a national context appendix with coverage by jurisdiction and year. The published aggregate can omit jurisdictions. Never include it in a sum of provinces. If presenting a balanced comparison, list included and excluded jurisdictions, require complete cells and comparable definitions throughout, and calculate the ratio of summed counts. Omit the comparison if methodological breaks prevent it.
5. Independently reproduce Ontario counts and shares from the raw ZIP with base R using unz and read.csv. Compare unrounded results to Python within 1e-8. Include a runnable Rscript command and explicit verification status. The Python path must generate all primary outputs independently. Provide a jamovi/SPSS-ready UTF-8 CSV, import instructions, variable dictionary with levels, missing value rules and a worked replication using a filter and computed variable.
6. Produce a two-page PDF briefing, accessible HTML equivalent and separate methods appendix. Pair a count chart with a share chart using aligned dates, clear denominators and direct labels. Include a short answer, implications for interpreting workload, data limitations and one question requiring additional evidence. Include a breakdown table and linked source notes.

## Interpretation

Admissions are events. One person can contribute several. This table describes provincial and territorial systems. Avoid claims about unique people, federal penitentiary populations, bail decisions, length of stay, recidivism or programme effectiveness. Five annual totals do not justify a causal model or individual-level inference. Explain why descriptive comparisons fit the question. Avoid decorative significance tests.
