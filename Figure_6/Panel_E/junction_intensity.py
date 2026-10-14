import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib import pyplot as plt
from matplotlib import ticker
from scipy import stats


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "publication_figures"

COLORS = {
    "Before": "#4A4A4A",
    "VE-cadherin": "#007C89",
    "N-cadherin": "#D55E00",
}

JUNCTION_HALF_WIDTH_UM = 1.0
FLANK_MIN_ABS_UM = 3.5


def sem(values: np.ndarray) -> float:
    return float(np.std(values, ddof=1) / np.sqrt(len(values)))


def mean_ci(values: np.ndarray, confidence: float = 0.95) -> tuple[float, float, float]:
    values = np.asarray(values, dtype=float)
    mean = float(np.mean(values))
    if len(values) < 2:
        return mean, mean, mean
    se = sem(values)
    tcrit = stats.t.ppf((1 + confidence) / 2, len(values) - 1)
    return mean, mean - tcrit * se, mean + tcrit * se


def format_p(p_value: float) -> str:
    if p_value < 0.0001:
        return "P < 0.0001"
    return f"P = {p_value:.4f}".rstrip("0").rstrip(".")


def paired_test(before: np.ndarray, after: np.ndarray) -> tuple[str, float]:
    delta = after - before
    shapiro_p = stats.shapiro(delta).pvalue if len(delta) >= 3 else 1.0
    if shapiro_p >= 0.05:
        return "paired t-test", float(stats.ttest_rel(after, before).pvalue)
    return "Wilcoxon signed-rank", float(stats.wilcoxon(after, before).pvalue)


def independent_test(group_a: np.ndarray, group_b: np.ndarray) -> tuple[str, float]:
    if len(group_a) >= 3 and len(group_b) >= 3:
        normal = stats.shapiro(group_a).pvalue >= 0.05 and stats.shapiro(group_b).pvalue >= 0.05
    else:
        normal = True
    if normal:
        return "Welch t-test", float(stats.ttest_ind(group_a, group_b, equal_var=False).pvalue)
    return "Mann-Whitney U", float(stats.mannwhitneyu(group_a, group_b, alternative="two-sided").pvalue)


def load_profiles(label: str, path: Path) -> dict:
    df = pd.read_csv(path, sep="\t")
    before_cols = [c for c in df.columns if c.startswith("Before_")]
    after_cols = [c for c in df.columns if c.startswith("After_")]
    if len(before_cols) != len(after_cols):
        raise ValueError(f"{path.name}: Before and After column counts do not match")

    distances = df["Distance_um"].to_numpy(float)
    before = df[before_cols].to_numpy(float)
    after = df[after_cols].to_numpy(float)
    reps = [c.replace("Before_", "") for c in before_cols]

    junction_mask = np.abs(distances) <= JUNCTION_HALF_WIDTH_UM
    flank_mask = np.abs(distances) >= FLANK_MIN_ABS_UM

    central_before = before[junction_mask, :].mean(axis=0)
    central_after = after[junction_mask, :].mean(axis=0)
    flank_before = before[flank_mask, :].mean(axis=0)
    flank_after = after[flank_mask, :].mean(axis=0)

    return {
        "label": label,
        "path": path,
        "distances": distances,
        "before": before,
        "after": after,
        "reps": reps,
        "central_before": central_before,
        "central_after": central_after,
        "flank_before": flank_before,
        "flank_after": flank_after,
        "delta": central_after - central_before,
        "pct_change": (central_after - central_before) / central_before * 100,
        "enrichment_ratio_before": central_before / flank_before,
        "enrichment_ratio_after": central_after / flank_after,
    }


def style_axis(ax, ylabel: str | None = None, xlabel: str | None = None) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_linewidth(0.7)
    ax.spines["bottom"].set_linewidth(0.7)
    ax.tick_params(width=0.7, length=3, labelsize=7)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=8)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=8)


