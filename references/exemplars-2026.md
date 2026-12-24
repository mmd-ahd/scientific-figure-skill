# Papers behind the 2.0 recipes (searched December 2026)

**How far this was checked.** Researchers read captions, main text and code, not the images. "Excerpt" means only a search excerpt was
read. Open a paper's figure yourself before citing it as a visual model. **Own design** marks recipes for which no published example was
verified.

| Recipe | Taken from | What was taken | Checked |
|---|---|---|---|
| `E.model_strip` | Conwell et al. 2024, Nat Commun (s41467-024-53147-y) | one crossbar per model, class ribbon, ceiling band; trained and untrained kept apart | text, code |
| `R.rsa_compare` | Schütt et al. 2023 (PMC10446828); rsatoolbox `vis/model_plot.py` | marks against zero and ceiling, pairwise arrows; rebuilt at journal size | text, code |
| `E.roi_bars` | Doerig et al. 2025, Nat Mach Intell (s42256-025-01072-0) | grouped bars tested against one reference | text |
| `E.voxel_density` | Wang et al. 2023 (bioRxiv 2022.09.27.508760) | log-density histogram with identity line | text, code |
| `F.balance2d` | Henderson et al. 2023 (PMC10255092) | hue = balance, opacity = amount | excerpt |
| `F.with_reliability` | Antonello et al. 2023 (arXiv 2305.11863) | opacity = data quality | text |
| `E.scaling_fit` | Antonello et al. 2023; Gokce & Schrimpf 2025 (PMLR 267) | score against log size, bootstrap band | text; excerpt |
| `E.venn_partition` | Giordano et al. 2023, Nat Neurosci (s41593-023-01285-9) | Euler diagram beside distributions; common terms may be negative | text |
| `TC.timecourse` | Gifford et al. 2022 (PMC9771828); Kietzmann et al. 2019 (arXiv 1903.05946) | ceiling band, rows of significance marks | text |
| `TC.latency_strip` | Zimmermann & Lingnau 2025 (epub.uni-regensburg.de/78228) | onset panel with bootstrap CI | text |
| `TC.tg_matrix` | Dijkstra et al. 2018 (PMC5973830) | training on y, testing on x, cluster contours | text |
| `TC.bf_strip` | Teichmann et al. | Bayes-factor stems | excerpt |
| `B.difficulty_grid` | Tang et al. 2018 (PMC6126774) | performance by visibility and masking against chance | text |
| `B.spec_curve` | Simonsohn et al. 2020; specr | ranked estimates over a choice matrix | text |
| `D.flow_field`, `D.speed_landscape` | Nair et al. 2023, Cell; Vinograd et al. 2024 (s41586-024-07915-x) | flow field; height = length of the flow vector | text |
| `H.raster_with_stimuli` | Rastermap (s41593-024-01783-4); MICrONS (s41586-025-08840-3) | sorted raster under the stimuli | text |
| `H.topographic_sheet` | TDANN (bioRxiv 2023.05.18.541361); All-TNN (s41562-025-02220-7) | model and brain sheets with the same settings | text |
| `H.circuit_graph` | Anthropic attribution graphs (transformer-circuits.pub/2025) | grouped nodes, T-bar inhibition | text |
| `H.paper_colors` | IBL Brain-Wide Map (s41586-025-09235-0) | the same colours in every figure | text |

**Own design:** `roi_forest`, `layer_roi_heatmap`, `verdict_grid`, `mds_thumbs`, `head_inset`, `topomap_strip`, `dumbbell`, the
equivalence band in `difference_curve`. They are generalised from working project figures.

## Limits the literature sets
- An embedding of the biomedical literature kept about 6% of neighbours in 2-D: never read distances off a UMAP.
- "Energy landscape" is only right for gradient systems. `speed_landscape` is labelled as speed.
- NSD papers often replace COCO photographs for copyright reasons: check the licence, or pass placeholder images.

## Tools considered (metadata only, not installed)
marsilea (annotated heatmaps), adjustText (label placement), yabplot (cortex, subcortex, tracts) and datashader (very large scatters) are
maintained and may be worth adding if a need appears; ask the user first. Avoid proplot (needs matplotlib < 3.5) and DABEST inside
`neuroai` (its pins conflict).

## Automated review
Studies of figure-generating systems found that visual feedback helps over one to three rounds, that a styling pass can cost
faithfulness to the data, and that vision models miss overlap and poor colour more than truncated axes. Hence the workflow: deterministic
lint first, then a visual review with located defects, at most about three rounds, data before looks.
