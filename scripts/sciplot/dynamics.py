"""Neural dynamics: flow fields, speed landscapes and 3-D trajectories with honest depth cues."""
from __future__ import annotations

import matplotlib as mpl
import numpy as np

from . import color as C
from ._util import as_colors, bg, fs, ink, muted


def flow_field(ax, f, xlim, ylim, trajectories=None, colors=None, fixed_points=None, support=None, n=17, speed=True,
               cmap="cmc.lapaz_r", radius=None, streamlines=False, labels=("PC 1", "PC 2"), colorbar=True):
    """Flow field of a 2-D system or of fitted latent dynamics, with example trajectories.

    f: function (N, 2) -> (N, 2) velocities. Arrows have equal length (direction); speed is the
    background colour. support: (M, 2) visited states; the field is blanked farther than `radius` from
    them (default 8% of the range), because arrows there are extrapolation.
    fixed_points: [(x, y, 'stable' | 'unstable' | 'saddle')] -> filled / open / half-filled dots."""
    from .annotate import slim_colorbar
    from .neuro import _cm, axis_arrows
    span = max(np.ptp(xlim), np.ptp(ylim))
    radius = radius or 0.08 * span
    tree = None
    if support is not None:
        from scipy.spatial import cKDTree
        tree = cKDTree(np.asarray(support, float))
    far = lambda P: tree.query(P)[0] > radius if tree is not None else np.zeros(len(P), bool)
    if speed:
        g = 160
        X, Y = np.meshgrid(np.linspace(*xlim, g), np.linspace(*ylim, g))
        P = np.c_[X.ravel(), Y.ravel()]
        Z = np.linalg.norm(f(P), axis=1)
        Z[far(P)] = np.nan
        im = ax.imshow(Z.reshape(g, g), extent=(*xlim, *ylim), origin="lower", cmap=_cm(cmap), alpha=0.75,
                       vmin=0, vmax=np.nanpercentile(Z, 98), interpolation="bilinear", rasterized=True, zorder=0)
        if colorbar:
            slim_colorbar(ax.figure, im, ax, label="Speed ‖ẋ‖", ticks=[0, im.get_clim()[1]],
                          format=lambda v, _: f"{v:.2g}", extend="max", extendfrac=0.04)
    X, Y = np.meshgrid(np.linspace(*xlim, n + 2)[1:-1], np.linspace(*ylim, n + 2)[1:-1])
    P = np.c_[X.ravel(), Y.ravel()]
    V = f(P)
    if streamlines:
        U = V.copy()
        U[far(P)] = np.nan
        ax.streamplot(X, Y, U[:, 0].reshape(X.shape), U[:, 1].reshape(X.shape), color=muted(0.6), linewidth=0.5,
                      arrowsize=0.5, density=0.9, zorder=1)
    else:
        k = ~far(P)
        u = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-12)
        ax.quiver(P[k, 0], P[k, 1], u[k, 0], u[k, 1], color=muted(0.65), scale=n * 1.7, width=0.0042, headwidth=3.6,
                  headlength=4, headaxislength=3.6, pivot="mid", zorder=1)
    if trajectories is not None:
        cols = list(as_colors(colors, range(len(trajectories))).values())
        for T, c in zip(trajectories, cols):
            T = np.asarray(T, float)
            ax.plot(T[:, 0], T[:, 1], color=bg(ax), lw=2.2, zorder=2.9, solid_capstyle="round")[0]._sciplot_decor = True
            ax.plot(T[:, 0], T[:, 1], color=c, lw=1.0, zorder=3, solid_capstyle="round")
            ax.plot(*T[0], "o", ms=3, mfc=bg(ax), mec=c, mew=0.8, zorder=4)
            ax.plot(*T[-1], "o", ms=3, color=c, mec="none", zorder=4)
    for x, y, kind in fixed_points or []:
        st = {"stable": dict(mfc=ink()), "unstable": dict(mfc=bg(ax)),
              "saddle": dict(mfc=ink(), fillstyle="left", markerfacecoloralt=bg(ax))}[kind]
        ax.plot(x, y, "o", ms=5, mec=ink(), mew=0.8, zorder=6, **st)
    ax.set(xlim=xlim, ylim=ylim)
    ax.set_aspect("equal")
    ax.set_xticks([]), ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    if labels:
        axis_arrows(ax, *labels)
    return ax


