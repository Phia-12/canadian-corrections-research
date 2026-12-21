# Completion checks

Run python -m unittest -v and python pipeline.py. Add tests for every new calculation and report export. Verify the following against the original CSV independently.

- 3,345 observations, 3,176 numeric values and 336 area-period rows. Alberta 2000/2001 has missing custody and missing share. A zero denominator must also produce a missing share.
- Ontario 2023/2024 has 42,045 remand, 12,571 sentenced and 17,683 other custodial admissions. Total 72,299. Community admissions 32,704 stay separate.
- Ontario 2019/2020 has 42,629 remand out of 79,944. Use full precision before rounding the share difference. Check that the change in count and change in share have opposite signs.
- Test aggregate exclusion, missing components, the alternative denominator and baseline sensitivity. Log all reconciliation exceptions. Compare R outputs to Python where R is available. Confirm the import file preserves fiscal years as text.

Rebuild twice from a clean generated folder and compare numerical outputs. Test with network disabled after dependency setup. Verify relative links, source credits, readable legends, accessible alternatives, no clipped print content, and exactly two pages in the briefing PDF. Record pass, failure or untested with evidence for each group in VERIFICATION.md.
