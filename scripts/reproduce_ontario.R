#!/usr/bin/env Rscript
# Independent base R reproduction of Ontario adult custodial admissions
# Reads directly from the pinned Statistics Canada ZIP archive using unz() and read.csv().
# No external R packages are required.

args <- commandArgs(trailingOnly = TRUE)
zip_path <- if (length(args) >= 1) args[[1]] else file.path("data", "35100014.zip")
py_csv_path <- if (length(args) >= 2) args[[2]] else file.path("build", "analysis.csv")
out_csv_path <- if (length(args) >= 3) args[[3]] else file.path("build", "r_ontario_check.csv")

if (!file.exists(zip_path)) {
  stop(sprintf("Source archive not found: %s", zip_path))
}

# Read directly from the ZIP archive with UTF-8-BOM handling
con <- unz(zip_path, "35100014.csv")
raw <- read.csv(
  con,
  fileEncoding = "UTF-8-BOM",
  stringsAsFactors = FALSE,
  check.names = FALSE
)

# Preserve fiscal years strictly as character labels
raw$REF_DATE <- as.character(raw$REF_DATE)
raw$VALUE_NUM <- suppressWarnings(as.numeric(raw$VALUE))

# Basic integrity check against expected snapshot dimensions
stopifnot(nrow(raw) == 3345L)
stopifnot(sum(!is.na(raw$VALUE_NUM)) == 3176L)

# Filter to Ontario and core measures
measure_col <- "Custodial and community admissions"
core_measures <- c(
  "Remand",
  "Sentenced",
  "Other custodial statuses",
  "Total custodial admissions",
  "Total community admissions"
)

ont_raw <- raw[raw$GEO == "Ontario" & raw[[measure_col]] %in% core_measures, ]
periods <- sort(unique(ont_raw$REF_DATE))

extract_measure <- function(df, measure_name, period_vec) {
  sub <- df[df[[measure_col]] == measure_name, ]
  idx <- match(period_vec, sub$REF_DATE)
  sub$VALUE_NUM[idx]
}

remand <- extract_measure(ont_raw, "Remand", periods)
sentenced <- extract_measure(ont_raw, "Sentenced", periods)
other_custody <- extract_measure(ont_raw, "Other custodial statuses", periods)
custody <- extract_measure(ont_raw, "Total custodial admissions", periods)
community <- extract_measure(ont_raw, "Total community admissions", periods)

safe_pct <- function(num, den) {
  ifelse(!is.na(num) & !is.na(den) & den > 0, 100.0 * num / den, NA_real_)
}

remand_pct <- safe_pct(remand, custody)
remand_pct_excl_other <- safe_pct(remand, remand + sentenced)
residual <- custody - remand - sentenced - other_custody

ont <- data.frame(
  period = periods,
  geo = rep("Ontario", length(periods)),
  remand = remand,
  sentenced = sentenced,
  other_custody = other_custody,
  custody = custody,
  community = community,
  remand_pct = remand_pct,
  remand_pct_excl_other = remand_pct_excl_other,
  residual = residual,
  stringsAsFactors = FALSE
)

# Primary window: 2019/2020 to 2023/2024 (post-CCSS survey break, Note 9)
primary_periods <- c("2019/2020", "2020/2021", "2021/2022", "2022/2023", "2023/2024")
p <- ont[ont$period %in% primary_periods, ]
p <- p[order(p$period), ]

p$remand_yoy <- c(NA_real_, diff(p$remand))
p$custody_yoy <- c(NA_real_, diff(p$custody))
p$remand_pct_yoy_pp <- c(NA_real_, diff(p$remand_pct))

# Endpoint comparisons at full floating-point precision
r19 <- p[p$period == "2019/2020", ]
r20 <- p[p$period == "2020/2021", ]
r23 <- p[p$period == "2023/2024", ]

