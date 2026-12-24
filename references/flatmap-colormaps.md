# Flatmap colormaps (`flat.*`) — cortical flatmaps, fMRI

Five maps tuned for pycortex / nilearn / Workbench-style **cortical flatmaps**, plus helpers in
`sciplot.flatmap` (`F`). Visual index: `assets/flatmap_gallery.png` (each map vs the classic it replaces,
same data); demo figure: `examples/demo_flatmap.png` (built by `scripts/flatmap_gallery.py`).

## Pick by data
| Data on the flatmap | Map | Call |
|---|---|---|
| Positive magnitude: encoding R², noise ceiling, accuracy, absolute t | `flat.magma` | `F.quickflat(ax, r2, subj, cmap="flat.magma", vmin=0, vmax=.6, threshold=.1)` |
| Signed: t/z contrast, Δ accuracy, correlation | `flat.roybig` | `F.quickflat(ax, t, subj, cmap="flat.roybig", vmin=-8, vmax=8, threshold=3.1, outline=3.1)` |
| Cyclic: pRF polar angle, phase-encoded delay, orientation | `flat.angle` (via `rgba2d`) | `F.quickflat(ax, F.rgba2d(F.angle_norm(theta, hemifield=True), prf_r2, cmap="flat.angle", pmin=0, pmax=1, smin=.1, smax=.6), subj)` + `F.legend_wheel(inset, hemifield="both")` |
| Ordinal: eccentricity, principal gradient, best DNN layer, latency | `flat.aurora` | `F.quickflat(ax, grad, subj, cmap="flat.aurora")` (gate by R² with `rgba2d` if noisy voxels should fade) |
| 2-D preference × strength: preferred category/layer/feature with R² | `flat.pref2d` | `F.quickflat(ax, F.rgba2d(pref_idx, r2, colors=F.cat_colors(4), smin=.15, smax=.8), subj)` + `F.legend2d(inset, colors=..., labels=...)` |

