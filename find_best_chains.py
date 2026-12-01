import argparse
import csv
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import spearmanr

from chain_finder.chip import all_chains, calibration, load_backend
from chain_finder.circuits import bare_qubit_circuit, drawable_circuit, memory_circuit
from chain_finder.estimate import chain_estimate
from chain_finder.layout import COORDS_127
from chain_finder.simulate import bare_error, build_simulator, logical_error, run

OUT = Path(__file__).parent / "results"
OUT.mkdir(exist_ok=True)

BLUE, ORANGE, GREEN, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
GREY, LIGHT = "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": LIGHT, "legend.frameon": False,
    "figure.dpi": 130, "savefig.bbox": "tight",
})


def sweep(backend, sim, chains, shots, seed, batch=40):
    out = {}
    for start in range(0, len(chains), batch):
        part = chains[start:start + batch]
        circs = [memory_circuit(backend, ch, bit) for ch in part for bit in (0, 1)]
        res = run(sim, circs, shots, seed + start)
        for i, ch in enumerate(part):
            e0 = logical_error(res.get_counts(2 * i), 0)
            e1 = logical_error(res.get_counts(2 * i + 1), 1)
            out[ch] = (e0, e1, (e0 + e1) / 2)
        print(f"  {min(start + batch, len(chains))}/{len(chains)} chains done")
    return out


def bare_sweep(backend, sim, shots, seed):
    circs = [bare_qubit_circuit(backend, q, bit) for q in range(backend.num_qubits) for bit in (0, 1)]
    res = run(sim, circs, shots, seed)
    out = {}
    for q in range(backend.num_qubits):
        e0 = bare_error(res.get_counts(2 * q), 0)
        e1 = bare_error(res.get_counts(2 * q + 1), 1)
        out[q] = (e0 + e1) / 2
    return out