def draw_ci_profile(ax, data: dict, ylim: tuple[float, float]) -> None:
    x = data["distances"]
    before = data["before"]
    after = data["after"]
    after_color = COLORS[data["label"]]

    ax.axvspan(-JUNCTION_HALF_WIDTH_UM, JUNCTION_HALF_WIDTH_UM, color="#E6E6E6", alpha=0.55, lw=0)
    ax.axvline(0, color="#777777", lw=0.6, ls=(0, (2, 2)))

    for idx in range(before.shape[1]):
        ax.plot(x, before[:, idx], color=COLORS["Before"], alpha=0.13, lw=0.45)
        ax.plot(x, after[:, idx], color=after_color, alpha=0.13, lw=0.45)

    for matrix, label, color in (
        (before, "Before", COLORS["Before"]),
        (after, "After", after_color),
    ):
        mean = matrix.mean(axis=1)
        ci_low = []
        ci_high = []
        for row in matrix:
            _, low, high = mean_ci(row)
            ci_low.append(low)
            ci_high.append(high)
        ax.fill_between(x, ci_low, ci_high, color=color, alpha=0.18, lw=0)
        ax.plot(x, mean, color=color, lw=1.55, label=label)

    ax.set_title(data["label"], fontsize=9, pad=4)
    ax.set_xlim(-5, 5)
    ax.set_ylim(*ylim)
    ax.xaxis.set_major_locator(ticker.MultipleLocator(2.5))
    ax.yaxis.set_major_locator(ticker.MaxNLocator(5))
    style_axis(ax, "Raw intensity (a.u.)", "Distance from junction center (um)")
    ax.legend(frameon=False, fontsize=7, handlelength=1.5, loc="upper right")


def draw_paired(ax, data: dict, ylim: tuple[float, float]) -> None:
    before = data["central_before"]
    after = data["central_after"]
    color = COLORS[data["label"]]
    test_name, p_value = paired_test(before, after)

    rng = np.random.default_rng(3)
    x_before = np.full_like(before, 0, dtype=float) + rng.normal(0, 0.018, len(before))
    x_after = np.full_like(after, 1, dtype=float) + rng.normal(0, 0.018, len(after))

    for xb, xa, yb, ya in zip(x_before, x_after, before, after):
        ax.plot([xb, xa], [yb, ya], color="#9A9A9A", lw=0.55, alpha=0.75, zorder=1)

    ax.scatter(x_before, before, s=18, color="white", edgecolor=COLORS["Before"], lw=0.8, zorder=3)
    ax.scatter(x_after, after, s=18, color=color, edgecolor=color, lw=0.8, zorder=3)

    for x_pos, values, line_color in ((0, before, COLORS["Before"]), (1, after, color)):
        mean, low, high = mean_ci(values)
        ax.errorbar(
            x_pos,
            mean,
            yerr=[[mean - low], [high - mean]],
            fmt="_",
            color=line_color,
            ms=14,
            lw=1.0,
            capsize=3,
            zorder=4,
        )

    ax.set_title(data["label"], fontsize=9, pad=4)
    ax.set_xlim(-0.45, 1.45)
    ax.set_ylim(*ylim)
    ax.set_xticks([0, 1], ["Before", "After"], fontsize=7)
    ax.text(
        0.5,
        0.97,
        f"{format_p(p_value)}\n{test_name}",
        ha="center",
        va="top",
        transform=ax.transAxes,
        fontsize=6.5,
    )
    style_axis(ax, f"Mean intensity within +/-{JUNCTION_HALF_WIDTH_UM:g} um (a.u.)")


def draw_response(ax, datasets: list[dict], metric_key: str, ylabel: str) -> None:
    values = [datasets[0][metric_key], datasets[1][metric_key]]
    labels = [d["label"] for d in datasets]
    test_name, p_value = independent_test(values[0], values[1])
    rng = np.random.default_rng(5)

    ax.axhline(0, color="#777777", lw=0.65, ls=(0, (2, 2)))
    for idx, (vals, label) in enumerate(zip(values, labels)):
        x = np.full_like(vals, idx, dtype=float) + rng.normal(0, 0.04, len(vals))
        ax.scatter(x, vals, s=20, color=COLORS[label], edgecolor="white", lw=0.45, zorder=3)
        mean, low, high = mean_ci(vals)
        ax.errorbar(
            idx,
            mean,
            yerr=[[mean - low], [high - mean]],
            fmt="_",
            color="black",
            ms=16,
            lw=1.0,
            capsize=3,
            zorder=4,
        )

    y_all = np.concatenate(values)
    ypad = (y_all.max() - y_all.min()) * 0.18
    ax.set_ylim(y_all.min() - ypad, y_all.max() + ypad)
    ax.set_xlim(-0.5, 1.5)
    ax.set_xticks([0, 1], labels, fontsize=7)
    ax.text(
        0.5,
        0.97,
        f"{format_p(p_value)}\n{test_name}",
        ha="center",
        va="top",
        transform=ax.transAxes,
        fontsize=6.5,
    )
    style_axis(ax, ylabel)