delta_remand_19_23 <- r23$remand - r19$remand
delta_custody_19_23 <- r23$custody - r19$custody
delta_share_19_23_pp <- r23$remand_pct - r19$remand_pct
delta_alt_19_23_pp <- r23$remand_pct_excl_other - r19$remand_pct_excl_other

delta_remand_20_23 <- r23$remand - r20$remand
delta_custody_20_23 <- r23$custody - r20$custody
delta_share_20_23_pp <- r23$remand_pct - r20$remand_pct
delta_alt_20_23_pp <- r23$remand_pct_excl_other - r20$remand_pct_excl_other

cat("=== Base R Independent Reproduction: Ontario (2019/2020 to 2023/2024) ===\n")
print(
  data.frame(
    period = p$period,
    remand = p$remand,
    sentenced = p$sentenced,
    other_custody = p$other_custody,
    custody = p$custody,
    community = p$community,
    remand_pct = sprintf("%.6f", p$remand_pct),
    remand_pct_excl_other = sprintf("%.6f", p$remand_pct_excl_other),
    residual = p$residual,
    stringsAsFactors = FALSE
  ),
  row.names = FALSE
)

cat(sprintf(
  "\nPrimary change (2019/2020 -> 2023/2024): remand %+d, custody %+d, share %+.10f pp (%.2f pp), excl-other %+.10f pp (%.2f pp)\n",
  as.integer(delta_remand_19_23),
  as.integer(delta_custody_19_23),
  delta_share_19_23_pp,
  delta_share_19_23_pp,
  delta_alt_19_23_pp,
  delta_alt_19_23_pp
))
cat(sprintf(
  "Baseline sensitivity (2020/2021 -> 2023/2024): remand %+d, custody %+d, share %+.10f pp (%.2f pp), excl-other %+.10f pp (%.2f pp)\n",
  as.integer(delta_remand_20_23),
  as.integer(delta_custody_20_23),
  delta_share_20_23_pp,
  delta_share_20_23_pp,
  delta_alt_20_23_pp,
  delta_alt_20_23_pp
))

# Write full Ontario table with full numeric precision
out_dir <- dirname(out_csv_path)
if (!dir.exists(out_dir)) {
  dir.create(out_dir, recursive = TRUE)
}
write.csv(ont, out_csv_path, row.names = FALSE, na = "")

# Cross-check against Python build/analysis.csv within 1e-8
if (file.exists(py_csv_path)) {
  py <- read.csv(py_csv_path, stringsAsFactors = FALSE)
  py_ont <- py[py$geo == "Ontario", ]
  py_ont <- py_ont[order(py_ont$period), ]
  stopifnot(identical(ont$period, py_ont$period))

  tol <- 1e-8
  compare_cols <- c("remand", "sentenced", "other_custody", "custody", "community", "remand_pct", "residual")
  max_abs_diff <- 0.0
  for (col in compare_cols) {
    r_val <- as.numeric(ont[[col]])
    p_val <- as.numeric(py_ont[[col]])
    both_na <- is.na(r_val) & is.na(p_val)
    if (any(is.na(r_val) != is.na(p_val))) {
      stop(sprintf("Missingness mismatch between R and Python in column: %s", col))
    }
    diffs <- abs(r_val[!both_na] - p_val[!both_na])
    col_max <- if (length(diffs) > 0) max(diffs) else 0.0
    if (col_max > max_abs_diff) {
      max_abs_diff <- col_max
    }
    if (col_max > tol) {
      stop(sprintf("Tolerance exceeded (> 1e-8) in column %s: max diff = %.12g", col, col_max))
    }
  }
  cat(sprintf(
    "\nPython comparison PASS: all 24 Ontario periods across %d columns match within 1e-8 (max abs diff = %.3e).\n",
    length(compare_cols),
    max_abs_diff
  ))
} else {
  cat(sprintf("\nPython comparison SKIPPED: %s not found. Run 'python pipeline.py' first.\n", py_csv_path))
}
