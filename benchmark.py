"""
Measures running time against input size to back up the O(n) claim
for encoding/decoding (tree building is O(k log k) with k <= 256, so it
is effectively constant).

    python benchmark.py

Prints a table, and if matplotlib is installed also saves
output/benchmark.png with two charts.
"""
import os
import random
import time

from huffman import analyze, compress_bytes, decompress_bytes

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "samples")
OUT = os.path.join(HERE, "output")


def timed(fn, *args, repeat=3):
    best = float("inf")
    result = None
    for _ in range(repeat):
        t0 = time.perf_counter()
        result = fn(*args)
        best = min(best, time.perf_counter() - t0)
    return best, result


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(SAMPLES, "english.txt"), "rb") as f:
        base = f.read()

    rng = random.Random(7)
    words = base.split()
    sizes = [10_000, 50_000, 100_000, 250_000, 500_000, 1_000_000, 2_000_000]

    print("\nTime vs input size (best of 3 runs)\n")
    print(f"{'Input size':>12}{'Compress':>13}{'Decompress':>14}{'MB/s (comp)':>14}  Verified")
    print("-" * 64)
    rows = []
    for n in sizes:
        buf = bytearray()
        while len(buf) < n:
            buf += rng.choice(words) + b" "
        data = bytes(buf[:n])
        tc, blob = timed(compress_bytes, data)
        td, back = timed(decompress_bytes, blob)
        rows.append((n, tc, td))
        print(f"{n:>12,}{tc * 1000:>10.1f} ms{td * 1000:>11.1f} ms{n / tc / 1e6:>14.2f}  {'yes' if back == data else 'NO'}")

    print("\nCompression by file type\n")
    print(f"{'File':<22}{'Saved':>8}{'Huffman bits':>14}{'Entropy':>9}{'Efficiency':>12}")
    print("-" * 65)
    names, saved = [], []
    for name in sorted(os.listdir(SAMPLES)):
        with open(os.path.join(SAMPLES, name), "rb") as f:
            s = analyze(f.read())
        names.append(name.split(".")[0])
        saved.append(s["space_saved"])
        print(f"{name:<22}{s['space_saved']:>7.1f}%{s['avg_code_length']:>14.3f}{s['entropy']:>9.3f}{s['efficiency']:>11.2f}%")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("\n(matplotlib not installed - skipping charts. pip install matplotlib)\n")
        return

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.5))
    xs = [r[0] / 1e6 for r in rows]
    a1.plot(xs, [r[1] * 1000 for r in rows], "o-", color="#1F6F78", label="Compress")
    a1.plot(xs, [r[2] * 1000 for r in rows], "s-", color="#C9802A", label="Decompress")
    a1.set_xlabel("Input size (MB)")
    a1.set_ylabel("Time (ms)")
    a1.set_title("Running time grows linearly with input size")
    a1.grid(alpha=0.3)
    a1.legend()

    bars = a2.bar(names, saved, color="#1F6F78")
    a2.bar_label(bars, fmt="%.1f%%", fontsize=9)
    a2.set_ylabel("Space saved (%)")
    a2.set_title("Compression depends on how skewed the text is")
    a2.tick_params(axis="x", rotation=20)
    a2.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    path = os.path.join(OUT, "benchmark.png")
    fig.savefig(path, dpi=130)
    print(f"\nChart saved to {path}\n")


if __name__ == "__main__":
    main()
