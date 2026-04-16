#!/usr/bin/env python3
"""
CORSIKA shower 粒子纵向发展 2D 可视化。
读取 CorsikaPlotter 生成的 ROOT 文件，为每个 shower 绘制纵向发展图。

- x 轴: 水平位置 (m)
- y 轴: 观测层高度 (km)，向下为正（地面在上，高空在下）
- 箭头: 动量方向 (归一化)
- 颜色: 粒子种类

用法:
  python shower_draw.py <root_file> [--shower N] [--output-dir dir]
"""

import argparse
from pathlib import Path

import numpy as np
import uproot
from particle import Particle
import matplotlib
import matplotlib.gridspec as gridspec

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

# CORSIKA particle ID → PDG ID mapping
CORSIKA_TO_PDG = {
    1: 22, 2: -11, 3: 11,          # gamma, e+, e-
    5: -13, 6: 13,                  # mu+, mu-
    7: 111, 8: 211, 9: -211,        # pi0, pi+, pi-
    10: 130, 11: 321, 12: -321,     # K_L0, K+, K-
    13: 310,                        # K_S0
    14: 2212, 15: 2112,             # p, n
    25: 3112,                       # Sigma-
}


def corsika_id_to_name(cid):
    """Convert CORSIKA particle ID to human-readable name."""
    cid = int(cid)
    if cid in CORSIKA_TO_PDG:
        return Particle.from_pdgid(CORSIKA_TO_PDG[cid]).name
    # Nuclear fragment encoding: Z * 100 + A  (e.g. 5626 = Fe-56)
    if cid > 100:
        z, a = divmod(cid, 100)
        # PDG nuclear encoding: ±10 L ZZZ AAA I  (L=0, I=0 for ground state)
        pdg_nucleus = 10_000_000_000 + z * 10_000 + a * 10
        try:
            return Particle.from_pdgid(pdg_nucleus).name
        except Exception:
            return f"Z={z} A={a}"
    return f"ID={cid}"


def compute_level_ratios(particles):
    """Compute particle-type ratios per observation level.

    Returns:
        list of (altitude_km, [(particle_name, ratio_percent), ...])
        sorted by altitude descending, ratios sorted by count descending.
    """
    z_cm = particles["z"]
    ids = particles["id"]
    unique_z = np.unique(z_cm)

    results = []
    for h_cm in unique_z:
        mask = z_cm == h_cm
        level_ids = ids[mask]
        total = len(level_ids)
        if total == 0:
            continue

        unique_ids, counts = np.unique(level_ids, return_counts=True)
        ratios = []
        for cid, cnt in sorted(zip(unique_ids, counts), key=lambda x: -x[1]):
            name = corsika_id_to_name(cid)
            ratios.append((name, cnt / total * 100))
        results.append((h_cm / 1e5, ratios))  # cm -> km

    # Sort by altitude descending
    results.sort(key=lambda x: -x[0])
    return results


def load_showers(root_path):
    """从 ROOT 文件读取所有 shower 的事件和粒子数据。

    Returns:
        list of (shower_info: dict, particles: dict[str, np.ndarray])
    """
    f = uproot.open(root_path)
    events = f["Event"].arrays(library="np")
    n_showers = len(events["Eprim"])

    has_obs_info = "NObsLevel" in events

    showers = []
    for i in range(n_showers):
        if has_obs_info:
            n_obs = int(events["NObsLevel"][i])
            obs_heights = np.array(events["ObsHeight"][i][:n_obs])
        else:
            n_obs = 1
            obs_heights = np.array([0.0])

        # 收集所有观测层的粒子
        parts = {k: [] for k in ("x", "y", "z", "px", "py", "pz", "ek", "id")}

        for level_idx in range(n_obs):
            level_num = level_idx + 1
            cycle = i + 1
            key = f"data_{level_num};{cycle}"
            try:
                data = f[key].arrays(library="np")
            except KeyError:
                continue

            n_part = len(data["id"])
            parts["x"].append(data["x"])
            parts["y"].append(data["y"])
            parts["z"].append(np.full(n_part, obs_heights[level_idx]))
            parts["px"].append(data["px"])
            parts["py"].append(data["py"])
            parts["pz"].append(data["pz"])
            parts["ek"].append(data["ek"])
            parts["id"].append(data["id"])

        if not parts["x"]:
            showers.append(
                (
                    {
                        "index": i,
                        "Eprim": events["Eprim"][i],
                        "Theta": events["Theta"][i],
                        "Phi": events["Phi"][i],
                        "Ntot": events["Ntot"][i],
                    },
                    None,
                )
            )
            continue

        particles = {k: np.concatenate(v) for k, v in parts.items()}

        shower_info = {
            "index": i,
            "Eprim": events["Eprim"][i],
            "Theta": events["Theta"][i],
            "Phi": events["Phi"][i],
            "Xmax": events["Xmax"][i],
            "Ntot": events["Ntot"][i],
            "ObsHeight": obs_heights,
            "Zfirst": events["Zfirst"][i],
        }
        showers.append((shower_info, particles))

    return showers


