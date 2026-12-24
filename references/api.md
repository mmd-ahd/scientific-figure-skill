# API of the foundations

Recipes are in `recipes.md`. Everything below predates 2.0 unless marked **new**.

| Need | Call |
|---|---|
| Theme × venue | `sp.use(theme, target, font="auto"/"inter"/"geist"/"plex"/"source"/"arial", palette=, bg=, scale=, grid=)`; temporary: `with sp.context(...)` |
| Themes | `clean` (journal default) · `editorial` (FT/Economist: y-hairlines, no y-spine, bold titles) · `soft` (pale panel + white grid) · `ink` (monochrome + accent) · `paper` (Cloud Dancer bg; web/posters) · `dark` (slides) |
| Figure/layout | `sp.figure(target, width, height_mm, mosaic=, width_ratios=, height_ratios=, hspace=, wspace=)`, `sp.figsize`, `sp.layout.VENUES` |
| Axes polish | `sp.max_ticks(ax, 4)`, `sp.offset_spines(ax, 3)`, `sp.trim_spines(ax)`, `sp.range_frame(ax, x, y)`, `sp.layout.inset(ax, bounds)` |
| Panel letters | `sp.label_panels(fig, ax_dict_or_list, align="column")` — venue case/size, row-aligned; **new** `align="column"` also lines letters up down a column (default stays per panel) |
| Colours | `sp.colors(name, n)`, `sp.cmap(name)`, `sp.highlight(n, idx, accent)`, `sp.shades(c, n)`, `sp.paired(name)`, `sp.semantic("neuro.ei")`, `sp.theme_colors()`, `sp.palettes.NEUTRALS/BACKGROUNDS`, `sp.palettes.swatch([...], cvd=True)` (PNG to Read) |
| Colour math | `sp.color.oklch(L,C,h)`, `lighten/darken/mix/tints/desaturate`, `ensure_contrast`, `contrast_ratio`, `delta_e`, `simulate_cvd`, `sp.palettes.build_categorical(n)` |
| Annotations | `sp.label_lines(ax, place="auto", text="ink")` (**new**: labels at peaks when line ends converge; black text + colour key), `sp.label_point`, `sp.sig_bracket` (**changed**: a number prints exact P; `style="stars"` for stars), `sp.annotate.fmt_p(p, n_perm=)`, `sp.scale_bar`, `sp.event_lines`, `sp.shade`, `sp.slim_colorbar`, `sp.annotate.halo`, `sp.annotate.value_labels` |
| Neuro recipes | `neuro.mean_ci, raster, psth, activity_heatmap, rdm, trajectories, style_3d, gradient_line, embedding, axis_arrows, dots_and_summary, raincloud, half_violin, layer_profile, tuning_curve, connectivity, learning_curves, image_panel` |
| Brain-viz | `neuro.nilearn_kwargs(kind)` (`surf` signed → flat.roybig, `surf_pos` → flat.magma), `neuro.mne_topomap_kwargs()`, `neuro.pycortex_quickflat_kwargs()`, `neuro.pyvista_theme(dark)`, `neuro.normalize_text(fig)` |
| Flatmaps (fMRI) | `from sciplot import flatmap as F` · maps `flat.magma` (R²/accuracy), `flat.roybig` (signed t), `flat.angle` (polar angle/phase), `flat.aurora` (gradients/layer), `flat.pref2d` = `F.rgba2d(pref, strength)` · `F.quickflat(ax, values, subj, cmap, vmin, vmax, threshold, outline, theme, zoom)`, `F.colorbar`, `F.legend2d`, `F.legend_wheel`, `F.draw_rois` (no Inkscape), `F.angle_norm`, `F.cat_colors`, `F.flat_coords`, `F.measure`; pycortex by name `cmap="flat.magma.a"` |
| Schematics (mm canvas) | **new** `sp.freeze_layout(fig)` first, then `S.canvas(ax)`, `S.box(ax, xy, w=None, h=None, text, fc, anchor="ll"/"c")` (auto-size), `S.pill`, `S.circle`, `S.arrow(p1, p2, rad, style)`, `S.connect(a, b, sides)`, `S.pipeline`, `S.network(layers)`, `S.recurrent_unit`, `S.layer_stack`, `S.prism`, `S.mini_trace`, `S.mini_matrix`, `S.gradient_box`, `S.bracket` |
| Export & QA | `sp.save(fig, path, formats, dpi=600, target)`, `sp.preview(fig)`, `sp.export.pdffonts(pdf)`, `sp.check.lint(fig, target)`, **new** `sp.waive(fig, rule, reason)`, `sp.compare(axes)` (lint flags unequal limits), `sp.check.palette_report(colors)` |
| No-package use | `plt.style.use("~/.claude/skills/scientific-figure/styles/<theme>-<target>.mplstyle")` |
| Statistics (**new**) | `sp.stats.within_sem` (Cousineau–Morey), `t_ci`, `boot_ci`, `runs`, `neighbour_preservation`, `cluster_caption()`, `error_caption()` |
| Paper colours (**new**) | `PC = sp.paper_colors("figures/colors.json", vision="#7B1E3A", ...)`: one stored colour per condition; redefinition raises |

## Lint rules (`sp.check.RULES`)
`error`: font-size, contrast, text-overlap, text-clipped, legend-over-data, truncated-bar, rainbow, unequal-limits, size (too wide/tall).
`warn`: inset-over-data, size (non-standard), thin-stroke, thick-stroke, no-colorbar, cvd, many-hues. `note`: coloured-text (Nature family), canvas-drift.
It cannot see: text over data marks, wrong data, poor hierarchy, misleading comparisons. Look at the PNG.

## Maintenance
- Rebuild palette measurements/gallery/catalog after editing palettes: `python scripts/palette_gallery.py`.
- Re-import upstream palettes: `python scripts/tools/build_imported_palettes.py <downloads-dir>` (sources in its docstring).
- Regenerate `.mplstyle` files: `python -c "import sciplot.styles as s; s.write_mplstyles()"` (from `scripts/`).
- After any code change: `python -m pytest` in the skill folder (about 1 min; split by `-k nature|cell|neurips|slide`), then
  `python scripts/gallery.py` (~10 s) and look at `examples/recipes/_contact_sheet.png`; `python scripts/demo_figures.py <outdir>`.
- New recipe: add the function, a builder in `scripts/gallery.py` (tests pick it up), then `python scripts/tools/build_recipes_md.py`.
- History: the skill folder is a local git repository (no remote).
- Flatmap maps: edit anchors in `scripts/tools/build_flatmaps.py` → run it (writes `sciplot/data/flatmaps.json`) →
  `python scripts/flatmap_gallery.py` (renders on pycortex's bundled S1; ~35 s) → view `assets/flatmap_gallery.png` and
  `examples/demo_flatmap.png` → `python scripts/palette_gallery.py`.
