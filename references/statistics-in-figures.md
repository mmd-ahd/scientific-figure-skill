# Statistics in figures: what the marks may claim

## Error bars
| Design | Use | Call |
|---|---|---|
| Same subjects in all conditions, reader compares conditions | within-subject s.e.m. (Cousineau–Morey) or, better, the paired difference | `TC.timecourse(ci="within")`, `TC.difference_curve`, `B.paired_slope` |
| Estimate against zero or chance | 95% CI over subjects | `ci=95` (t-based) |
| Skewed or bounded score, enough subjects | percentile bootstrap over subjects | `ci=("boot", 95)`; unreliable below ~10 subjects |
| n ≤ 10 | draw every subject; the bar is secondary | default in `E.roi_forest`, `E.roi_bars` |

- Name the resampling unit (subjects, sessions, images, models). Voxels, trials and time points within a subject are not independent.
- Morey (2008) corrects Cousineau's normalisation by M/(M−1) in the variance; `stats.within_sem` includes it. With two conditions,
  √2 × that value equals the s.e.m. of the paired difference (tested).
- Overlapping condition bands do not show that a paired difference is absent.

## Time courses
- A cluster-based permutation test supports "the conditions differ", not "from 128 ms on". Bar edges are not onsets
  (Sassenhagen & Draschkow 2019; FieldTrip FAQ on interpreting cluster statistics). Rousselet (2025) quantifies the bias of onset estimates.
- For onsets: estimate a latency per participant (e.g. change point), or bootstrap participants, then draw `TC.latency_strip`.
  It refuses a latency without an interval.
- Smoothing for display is allowed if the caption says so. Test the unsmoothed data.
- A missing bar is not evidence of no effect. Show the equivalence margin (`bound=`, fixed in advance; 90% CI inside ±bound = two
  one-sided tests at 5%, uncorrected over time) or Bayes factors (`TC.bf_strip`).
- Temporal generalisation: training time on y, chance in the middle of a diverging map, one scale for compared matrices, separate
  scale for the difference.

## P values
- Exact P (`sp.sig_bracket` default). Stars only if the caption defines them.
- A permutation P is never 0: `fmt_p(p, n_perm=9999)` prints the smallest attainable value.
- State the correction and its family ("FDR over 8 regions"). Filled versus open markers for corrected significance work better than
  many brackets; one reference condition replaces a forest of pairwise tests.

## Encoding, partitioning, RSA
- Say raw or ceiling-normalised, and never mix them on one axis. Show the ceiling and how it was estimated.
- Unique and shared variance from cross-validated R² can be negative. Print it (open box left of zero); do not clip.
- Venn areas are proportional for two sets with non-negative parts only. Three-set areas cannot be, and the recipe says so.
- Do not fit one trend through trained and untrained models: the pooled correlation can come from the group difference alone
  (Conwell et al. 2024). Use `exclude=` in `E.scaling_fit`.
- Argmax layers are noisy. Give the bootstrap interval (`peak_ci=`) and the row maximum.
- A specification curve shows robustness. Picking its best point and testing it on the same data is circular.
- 2-D embeddings keep only part of the neighbourhoods. `H.density_embedding(X=...)` and `R.mds_thumbs` print how much.

## Caption templates
- `stats.cluster_caption(n=8)` → "Horizontal bars: time points in clusters with P < 0.05 (cluster-based permutation test, 8 subjects);
  bar edges are not estimates of effect onset or offset."
- `stats.error_caption("within", 8)` → "Lines and bands: mean and within-subject s.e.m. (Cousineau–Morey) over subjects (n = 8)."
- Forest: "Filled markers: corrected P < 0.05 (test, correction, family). Small open markers: individual subjects, one shape each."
- RSA: "Grey band: noise ceiling. Triangles on the baseline: above zero; triangles below the ceiling: below its lower bound.
  Arrows: a model (dot) fits better than the model at the arrowhead and all models beyond it (P < 0.05, corrected)."
