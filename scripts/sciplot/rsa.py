"""Representational similarity panels: model comparison with noise ceiling, RDM rows, MDS maps."""
from __future__ import annotations

import matplotlib as mpl
import numpy as np
from matplotlib.patches import Polygon

from . import color as C
from . import stats as ST
from ._util import as_colors, bg, fs, ink, muted


def rsa_compare(ax, scores, names, colors=None, ceiling=None, ci="sem", p_pair=None, p_zero=None, p_ceiling=None,
                alpha=0.05, sort=False, ylabel="RDM correlation", style="dots", pairs="arrows"):
    """Model RDM fits with a noise ceiling and compact significance marks (after rsatoolbox / Schütt et
    al. 2023, rebuilt at journal size).

    scores: (n_subjects, n_models). p_* are P values *already corrected* in the analysis:
      p_zero (n_models,)     triangle standing on the baseline = above zero
      p_ceiling (n_models,)  triangle hanging from the ceiling = below the noise ceiling
      p_pair (n, n)          pairwise tests; pairs='arrows': from a model (dot) to the best model it beats,
                             including all models further that way; exceptions as plain lines.
                             pairs='lines': one line per significant pair.
    style: 'dots' (mean + interval + subjects) | 'bars'. Explain the marks in the caption."""
    X = np.asarray(scores, float)
    n = X.shape[1]
    order = np.argsort(-np.nanmean(X, 0)) if sort else np.arange(n)
    X, names = X[:, order], [names[i] for i in order]
    cols = list(as_colors(colors, range(n)).values()) if not isinstance(colors, dict) else [colors[k] for k in names]
    if not isinstance(colors, dict):
        cols = [cols[i] for i in order]
    m, lo, hi = ST.interval(X, ci)
    x = np.arange(n)
    if ceiling is not None:
        ax.axhspan(*ceiling, color=muted(0.14), lw=0, zorder=0)
        ax.annotate("noise ceiling", (1, ceiling[1]), xycoords=("axes fraction", "data"), xytext=(0, 1),
                    textcoords="offset points", ha="right", va="bottom", fontsize=fs(), color=muted(0.7))
    if style == "bars":
        ax.bar(x, m, 0.66, color=cols, zorder=2)
        ax.vlines(x, lo, hi, color=ink(), lw=0.8, zorder=4)
    else:
        rng = np.random.default_rng(0)
        for i in x:
            if len(X) <= 40:
                ax.scatter(i + rng.uniform(-0.16, 0.16, len(X)), X[:, i], s=4, color=C.lighten(cols[i], 0.4, bg(ax)),
                           lw=0, zorder=2)._sciplot_decor = True       # tints of a labelled series
            ax.plot([i - 0.24, i + 0.24], [m[i], m[i]], color=cols[i], lw=1.0, zorder=5, solid_capstyle="butt")
            ax.plot([i, i], [lo[i], hi[i]], color=cols[i], lw=0.8, zorder=5)
    ax.axhline(0, color=ink(), lw=0.6, zorder=3)
    ax.set_xticks(x, names)
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.6, n - 0.4)
    ax.set_ylabel(ylabel)
    top = max(np.nanmax(X if style == "dots" else hi), ceiling[1] if ceiling is not None else -np.inf)
    ax.set_ylim(min(0, np.nanmin(X if style == "dots" else lo)), top * 1.06)
    ax.figure.canvas.draw()
    bb = ax.get_window_extent()
    per_y = np.diff(ax.get_ylim())[0] / (bb.height / ax.figure.dpi * 72)           # data units per point
    per_x = np.diff(ax.get_xlim())[0] / (bb.width / ax.figure.dpi * 72)

    def tri(i, y, down, fc):
        w, h = 2.0 * per_x, 3.6 * per_y * (-1 if down else 1)
        ax.add_patch(Polygon([(i - w, y), (i + w, y), (i, y + h)], fc=fc, ec=ink(), lw=0.4, zorder=6))
    if p_zero is not None:
        for i, p in enumerate(np.asarray(p_zero)[order]):
            if p < alpha:
                tri(i, 0, False, bg(ax))
    if p_ceiling is not None and ceiling is not None:
        for i, p in enumerate(np.asarray(p_ceiling)[order]):
            if p < alpha:
                tri(i, ceiling[0], True, muted(0.45))
    if p_pair is not None:
        P = np.asarray(p_pair, float)[np.ix_(order, order)]
        beats = (P < alpha) & (m[:, None] > m[None, :])
        rows = []
        if pairs == "arrows":
            for i in x:
                for step in (-1, 1):
                    side = np.arange(i + step, n if step > 0 else -1, step)
                    if not len(side) or not beats[i, side].any():
                        continue
                    k = len(side)                       # longest far tail that is beaten completely
                    while k and beats[i, side[k - 1]]:
                        k -= 1
                    if k < len(side):
                        rows.append((i, side[k], True))
                    rows += [(i, j, False) for j in side[:k] if beats[i, j]]
        else:
            rows = [(i, j, False) for i in x for j in x if beats[i, j]]
        y0 = ax.get_ylim()[1]
        gap = 3.4 * per_y
        ends = []                                       # pack non-overlapping rows on one level
        for i, j, arrow in sorted(rows, key=lambda r: abs(r[0] - r[1])):
            a, b = min(i, j), max(i, j)
            lev = next((q for q, occ in enumerate(ends) if all(b < s - 0.3 or a > e + 0.3 for s, e in occ)), len(ends))
            if lev == len(ends):
                ends.append([])
            ends[lev].append((a, b))
            y = y0 + (lev + 1) * gap
            ax.plot(i, y, "o", ms=1.8, color=ink(), clip_on=False, zorder=6)
            ax.annotate("", (j + (0.0 if arrow else 0), y), xytext=(i, y), annotation_clip=False,
                        arrowprops=dict(arrowstyle="-|>,head_length=0.22,head_width=0.11" if arrow else "-", lw=0.6,
                                        color=ink(), shrinkA=0, shrinkB=0))
            if not arrow:
                ax.plot([j, j], [y - gap * 0.25, y + gap * 0.25], color=ink(), lw=0.6, clip_on=False)
        if ends:
            ylo = ax.get_ylim()[0]
            ax.set_ylim(ylo, y0 + (len(ends) + 1) * gap)
            ax.spines["left"].set_bounds(ylo, y0)
            ax.set_yticks([v for v in ax.get_yticks() if ylo <= v <= y0])
            ax.set_ylim(ylo, y0 + (len(ends) + 1) * gap)
    return m