def speed_landscape(ax, f, xlim, ylim, trajectory=None, color="#C8553D", n=70, cmap="cmc.lapaz_r", elev=38, azim=-60,
                    log=True, labels=("PC 1", "PC 2")):
    """3-D view of the speed of a 2-D flow (cf. Nair et al. 2023): valleys are slow regions such as
    attractors and saddles. The height is speed, labelled as such: it is not an energy, which exists
    only for gradient systems. ax needs projection='3d'. Show the 2-D flow field next to it."""
    from .neuro import _cm
    X, Y = np.meshgrid(np.linspace(*xlim, n), np.linspace(*ylim, n))
    h = lambda P: np.linalg.norm(f(P), axis=1)
    Z = h(np.c_[X.ravel(), Y.ravel()])
    eps = np.percentile(Z, 5) * 0.3 + 1e-9
    g = (lambda v: np.log10(v + eps)) if log else (lambda v: v)
    Z = g(Z).reshape(n, n)
    ls = mpl.colors.LightSource(315, 55)
    rgb = ls.shade(Z, cmap=_cm(cmap), blend_mode="soft", vert_exag=0.6)
    ax.plot_surface(X, Y, Z, facecolors=rgb, rstride=1, cstride=1, linewidth=0, antialiased=False, shade=False,
                    rasterized=True)
    if trajectory is not None:
        T = np.asarray(trajectory, float)
        z = g(h(T)) + 0.03 * np.ptp(Z)
        ax.plot(T[:, 0], T[:, 1], z, color=color, lw=1.0, zorder=10)
        ax.plot(*T[-1], z[-1], "o", ms=3, color=color, zorder=11)
    _clean3d(ax, elev, azim)
    ax.set_box_aspect((1, 1, 0.55), zoom=1.15)
    ax.text2D(0.02, 0.88, "height = " + ("log speed" if log else "speed"), transform=ax.transAxes, fontsize=fs(),
              color=ink())
    ax.set_xlabel(labels[0], labelpad=-14, fontsize=fs()), ax.set_ylabel(labels[1], labelpad=-14, fontsize=fs())
    return ax


def _clean3d(ax, elev, azim):
    ax.set_proj_type("ortho")
    ax.view_init(elev=elev, azim=azim)
    for a in (ax.xaxis, ax.yaxis, ax.zaxis):
        a.set_pane_color((1, 1, 1, 0))
        a.line.set_color(muted(0.35)), a.line.set_linewidth(0.5)
    ax.grid(False)
    ax.set_xticks([]), ax.set_yticks([]), ax.set_zticks([])


def trajectories_3d(ax, trajs, colors=None, labels=None, events=None, elev=22, azim=-55, shadow=True, lw=1.1,
                    axes=("PC 1", "PC 2", "PC 3")):
    """Condition-mean trajectories in three dimensions with redundant depth cues: orthographic view,
    far segments paler, and a grey floor shadow giving the position in the first two dimensions.

    trajs: {name: (T, 3)}. events: {label: time index} marked on every curve. Label how much variance
    the three axes hold; if the message is visible in 2-D, use 2-D."""
    from mpl_toolkits.mplot3d.art3d import Line3DCollection
    cols = as_colors(colors, trajs)
    A = np.concatenate([np.asarray(v, float) for v in trajs.values()])
    lo, hi = A.min(0), A.max(0)
    pad = 0.08 * (hi - lo).max()
    floor = lo[2] - pad * 2.5
    e, z = np.radians(elev), np.radians(azim)
    view = np.array([np.cos(e) * np.cos(z), np.cos(e) * np.sin(z), np.sin(e)])
    dep = A @ view
    dlo, dhi = dep.min(), dep.max()
    face = bg(ax)
    for k, X in trajs.items():
        X = np.asarray(X, float)
        if shadow:
            ax.plot(X[:, 0], X[:, 1], np.full(len(X), floor), color=muted(0.14), lw=0.8, zorder=1)
        seg = np.stack([X[:-1], X[1:]], 1)
        near = ((seg.mean(1) @ view) - dlo) / (dhi - dlo + 1e-12)
        c = [C.mix(cols[k], face, 0.55 * (1 - q)) for q in near]
        ax.add_collection3d(Line3DCollection(seg, colors=c, linewidths=lw * (0.75 + 0.35 * near), capstyle="round"))
        ax.plot(*X[0], "o", ms=3, mfc=face, mec=cols[k], mew=0.8, zorder=6)
        ax.plot(*X[-1], "o", ms=3, color=cols[k], mec="none", zorder=6)
        for i in (events or {}).values():
            ax.plot(*X[i], "D", ms=2.4, color=ink(), mec=face, mew=0.3, zorder=7)
    ax.set(xlim=(lo[0] - pad, hi[0] + pad), ylim=(lo[1] - pad, hi[1] + pad), zlim=(floor, hi[2] + pad))
    _clean3d(ax, elev, azim)
    ax.set_box_aspect((1, 1, 0.85), zoom=1.1)
    ax.set_xlabel(axes[0], labelpad=-14, fontsize=fs()), ax.set_ylabel(axes[1], labelpad=-14, fontsize=fs())
    ax.set_zlabel(axes[2], labelpad=-14, fontsize=fs())
    if len(trajs) > 1:
        from ._util import key
        key(ax, cols, labels, loc="upper left")
    return ax