Reference copies for continuity with HCP papers (not uniform, don't use for new work unless matching):
`hcp.roy_big_bl`, `hcp.psych_fixed` (exact Workbench `PaletteFile.cxx` stops).

## Why these maps (flatmap-specific constraints)
1. **Curvature underlay.** Data sit on binary sulc/gyral greys (sRGB ≈ 0.22–0.54). Every opaque colour must
   stay distinct from mid-grey → all maps keep ≥ 19 ΔE2000 from the curvature greys for |x| ≥ 25 % of range
   (`F.measure(name)["min_de_vs_curvature"]`); low values *fade into* the curvature instead of painting it.
2. **Transparent thresholding** (Taylor et al. 2023 NeuroImage "Highlight results, don't hide them"; Taylor et
   al. 2025 "Go Figure", arXiv:2504.07824): sub-threshold opacity ramps with evidence, supra-threshold is opaque,
   optionally outlined (`threshold=`, `outline=` in `F.quickflat`; `F.with_alpha(cmap, thr)`; registered
   `flat.magma.a`, `flat.roybig.a`). Opaque thresholding (`transparent=False`) only when a convention demands it.
3. **White ROI outlines** sit on top → no map ends in pure white (pycortex `fire`/`hot`, stock `magma` do).
4. **Dual coding** (Allen, Erhardt & Calhoun 2012 Neuron): hue = what (preference, angle), opacity = how much
   (R², t) → `F.rgba2d` + `F.legend2d` / `F.legend_wheel`. Replaces winner-take-all maps that hide strength.
5. **Uniformity**: every map is resampled at equal OKLab arc length; sequential L monotone; diverging arms
   mirror-symmetric in L (Crameri et al. 2020 Nat Commun; Kovesi 2015 arXiv:1509.03700).

## The maps (anchors in `scripts/tools/build_flatmaps.py`, data in `sciplot/data/flatmaps.json`)
Measured with `F.measure` (64 samples, ΔE2000; CVD = Machado 2009, severity 100).

| Map | Path | OKLab L | step-ΔE CV | other | vs classic |
|---|---|---|---|---|---|
| `flat.magma` | indigo #140E36 → magenta #C23B75 → coral → pale gold #FDE5A7 | 0.20→0.93 mono | 0.23 | — | stock magma 0.05→0.98, CV 0.26; `hot` CV 0.50, ends white |
| `flat.roybig` | cyan #A2F5FE ← blue ← **#131416** → crimson → orange → gold #FEE480 | 0.92↘0.21↗0.92 | 0.25* | L asymmetry ≤ 0.007, arms monotone | `hcp.roy_big_bl`: asym 0.16, arms non-monotone (purple→green kink), CV 1.0 |
| `flat.angle` | red #F4514F → gold → teal #1AB8C1 → blue → violet → red | 0.62–0.84 | 0.17 | seamless wrap (ΔE 0) | `hsv` CV 0.60, L 0.45–0.96 (yellow/cyan flare) |
| `flat.aurora` | indigo #290A65 → teal #149C9B → green → gold #FEE56A | 0.27→0.92 mono | 0.17 | chroma ≥ 0.08 even at the dark end | viridis CV 0.16 (similar), jet CV 0.49 non-monotone |

\* `flat.roybig` arms are resampled separately so mirrored values have equal L; the warm arm is a longer
perceptual path, so steps differ between arms (by design: symmetric lightness matters more for sign reading).

Design notes:
- **flat.magma** = matplotlib magma (van der Walt & Smith 2015) cropped to OKLab L 0.20–0.93: no near-black start
  (vanishes on dark curvature, looks like a hole), no near-white tip (hides white ROI lines). Best on
  `theme="dark"` curvature, where it glows; fine on `mid`.
- **flat.roybig** keeps the HCP ROY-BIG-BL idea — **dark centre**, so near-zero melts into curvature and both
  signs glow outward — but replaces its purple→green negative arm with a clean indigo→blue→cyan ramp whose L
  mirrors the red→orange→yellow arm. Red/blue are also the opposite-sign convention readers expect.
- **flat.angle** is a near-isoluminant OKLCH wheel with lightness lifted at yellow (so it is gold, not olive) and
  lowered at blue/violet; four meridian hues stay separable under deutan/protan as olive / yellow / grey-blue /
  blue. Hemifield maps: `angle_norm(theta, hemifield=True)` puts UVM→HM→LVM onto 80 % of the cycle
  (red → teal → violet) so UVM and LVM never share a colour (mapping 180° onto 360° would make both red).
- **flat.aurora** is a viridis-family ramp starting at saturated indigo (not near-black purple) so low values
  still read as colour over grey; for ordinal codes (layer index) sample it with `sp.colors("flat.aurora", k)`.
- **flat.pref2d** is not a fixed table: hue from any map or category list, opacity from strength. Default
  categories `F.cat_colors(n)` are equally spaced samples of `flat.angle`: **n ≤ 4 is CVD-safe** (min ΔE 16 under
  deutan); n = 5–6 only "warn" (≈ 7) → for more categories pass `colors=sp.colors("okabe_ito", n)` or
  group them.

## Rendering recipes
```python
import sys; sys.path.insert(0, "<skill-dir>/scripts")
import sciplot as sp; from sciplot import flatmap as F
sp.use("clean", target="nature")
fig, ax = sp.figure("nature", "double", height_mm=50, mosaic="AB", wspace=0.03)
im = F.quickflat(ax["A"], r2, "fsaverage", cmap="flat.magma", vmin=0, vmax=.6, threshold=.1, theme="dark")
F.colorbar(fig, im, ax["A"], "Prediction accuracy (R²)", ticks=[0, .3, .6], theme="dark")
im = F.quickflat(ax["B"], t, "fsaverage", cmap="flat.roybig", vmin=-8, vmax=8, threshold=3.1, outline=3.1)
F.colorbar(fig, im, ax["B"], "t", ticks=[-8, -4, 0, 4, 8])
sp.label_panels(fig, ax); sp.save(fig, "fig_flat", formats=("pdf", "png"), target="nature")
```
- `F.quickflat(ax, values, subject, ...)`: per-vertex values (n_verts,) or RGBA (n_verts, 4) from `rgba2d`;
  `theme` = curvature greys `dark` | `mid` | `light`; `rois=True` draws ROI outlines from the subject's
  `overlays.svg` **without Inkscape** (`F.draw_rois`, `roi_labels=True` for names, `roi_list=[...]` to filter);
  `zoom=(x0, x1, y0, y1)` in extent fractions (keep x-span/y-span = 1 to preserve the panel aspect).
  Images are rasterized; outlines, labels and colorbars stay vector.
- **Plain pycortex** works by name once sciplot is imported: `cortex.Vertex(d, subj, cmap="flat.magma.a")`,
  `cortex.quickflat.make_figure(v, **F.quickflat_kwargs("dark", with_rois=False))`, then
  `F.draw_rois(fig.axes[0], subj)` (pycortex's own ROI layer needs Inkscape, not installed here).
- **pycortex WebGL viewer / `cortex.Vertex2D`** read PNGs from pycortex's colormap folder: run
  `F.install_pycortex_pngs()` once (opt-in; writes `flat.*.png` and `flat.angle_2D.png`/`flat.aurora_2D.png`
  into the env's `share/pycortex/colormaps`; pass `dest=` to write elsewhere).
- **nilearn** (`plot_surf_stat_map` on `fsaverage.flat_left/right`): `sp.neuro.nilearn_kwargs("surf")` → flat.roybig,
  `"surf_pos"` → flat.magma; any `cmap="flat.*"` name works.
- Helpers: `F.flat_coords(subj)` (vertex x, y in image coordinates — pycortex nudges hemispheres apart),
  `F.roi_centroids(subj)`, `F.flat_image(values, subj)`, `F.angle_norm`, `F.thr_from(threshold, vmin, vmax, kind)`,
  `F.measure(name)`.

## Do / don't
- Same map, limits and threshold across compared panels/subjects; diverging maps symmetric (`vmin=-vmax`).
- State the threshold and that sub-threshold data are shown translucent (methods/legend).
- Colorbars: `F.colorbar` draws the curvature checker behind the transparent part, so readers see the fade.
- Curvature: `dark` for magma/roybig/angle on slides & high-impact figures; `mid` default for print;
  `light` only with dark ROI lines (`ROI_COLOR["light"]`), and avoid flat.magma's light end there.
- Don't use jet/hsv/hot for flatmaps (false edges; hot's white tip hides ROIs), nor winner-take-all categorical
  maps without strength coding.

## Sources
Taylor PA et al. (2023) Highlight results, don't hide them: enhance interpretation, reduce biases and improve reproducibility. NeuroImage (preprint bioRxiv 10.1101/2022.10.26.513929) ·
Taylor PA et al. (2025) Go Figure: transparency in neuroscience images preserves context, arXiv:2504.07824 ·
Allen EA, Erhardt EB, Calhoun VD (2012) Data visualization in the neurosciences, Neuron 74:603 ·
Crameri F, Shephard GE, Heron PJ (2020) Nat Commun 11:5444 · Kovesi P (2015) arXiv:1509.03700 ·
van der Walt S, Smith N (2015) matplotlib viridis/magma (SciPy talk) · HCP Connectome Workbench
`src/Files/PaletteFile.cxx` (ROY-BIG-BL, PSYCH-FIXED) · Gao JS, Huth AG, Lescroart MD, Gallant JL (2015)
pycortex, Front Neuroinform 9:23 (2-D colormaps, Retinotopy_RYBCR) · Gallant-lab voxelwise tutorials
(explainable-variance flatmaps) · Benson NC et al. (2018/2021) HCP 7T retinotopy (polar-angle wheels) ·
Ottosson B (2020) OKLab.