def rdm_row(axes, rdms, groups=None, group_colors=None, vmin=None, vmax=None, cmap="cmc.batlow", titles=None,
            label="Dissimilarity", rank=False, triangle=None):
    """Several RDMs on one scale with a single colorbar: models beside brain areas, or one RDM through
    time (rdm_movie). rdms: {name: (n, n)}. rank=True shows percentile ranks, which suits comparisons
    across measures with different units; say so in the caption."""
    from .annotate import slim_colorbar
    from .layout import compare
    from .neuro import rdm
    axes = list(np.ravel(axes))
    D = {k: np.array(v, float) for k, v in rdms.items()}
    if rank:
        from scipy.stats import rankdata
        for k, d in D.items():
            iu = np.triu_indices(len(d), 1)
            r = np.zeros_like(d)
            r[iu] = 100 * (rankdata(d[iu]) - 1) / max(len(iu[0]) - 1, 1)
            D[k] = r + r.T
        vmin, vmax, label = 0, 100, "Dissimilarity (percentile)"
    off = np.concatenate([d[np.triu_indices(len(d), 1)] for d in D.values()])
    vmin = np.nanmin(off) if vmin is None else vmin
    vmax = np.nanmax(off) if vmax is None else vmax
    im = None
    for i, (ax, (k, d)) in enumerate(zip(axes, D.items())):
        g = groups if (i == 0 or groups is None) else [(a, b, "") for a, b, _ in groups]
        im = rdm(ax, d, cmap=cmap, vmin=vmin, vmax=vmax, groups=g, group_colors=group_colors, triangle=triangle,
                 label_text="ink", label_fs=fs())
        ax.set_title((titles or {}).get(k, k), pad=7 if groups else 3)
    slim_colorbar(axes[0].figure, im, axes[len(D) - 1], label=label)
    compare(axes[:len(D)])
    return im


