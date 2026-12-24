---
name: scientific-figure
description: Build publication-grade, modern scientific figures with matplotlib for neuroscience and NeuroAI. Use whenever the user wants a figure, plot, panel, schematic, graphical abstract, poster or slide figure, palette or colormap for a paper, preprint, thesis or talk, or wants an existing figure made prettier, journal-compliant or colour-blind safe. Recipes for EEG/MEG/spike time courses with cluster bars, onset latencies, topomaps, temporal generalisation, fMRI ROI forests, variance partitions, layer maps, flatmaps, RSA model comparison, RDMs, MDS with stimuli, occlusion and masking curves, specification curves, model zoos, scaling, flow fields, embeddings, rasters and model schematics. Exact journal sizes (Nature, Cell/Neuron, Science, eLife, PNAS, JNeurosci, PLOS, NeurIPS/ICLR/ICML), 279 palettes with measured colour-vision safety, and a linter for overlaps, clipped text, truncated bars, colormaps, strokes and fonts.
---

# Scientific figures (sciplot 2.0)

Library: `scripts/sciplot`; `<skill-dir>` is the folder holding this file. Use the project's Python (numpy + matplotlib ≥ 3.7;
scipy for most 2.0 recipes, `mne` for sensors, `pycortex` for real flatmaps; ask before installing). Font: Inter, else a fallback that
`lint` reports; `scripts/install_fonts.py` installs it.

## 1. What are you showing?
Pick the recipe, **Read its picture** in `examples/recipes/<name>.png`, then copy the builder of that name from
`scripts/gallery.py`. Options: `references/recipes.md`. All recipes at a glance: `examples/recipes/_contact_sheet.png`.

| Question the panel answers | Recipe |
|---|---|
| When does an effect appear? | `TC.timecourse` + `sig=` bars; onsets: `TC.latency_strip` |
| Do two conditions differ over time, or are they equivalent? | `TC.difference_curve(bound=)`; evidence for none: `TC.bf_strip` |
| Does a code persist or generalise over time? | `TC.tg_matrix` |
| The same in many regions or subjects | `TC.small_multiples` |
| Which sensors? | `SE.head_inset`, `SE.topomap_strip` |
| How strong is an effect per ROI? | `E.roi_forest` (few subjects), `E.roi_bars` (against one reference), `E.verdict_grid` (overview) |
| What does each model explain uniquely? | `E.partition_bars` + `E.venn_partition` |
| Which layer fits which area? | `E.layer_roi_heatmap`, `neuro.layer_profile` |
| Model A or B, per voxel | `E.voxel_density`; on cortex `F.balance2d`, `F.overlap_map`, `F.with_reliability` |
| Many models; effect of size | `E.model_strip`; `E.scaling_fit` |
| Which model matches the geometry? | `R.rsa_compare`, `R.rdm_row`, `R.mds_thumbs`, `R.rdm_movie` |
| Accuracy by occlusion, mask or SOA | `B.difficulty_grid` + `B.stimulus_grid` |
| Change per item / per subject | `B.dumbbell` / `B.paired_slope` |
| Does the result depend on analysis choices? | `B.spec_curve` |
| Population dynamics | `D.flow_field`, `D.trajectories_3d`, `D.speed_landscape` (beside a 2-D view) |
| Many neurons, stimuli, large embeddings | `H.raster_with_stimuli`, `H.density_embedding`, `H.topographic_sheet` |
| Model or method overview | `H.feature_stack` (real activations) + `sciplot.schematic`, `H.circuit_graph` |
| Single-neuron and group basics, brain-viz presets | `neuro.*`: `references/neuro-figure-patterns.md`; surfaces: `references/flatmap-colormaps.md` |

Complete figures to start from: `fig_eeg`, `fig_fmri`, `fig_occlusion`, `fig_model` (same folder and script).

Reuse a project's own style module and colours when it has one; do not restyle finished scripts unasked.

## 2. Workflow
1. **Message.** One sentence for the figure, one per panel. Venue and width: ask if it matters, else `nature` `double`.
2. **Setup** at final size: `sp.use("clean", target=...)`, then `sp.figure(...)`. One colour per condition for the whole paper:
   `sp.paper_colors("figures/colors.json", ...)`.
3. **Build** from recipes. Draw data panels first, then `sp.freeze_layout(fig)` before any `schematic.canvas`.
4. **Finish**: `sp.compare(axes)` for panels readers will compare; `sp.label_panels(fig, axes, align="column")` last;
   `sp.save(fig, path, formats=("pdf", "png"), target=...)`, which also lints.
5. **Lint**: fix every `error`. Fix a `warn` or record why not: `sp.waive(fig, rule, reason)`.
6. **Look**: Read the PNG. Mandatory, because a clean lint does not mean a good figure. List located defects ("label b covers the
   blue line"), fix, repeat; at most about three rounds. Check the numbers against the data first, looks second.
7. **Deliver** the vector PDF, a PNG, a caption (error bars, n, unit, test, correction; `sp.stats.*_caption()`), a one- or
   two-sentence alt text, and open caveats.

```python
import sys; sys.path.insert(0, "<skill-dir>/scripts")
import sciplot as sp
from sciplot import timecourse as TC, encoding as E

sp.use("clean", target="nature")
fig, ax = sp.figure("nature", "double", height_mm=62, mosaic="AAB")
TC.timecourse(ax["A"], t, {"Word": W, "Sentence": S}, colors, ci="within", chance=0,      # W, S: (subjects, time)
              sig={"Word": mask_w, "Sentence": mask_s}, ylabel="Partial correlation $r$")
E.roi_forest(ax["B"], {"Word": Wr, "Sentence": Sr}, roi_names, groups, colors, xlabel="Mean $r$ (95% CI)")
sp.label_panels(fig, ax, align="column")
sp.save(fig, "figures/fig2", formats=("pdf", "png"), target="nature")
```

## 3. Look: refined journal
- White background, grey context, one or two accents, real stimuli or brain insets where they explain faster than words.
- Series names on the lines. For the Nature family, black text plus a colour key (`text="ink"`, automatic in recipes);
  coloured words are fine elsewhere if they reach 4.5:1.
- At most 5 hues per panel; more means highlight + grey, or small multiples. Hue alone may merge in greyscale: vary lightness too.
- No titles inside figures, no rainbow maps, no decoration that carries no data, no AI-generated imagery.
- 3-D only for 3-D data. A 2-D colour map needs its 2-D key and, in the supplement, the two 1-D maps.

## 4. Honesty rules
- Show every subject when n ≤ 10, the distribution otherwise. Name the error bar and the resampling unit.
- Cluster bars say *that* conditions differ, not *when* the effect starts. Onsets need their own estimate with an interval.
- No significance bar is not evidence of no effect: use an equivalence margin or Bayes factors.
- Negative unique or shared variance is printed, never clipped. Raw and ceiling-normalised scores never share an axis.
- Compared panels share limits. Exact P by default. Details and captions: `references/statistics-in-figures.md`.

## 5. References (load when needed)
`recipes.md` options · `api.md` foundations, lint rules, maintenance · `statistics-in-figures.md` · `exemplars-2026.md` papers behind
the recipes · `journal-specs.md` · `design-principles.md` · `color-science.md` · `palettes.md` · `flatmap-colormaps.md` ·
`neuro-figure-patterns.md` · `trends-2026.md` themes for web and slides · `research-report.md` (October 2026 background).

**Persian or Arabic labels:** matplotlib ≥ 3.11 shapes them itself. Pass plain text; `arabic_reshaper`/`python-bidi` now reverse it.