def draw_delta_profile(ax, data: dict, ylim: tuple[float, float]) -> None:
    x = data["distances"]
    delta_matrix = data["after"] - data["before"]
    color = COLORS[data["label"]]

    ax.axhline(0, color="#777777", lw=0.65, ls=(0, (2, 2)))
    ax.axvspan(-JUNCTION_HALF_WIDTH_UM, JUNCTION_HALF_WIDTH_UM, color="#E6E6E6", alpha=0.55, lw=0)
    ax.axvline(0, color="#777777", lw=0.6, ls=(0, (2, 2)))

    for idx in range(delta_matrix.shape[1]):
        ax.plot(x, delta_matrix[:, idx], color=color, alpha=0.12, lw=0.45)

    mean = delta_matrix.mean(axis=1)
    ci_low = []
    ci_high = []
    for row in delta_matrix:
        _, low, high = mean_ci(row)
        ci_low.append(low)
        ci_high.append(high)
    ax.fill_between(x, ci_low, ci_high, color=color, alpha=0.18, lw=0)
    ax.plot(x, mean, color=color, lw=1.55)

    ax.set_title(data["label"], fontsize=9, pad=4)
    ax.set_xlim(-5, 5)
    ax.set_ylim(*ylim)
    ax.xaxis.set_major_locator(ticker.MultipleLocator(2.5))
    ax.yaxis.set_major_locator(ticker.MaxNLocator(5))
    style_axis(ax, "After - Before intensity (a.u.)", "Distance from junction center (um)")


def save_figure(fig: plt.Figure, stem: str) -> None:
    OUT.mkdir(exist_ok=True)
    for suffix, kwargs in (
        ("pdf", {"bbox_inches": "tight"}),
        ("svg", {"bbox_inches": "tight"}),
        ("png", {"dpi": 600, "bbox_inches": "tight"}),
    ):
        try:
            fig.savefig(OUT / f"{stem}.{suffix}", **kwargs)
        except PermissionError:
            print(f"Skipped locked file: {OUT / f'{stem}.{suffix}'}")


def export_tables(datasets: list[dict]) -> None:
    OUT.mkdir(exist_ok=True)
    rows = []
    stats_rows = []
    for data in datasets:
        before = data["central_before"]
        after = data["central_after"]
        test_name, p_value = paired_test(before, after)
        stats_rows.append(
            {
                "comparison": f"{data['label']} After vs Before",
                "n_paired_roi": len(before),
                "metric": f"mean raw intensity within +/-{JUNCTION_HALF_WIDTH_UM:g} um",
                "test": test_name,
                "p_value": p_value,
                "before_mean": np.mean(before),
                "before_sem": sem(before),
                "after_mean": np.mean(after),
                "after_sem": sem(after),
                "delta_mean": np.mean(data["delta"]),
                "delta_sem": sem(data["delta"]),
                "pct_change_mean": np.mean(data["pct_change"]),
                "pct_change_sem": sem(data["pct_change"]),
            }
        )
        for rep, b, a, fb, fa, pct, delta, rb, ra in zip(
            data["reps"],
            before,
            after,
            data["flank_before"],
            data["flank_after"],
            data["pct_change"],
            data["delta"],
            data["enrichment_ratio_before"],
            data["enrichment_ratio_after"],
        ):
            rows.append(
                {
                    "cadherin": data["label"],
                    "roi": rep,
                    "central_before_raw": b,
                    "central_after_raw": a,
                    "central_delta_after_minus_before": delta,
                    "central_pct_change": pct,
                    "flank_before_raw": fb,
                    "flank_after_raw": fa,
                    "enrichment_ratio_before": rb,
                    "enrichment_ratio_after": ra,
                }
            )

    test_name, p_value = independent_test(datasets[0]["delta"], datasets[1]["delta"])
    stats_rows.append(
        {
            "comparison": f"{datasets[0]['label']} delta vs {datasets[1]['label']} delta",
            "n_paired_roi": f"{len(datasets[0]['delta'])} vs {len(datasets[1]['delta'])}",
            "metric": f"After - Before within +/-{JUNCTION_HALF_WIDTH_UM:g} um",
            "test": test_name,
            "p_value": p_value,
            "before_mean": np.nan,
            "before_sem": np.nan,
            "after_mean": np.nan,
            "after_sem": np.nan,
            "delta_mean": np.nan,
            "delta_sem": np.nan,
            "pct_change_mean": np.nan,
            "pct_change_sem": np.nan,
        }
    )
    test_name, p_value = independent_test(datasets[0]["pct_change"], datasets[1]["pct_change"])
    stats_rows.append(
        {
            "comparison": f"{datasets[0]['label']} percent change vs {datasets[1]['label']} percent change",
            "n_paired_roi": f"{len(datasets[0]['pct_change'])} vs {len(datasets[1]['pct_change'])}",
            "metric": f"Percent change of mean raw intensity within +/-{JUNCTION_HALF_WIDTH_UM:g} um",
            "test": test_name,
            "p_value": p_value,
            "before_mean": np.nan,
            "before_sem": np.nan,
            "after_mean": np.nan,
            "after_sem": np.nan,
            "delta_mean": np.nan,
            "delta_sem": np.nan,
            "pct_change_mean": np.nan,
            "pct_change_sem": np.nan,
        }
    )

    pd.DataFrame(rows).to_csv(OUT / "junction_intensity_roi_metrics.csv", index=False)
    pd.DataFrame(stats_rows).to_csv(OUT / "junction_intensity_statistics.csv", index=False)