def draw_shower(shower_info, particles, output_path=None):
    """绘制单个 shower 的纵向发展图 (x vs 高度) + 粒子组成表格。"""
    level_ratios = compute_level_ratios(particles)
    n_levels = len(level_ratios)

    # 上方散点图 + 下方表格
    fig = plt.figure(figsize=(12, 12))
    gs = gridspec.GridSpec(
        2, 1, height_ratios=[3, 1], hspace=0.03
    )
    ax = fig.add_subplot(gs[0])
    ax_table = fig.add_subplot(gs[1])

    x = particles["x"] / 100.0  # cm -> m
    z = particles["z"] / 1.0e5  # cm -> km
    ek = particles["ek"]
    ids = particles["id"]
    px = particles["px"]
    pz = -particles["pz"]  # CORSIKA pz>0 为向下，取负使箭头在图中朝下

    # ---- 散点图: 按粒子种类着色 ----
    unique_ids = np.unique(ids)
    cmap = plt.get_cmap("tab10", len(unique_ids))
    id_to_idx = {int(uid): i for i, uid in enumerate(unique_ids)}
    color_idx = np.array([id_to_idx[int(cid)] for cid in ids])

    sc = ax.scatter(x, z, c=color_idx, cmap=cmap, s=8, alpha=0.7, edgecolors="none")

    # 图例: 粒子种类 → 颜色
    legend_handles = [
        mpatches.Patch(color=cmap(id_to_idx[int(uid)]), label=corsika_id_to_name(uid))
        for uid in unique_ids
    ]
    ax.legend(handles=legend_handles, loc="upper right", fontsize=7, title="Particle type")

    # ---- 动量方向箭头 ----
    # 按 x(m) / y(km) 各自轴范围分别缩放，保证箭头在屏幕上可见
    p_mag = np.sqrt(px**2 + pz**2)
    p_mag = np.where(p_mag == 0, 1.0, p_mag)
    x_span = x.max() - x.min() or 1.0
    z_span = z.max() - z.min() or 1.0
    arrow_frac = 0.03

    # 随机采样，限制约 200 个箭头
    rng = np.random.default_rng(42)
    n = len(x)
    n_arrows = min(200, n)
    idx_sub = rng.choice(n, size=n_arrows, replace=False)
    idx_sub.sort()

    # 每个箭头用对应粒子种类的颜色
    sub_colors = [cmap(id_to_idx[int(ids[i])]) for i in idx_sub]

    ax.quiver(
        x[idx_sub], z[idx_sub],
        (px / p_mag * arrow_frac * x_span)[idx_sub],
        (pz / p_mag * arrow_frac * z_span)[idx_sub],
        angles="xy", scale_units="xy", scale=1,
        alpha=0.35, color=sub_colors, width=0.003, headwidth=3,
        zorder=5,
    )

    # 首次作用高度标记
    zfirst_km = shower_info["Zfirst"] / 1e5
    ax.scatter(
        0, zfirst_km, marker="*", c="red", s=200, zorder=10,
        label=f"First interaction: {zfirst_km:.1f} km",
    )

    ax.set_xlabel("X (m)")
    ax.set_ylabel("Altitude (km)")
    ax.xaxis.tick_top()
    ax.xaxis.set_label_position("top")
    ax.set_title(
        f"Shower {shower_info['index']}: "
        f"Eprim={shower_info['Eprim']:.0f} GeV, "
        f"Theta={shower_info['Theta']:.2f} rad, "
        f"Nparticles={len(ek)}"
    )

    # ---- 下方表格: 每层粒子种类占比 ----
    ax_table.axis("off")

    # 收集所有出现过的粒子种类 (保持出现顺序)
    all_particles = []
    seen = set()
    for _, ratios in level_ratios:
        for name, _ in ratios:
            if name not in seen:
                all_particles.append(name)
                seen.add(name)

    col_labels = ["Alt (km)"] + all_particles
    cell_text = []
    for alt_km, ratios in level_ratios:
        row = [f"{alt_km:.0f}"]
        ratio_map = {name: ratio for name, ratio in ratios}
        for name in all_particles:
            r = ratio_map.get(name, 0.0)
            row.append(f"{r:.1f}%" if r > 0 else "-")
        cell_text.append(row)

    table = ax_table.table(
        cellText=cell_text,
        colLabels=col_labels,
        loc="center",
        cellLoc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(7)
    table.scale(1.0, 1.3)

    # 表头样式
    for j in range(len(col_labels)):
        cell = table[0, j]
        cell.set_facecolor("#4472C4")
        cell.set_text_props(color="white", fontweight="bold")

    if output_path:
        plt.savefig(output_path, dpi=150, bbox_inches="tight")
        print(f"  saved: {output_path}")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(
        description="CORSIKA shower longitudinal development visualization"
    )
    parser.add_argument("input", help="ROOT file path")
    parser.add_argument(
        "--shower", type=int, default=None,
        help="Shower index (0-based). Default: plot all showers",
    )
    parser.add_argument(
        "--output-dir", default=None,
        help="Output directory for PNG files (default: save to input file directory)",
    )
    args = parser.parse_args()

    showers = load_showers(args.input)
    print(f"Loaded {len(showers)} showers from {args.input}")

    if args.output_dir:
        out_dir = Path(args.output_dir)
    else:
        out_dir = Path(args.input).parent
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.shower is not None:
        indices = [args.shower]
    else:
        indices = list(range(len(showers)))

    for idx in indices:
        if idx >= len(showers):
            print(f"Warning: shower {idx} not found (only {len(showers)} showers)")
            continue

        info, particles = showers[idx]
        if particles is None or len(particles["ek"]) == 0:
            print(f"Shower {idx}: no particles, skipping")
            continue

        print(
            f"Shower {idx}: {len(particles['ek'])} particles, "
            f"Eprim={info['Eprim']:.0f} GeV"
        )

        out_path = str(out_dir / f"shower_{idx:03d}.png")
        draw_shower(info, particles, output_path=out_path)


if __name__ == "__main__":
    main()