def rdm_movie(axes, rdms, times, unit="ms", **kw):
    """The RDM at selected times, one shared scale: filmstrip of a representation unfolding."""
    return rdm_row(axes, {f"{t:g} {unit}": d for t, d in zip(times, rdms)}, **kw)


def classical_mds(D):
    """2-D classical MDS -> (coords (n, 2), share of squared distance structure captured)."""
    D = np.asarray(D, float)
    n = len(D)
    J = np.eye(n) - 1 / n
    w, V = np.linalg.eigh(-0.5 * J @ D ** 2 @ J)
    w, V = w[::-1], V[:, ::-1]
    return V[:, :2] * np.sqrt(np.clip(w[:2], 0, None)), float(w[:2].clip(0).sum() / w.clip(0).sum())


def mds_thumbs(ax, D=None, images=None, categories=None, colors=None, xy=None, size=0.1, border=1.0, quality=True,
               labels=None):
    """MDS map of an RDM with the stimuli themselves as marks, border colour = category.

    D: (n, n) dissimilarities (or give xy). images: list of arrays (H, W[, 3]) or None for dots.
    size: thumbnail width as a fraction of the axes. The corner note states how much of the distance
    structure the two dimensions keep, so readers know what the map cannot show. Do not print
    identifiable faces or licensed photographs without permission: pass placeholder images."""
    q = None
    if xy is None:
        xy, q = classical_mds(D)
    xy = np.asarray(xy, float)
    cats = list(categories) if categories is not None else ["all"] * len(xy)
    cols = as_colors(colors, dict.fromkeys(cats))
    span = max(np.ptp(xy[:, 0]), np.ptp(xy[:, 1])) or 1
    h = size * span * 0.6
    for i, (x, y) in enumerate(xy):
        c = cols[cats[i]]
        if images is None:
            ax.scatter(x, y, s=12, color=c, lw=0, zorder=3)
            continue
        im = np.asarray(images[i])
        ax.imshow(im, extent=(x - h, x + h, y - h, y + h), cmap="gray" if im.ndim == 2 else None, zorder=3 + i * 0.01,
                  interpolation="antialiased", aspect="equal")
        ax.images[-1]._sciplot_decor = True
        ax.add_patch(mpl.patches.Rectangle((x - h, y - h), 2 * h, 2 * h, fc="none", ec=c, lw=border,
                                           zorder=3.005 + i * 0.01))
        if labels:
            ax.annotate(labels[i], (x, y - h), xytext=(0, -1), textcoords="offset points", ha="center", va="top",
                        fontsize=fs(), color=ink())
    mid = (xy.max(0) + xy.min(0)) / 2
    r = span / 2 + h * 1.6
    ax.set(xlim=(mid[0] - r, mid[0] + r), ylim=(mid[1] - r, mid[1] + r))
    ax.set_aspect("equal")
    ax.set_xticks([]), ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    if categories is not None:
        from ._util import key
        key(ax, cols, loc="upper left", marker="s")
    if quality and q is not None:
        ax.text(1, 0, f"2-D keeps {100 * q:.0f}%", transform=ax.transAxes, ha="right", va="bottom", fontsize=fs(),
                color=muted(0.65))
    return xy
