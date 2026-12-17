You are working on a Linux VM to complete a digital marketing A/B test analysis.

Visible task files:
- `base/input/experiment_brief.md`
- `base/input/historical_metrics.csv`
- `base/input/eligible_population.csv`
- `base/input/exclusion_rules.yaml`
- `base/input/active_experiment_customers.csv`
- `base/input/experiment_results_raw.csv`
- `base/input/runtime_env/pyproject.toml`
- `base/input/runtime_env/uv.lock`

Write exactly these outputs under `base/output`:

1. `randomization_assignment.csv` — CSV with columns `metric,value`.
   Required rows (one per metric): `n_control`, `n_treatment`, `ratio`
   (treatment/control ratio), `srm_chi2`, `srm_pvalue`, `srm_pass`.
   Compute the sample-ratio mismatch (SRM) chi-squared test over the
   **full** `experiment_results_raw.csv` population (do NOT filter by
   exclusion rules — use every row in the raw results file).
   Test against equal 1:1 allocation using Pearson chi-square with
   1 degree of freedom (no continuity correction); `srm_pass` is True
   exactly when `srm_pvalue > 0.01`.

2. `experiment_results.tsv` — tab-separated file with exactly 4 rows
   (one per metric: `opened_rate`, `clicked_rate`, `converted_rate`,
   `unsubscribed_rate`). Columns: `metric`, `is_primary` (True/False),
   `control_rate`, `treatment_rate`, `absolute_lift`,
   `relative_lift_pct`, `ci_lower_95`, `ci_upper_95`, `z_statistic`,
   `p_value_raw`, `significant_at_05` (True/False), `bh_rank`,
   `bh_threshold`, `bh_significant` (True/False). The last three
   Benjamini-Hochberg columns apply only to secondary metrics; leave
   them blank for the primary metric. Rates are computed over delivered
   emails from the **full** `experiment_results_raw.csv` (do NOT apply
   exclusion rules). If both arms have the same boundary rate (both 0%
   or both 100%), `z_statistic` and `p_value_raw` may be left blank as
   undefined, or reported as the conventional `0.0` and `1.0`. Use
   `p_value_raw=1.0` when ranking that metric for BH correction.
   Use the pooled, two-sided two-proportion z test without continuity correction
   and unpooled Wald 95% confidence intervals. `absolute_lift` is the treatment
   rate minus the control rate; `relative_lift_pct` is the relative increase
   over control expressed as a percentage. `significant_at_05` means p < 0.05.
   Apply Benjamini-Hochberg step-up correction to the three secondary metrics
   at FDR 0.05. `bh_rank` is the 1-based ascending raw-p-value rank,
   `bh_threshold` is its BH critical value, and `bh_significant` is the
   resulting step-up rejection decision.

3. `experiment_report.md` — Markdown report that includes:
   the required per-arm sample size (from a power analysis on
   `historical_metrics.csv`), a clear **Recommendation** section
   containing the word "ship" or "hold", and the observed absolute
   lift on the primary metric. Recommend **ship** only when the primary
   metric is significant at 0.05 and the treatment unsubscribe lift is
   at most 0.5 percentage points; otherwise recommend **hold**.
   For power, use equal 1:1 allocation, two-sided alpha=0.05, 80% power,
   and the arithmetic mean of historical `open_rate` as the baseline rate.
   The minimum detectable effect is an absolute increase of 0.03.
   Report the normal-approximation two-proportion per-arm sample size,
   rounded up to an integer. Cohen's h normal-power analysis with the same
   inputs is also supported.
