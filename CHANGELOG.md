# Changelog

## Unreleased
- Fixed the brain-viz demo: the topomaps used the first 64 names of a dense montage, which left the back of the head empty.
  They now use a complete 64-channel cap, and the glass brain has a colour scale.

## 2.0.0 — 2026-12-24
- New recipe modules: `timecourse`, `sensors`, `encoding`, `rsa`, `behaviour`, `dynamics`, `hero`, `flatmap`, `stats`.
  35 recipes and 4 complete figures in `scripts/gallery.py`, rendered in `examples/recipes/`.
- Flatmap colormaps; the palette bank now has 279 palettes.
- Linter rewritten: findings carry a rule and a severity, and can be waived with a reason. New rules: text overlap and
  clipping, truncated bars, missing colorbars, legends or insets over data, mismatched limits, maximum strokes, coloured text.
- **Changed:** `sig_bracket` prints the exact P value; use `style="stars"` for stars. Coloured labels reach 4.5:1 contrast.
- Fixed: `fmt_p(0)` crash, NaN P shown as "n.s.", `sp.context` theme switching, constant data in rainclouds, column-aligned
  panel letters (`label_panels(align="column")`), colliding line labels.
- `SKILL.md` rewritten around the question a panel answers; new references on statistics, recipes and exemplars.

## 1.0.0 — 2026-10-14
First public release.

- `sciplot` library: venue presets (Nature family, Cell Press, Science, eLife, PNAS, JNeurosci, PLOS,
  NeurIPS/ICLR, ICML, slides, posters, graphical abstracts, web), six themes, 197-palette CVD-measured colour
  bank, semantic neuro palettes, OKLCH colour math.
- Panel recipes for comp-neuro/NeuroAI (`sciplot.neuro`) and mm-precise schematics (`sciplot.schematic`).
- Brain-viz presets for nilearn, MNE, pycortex and PyVista.
- `sp.save` exports editable vector PDF/SVG and runs the figure linter (sizes, strokes, widths, contrast,
  CVD separation, rainbow colormaps, font actually rendered).
- Works on a minimal install (numpy + matplotlib). Optional packages (cmcrameri, cmasher, colorspacious,
  scipy, seaborn, nilearn, mne) are used when present, with graceful fallbacks.
- `scripts/install_fonts.py` for Inter / JetBrains Mono, 42 portable `.mplstyle` files, pytest suite, CI,
  release zip for claude.ai.