def main(argv=None) -> None:
    global OUT
    parser = argparse.ArgumentParser(description="Analyze paired, junction-centred line-scan profiles.")
    parser.add_argument("--ve-profiles", type=Path, required=True)
    parser.add_argument("--n-profiles", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    args = parser.parse_args(argv)
    for path in (args.ve_profiles, args.n_profiles):
        if not path.is_file():
            parser.error(f"Input file does not exist: {path}")
    OUT = args.output_dir.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    files = {"VE-cadherin": args.ve_profiles, "N-cadherin": args.n_profiles}
    plt.rcParams.update(
        {
            "font.family": "Arial",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "axes.linewidth": 0.7,
            "xtick.major.width": 0.7,
            "ytick.major.width": 0.7,
        }
    )

    datasets = [load_profiles(label, path) for label, path in files.items()]

    profile_max = max(np.max(d["before"]) for d in datasets)
    profile_max = max(profile_max, max(np.max(d["after"]) for d in datasets))
    profile_ylim = (0, profile_max * 1.08)

    central_values = np.concatenate(
        [d["central_before"] for d in datasets] + [d["central_after"] for d in datasets]
    )
    central_ylim = (0, central_values.max() * 1.18)

    fig = plt.figure(figsize=(7.05, 4.7))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.03, 1], wspace=0.7, hspace=0.62)
    draw_ci_profile(fig.add_subplot(gs[0, 0]), datasets[0], profile_ylim)
    draw_ci_profile(fig.add_subplot(gs[0, 1]), datasets[1], profile_ylim)
    draw_response(
        fig.add_subplot(gs[0, 2]),
        datasets,
        "delta",
        f"After - Before intensity\nwithin +/-{JUNCTION_HALF_WIDTH_UM:g} um (a.u.)",
    )
    draw_paired(fig.add_subplot(gs[1, 0]), datasets[0], central_ylim)
    draw_paired(fig.add_subplot(gs[1, 1]), datasets[1], central_ylim)
    draw_response(
        fig.add_subplot(gs[1, 2]),
        datasets,
        "pct_change",
        f"Percent change\nwithin +/-{JUNCTION_HALF_WIDTH_UM:g} um (%)",
    )
    fig.text(0.015, 0.98, "A", fontsize=10, weight="bold", va="top")
    fig.text(0.675, 0.98, "B", fontsize=10, weight="bold", va="top")
    fig.text(0.015, 0.49, "C", fontsize=10, weight="bold", va="top")
    fig.text(0.675, 0.49, "D", fontsize=10, weight="bold", va="top")
    save_figure(fig, "figure6DE_junction_intensity_main")
    plt.close(fig)

    delta_min = min(np.min(d["after"] - d["before"]) for d in datasets)
    delta_max = max(np.max(d["after"] - d["before"]) for d in datasets)
    ypad = (delta_max - delta_min) * 0.08
    delta_ylim = (delta_min - ypad, delta_max + ypad)

    fig, axes = plt.subplots(1, 2, figsize=(4.7, 2.15), sharey=True)
    for ax, data in zip(axes, datasets):
        draw_delta_profile(ax, data, delta_ylim)
    save_figure(fig, "figure6DE_delta_profiles_supplement")
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(5.4, 4.35), sharex="col")
    draw_ci_profile(axes[0, 0], datasets[0], profile_ylim)
    draw_ci_profile(axes[0, 1], datasets[1], profile_ylim)
    draw_delta_profile(axes[1, 0], datasets[0], delta_ylim)
    draw_delta_profile(axes[1, 1], datasets[1], delta_ylim)
    axes[0, 0].set_xlabel("")
    axes[0, 1].set_xlabel("")
    fig.text(0.015, 0.985, "A", fontsize=10, weight="bold", va="top")
    fig.text(0.015, 0.50, "B", fontsize=10, weight="bold", va="top")
    fig.subplots_adjust(wspace=0.42, hspace=0.45)
    save_figure(fig, "figure6DE_profiles_and_delta_combined")
    plt.close(fig)

    export_tables(datasets)


if __name__ == "__main__":
    main()