def chip_map(backend, ranked, path):
    best = ranked[0][0]
    worst = ranked[-1][0]
    top10 = {q for ch, _ in ranked[:10] for q in ch}
    best_links = {frozenset(p) for p in zip(best, best[1:])}
    worst_links = {frozenset(p) for p in zip(worst, worst[1:])}

    fig, ax = plt.subplots(figsize=(11, 8.5))
    ax.grid(False)
    ax.axis("off")
    pos = {q: (c, -r) for q, (r, c) in enumerate(COORDS_127)}

    for a, b in {frozenset(e) for e in backend.coupling_map.get_edges()}:
        e = frozenset((a, b))
        col, w = ("#c8c8c8", 3)
        if e in best_links:
            col, w = GREEN, 6
        elif e in worst_links:
            col, w = ORANGE, 6
        ax.plot([pos[a][0], pos[b][0]], [pos[a][1], pos[b][1]], color=col, lw=w, zorder=1)

    for q, (x, y) in pos.items():
        if q in best:
            col = GREEN
        elif q in worst:
            col = ORANGE
        elif q in top10:
            col = "#9fd8c9"
        else:
            col = "#d0d0d0"
        ax.scatter(x, y, s=330, color=col, zorder=2)
        ax.text(x, y, str(q), ha="center", va="center", fontsize=7, color="white", zorder=3)

    ax.set_title("ibm_brisbane: best chain (green), other top-10 qubits (light green), worst chain (orange)",
                 fontsize=11)
    ax.set_aspect("equal")
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--idle", type=float, default=5e-6, help="memory idle time in seconds")
    args = ap.parse_args()

    shots = 1000 if args.quick else 4000
    confirm_shots = 5000 if args.quick else 40000
    t_start = time.time()

    backend = load_backend()
    qubits, links = calibration(backend)
    chains = all_chains(backend, 5)
    print(f"{backend.name}: {backend.num_qubits} qubits, {len(chains)} possible 5-qubit chains")

    sim = build_simulator(backend, args.idle)

    print("Running the repetition code on every chain...")
    results = sweep(backend, sim, chains, shots, seed=100)
    print("Running bare-qubit baselines...")
    bare = bare_sweep(backend, sim, shots * 2, seed=7)

    ranked = sorted(((ch, r[2]) for ch, r in results.items()), key=lambda x: x[1])

    print("Re-testing the top 20 with more shots...")
    top20 = [ch for ch, _ in ranked[:20]]
    confirm = sweep(backend, sim, top20, confirm_shots, seed=9000, batch=10)
    top20_final = sorted(top20, key=lambda ch: confirm[ch][2])
    final_order = [(ch, confirm[ch][2]) for ch in top20_final] + ranked[20:]

    estimates = {ch: chain_estimate(list(ch), qubits, links, args.idle) for ch in chains}
    rho = spearmanr([estimates[ch] for ch in chains], [results[ch][2] for ch in chains]).statistic
    est_best = min(chains, key=lambda ch: estimates[ch])
    est_best_rank = [ch for ch, _ in ranked].index(est_best) + 1

    errors = np.array([e for _, e in ranked])
    default_chain = (0, 1, 2, 3, 4)
    default_rank = [ch for ch, _ in ranked].index(default_chain) + 1
    best_ch, best_err = final_order[0]
    worst_ch, worst_err = ranked[-1]
    median_err = float(np.median(errors))
    best_bare_q = min(bare, key=bare.get)
    bare_vals = np.array(list(bare.values()))

    with open(OUT / "chain_ranking.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rank", "chain", "data_qubits", "logical_error", "error_storing_0",
                    "error_storing_1", "best_bare_qubit_error_in_chain", "calibration_estimate"])
        for i, (ch, err) in enumerate(ranked, 1):
            e0, e1, _ = results[ch]
            w.writerow([i, "-".join(map(str, ch)), f"{ch[0]} {ch[2]} {ch[4]}", f"{err:.5f}",
                        f"{e0:.5f}", f"{e1:.5f}", f"{min(bare[q] for q in ch[::2]):.5f}",
                        f"{estimates[ch]:.5f}"])

    with open(OUT / "top20_retested.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["final_rank", "chain", "sweep_rank", f"logical_error_{shots}_shots",
                    f"logical_error_{confirm_shots}_shots"])
        for i, ch in enumerate(top20_final, 1):
            w.writerow([i, "-".join(map(str, ch)), top20.index(ch) + 1,
                        f"{results[ch][2]:.5f}", f"{confirm[ch][2]:.5f}"])

    fig = drawable_circuit(1).draw("mpl", fold=-1, style={"name": "bw"})
    fig.savefig(OUT / "circuit.png")
    plt.close(fig)

    chip_map(backend, final_order, OUT / "chip_map.png")

    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    ax.hist(100 * errors, bins=40, color=BLUE, edgecolor="white", linewidth=0.6)
    for val, label, col in [(results[best_ch][2], f"best: {'-'.join(map(str, best_ch))}", GREEN),
                            (results[default_chain][2], "chain 0-1-2-3-4", YELLOW),
                            (median_err, "median", GREY),
                            (worst_err, f"worst: {'-'.join(map(str, worst_ch))}", ORANGE)]:
        ax.axvline(100 * val, color=col, lw=2, label=f"{label} ({100 * val:.2f}%)")
    ax.legend(fontsize=8.5, loc="upper right")
    ax.set_xlabel("Logical error rate of the protected bit (%)")
    ax.set_ylabel("Number of chains")
    ax.set_title(f"Same code, {len(chains)} different places on the chip", loc="left")
    fig.savefig(OUT / "error_spread.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.4, 3.8))
    labels = ["Best\nchain", "Median\nchain", "Worst\nchain", "Best single\nqubit", "Median single\nqubit"]
    vals = [best_err, median_err, worst_err, bare[best_bare_q], float(np.median(bare_vals))]
    cols = [GREEN, BLUE, ORANGE, "#9aa5b1", "#9aa5b1"]
    bars = ax.bar(labels, [100 * v for v in vals], color=cols, width=0.6)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, 100 * v, f"{100 * v:.2f}%", ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("Error rate after the idle period (%)")
    ax.text(0.99, 0.95, "coloured = protected by the code\ngrey = one bare qubit", transform=ax.transAxes,
            ha="right", va="top", fontsize=8.5, color=GREY)
    ax.set_title("Where you put the code matters as much as using it", loc="left")
    fig.savefig(OUT / "best_vs_worst.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.8, 4.4))
    ex = np.array([estimates[ch] for ch in chains])
    sim_e = np.array([results[ch][2] for ch in chains])
    ax.scatter(100 * ex, 100 * sim_e, s=14, color=BLUE, alpha=0.6)
    ax.scatter(100 * estimates[best_ch], 100 * results[best_ch][2], s=60, color=GREEN, label="best in simulation", zorder=3)
    ax.scatter(100 * estimates[est_best], 100 * results[est_best][2], s=60, facecolor="none",
               edgecolor=ORANGE, lw=2, label="best by calibration estimate", zorder=4)
    ax.set_xlabel("Estimate from calibration table (%)")
    ax.set_ylabel("Simulated logical error (%)")
    ax.set_title(f"Can you just read the calibration table?  Spearman = {rho:.2f}", loc="left", fontsize=10)
    ax.legend(fontsize=8.5, loc="upper left")
    fig.savefig(OUT / "estimate_vs_simulation.png")
    plt.close(fig)

    lines = [
        f"Device: {backend.name} ({backend.num_qubits} qubits)",
        f"Idle (memory) time: {args.idle * 1e6:.1f} us,  shots per circuit: {shots}",
        f"Chains tested: {len(chains)}",
        "",
        f"Best chain:   {'-'.join(map(str, best_ch))}   logical error {100 * best_err:.2f}%  (re-tested, {confirm_shots} shots)",
        f"Median chain:                     logical error {100 * median_err:.2f}%",
        f"Worst chain:  {'-'.join(map(str, worst_ch))}   logical error {100 * worst_err:.2f}%",
        f"Worst / best ratio: {worst_err / best_err:.1f}x",
        f"Chain 0-1-2-3-4 ranks {default_rank} of {len(chains)} ({100 * results[default_chain][2]:.2f}%)",
        "",
        f"Best single unprotected qubit: q{best_bare_q}  error {100 * bare[best_bare_q]:.2f}%",
        f"Median unprotected qubit error: {100 * np.median(bare_vals):.2f}%",
        f"Chains that beat the best single qubit: {int((errors < bare[best_bare_q]).sum())} of {len(chains)}",
        f"Chains that beat the median single qubit: {int((errors < np.median(bare_vals)).sum())} of {len(chains)}",
        "",
        f"Calibration-only estimate vs simulation: Spearman rho = {rho:.2f}",
        f"Chain picked by the estimate: {'-'.join(map(str, est_best))}, ranks {est_best_rank} in simulation",
        "",
        f"Top 20 re-tested with {confirm_shots} shots (final order, sweep value -> re-test value):",
    ]
    for i, ch in enumerate(top20_final, 1):
        lines.append(f"  {i:2d}. {'-'.join(map(str, ch)):<22} sweep #{top20.index(ch) + 1:<3} "
                     f"{100 * results[ch][2]:.2f}%  ->  {100 * confirm[ch][2]:.2f}%")
    lines.append("")
    lines.append(f"Run time: {time.time() - t_start:.0f} s")
    text = "\n".join(lines)
    (OUT / "summary.txt").write_text(text + "\n")
    print("\n" + text)


if __name__ == "__main__":
    main()
