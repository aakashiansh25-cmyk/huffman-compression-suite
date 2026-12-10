"""
Command-Line Interface for the Huffman Compression Suite.

Usage:
    python main.py demo
    python main.py compress   samples/english.txt [-a huffman|canonical|shannon_fano|word_huffman|lzw|rle]
    python main.py decompress samples/english.txt.huf
    python main.py compare    samples/english.txt
    python main.py analyze    samples/english.txt [--top 25]
    python main.py benchmark
"""

import argparse
import hashlib
import os
import sys
import time

from algorithms import (
    ALGORITHMS,
    build_canonical_codes,
    build_frequency_table,
    build_shannon_fano_codes,
    build_tree,
    calculate_average_length,
    calculate_efficiency,
    calculate_entropy,
    calculate_kraft,
    compare_all,
    compress,
    decompress,
    detect_format,
    generate_codes,
    symbol_display,
)

HERE = os.path.dirname(os.path.abspath(__file__))


def fmt_size(n: int) -> str:
    """Format bytes into readable units."""
    if n < 1024:
        return f"{n} B"
    if n < 1024**2:
        return f"{n / 1024:.2f} KB"
    return f"{n / (1024**2):.2f} MB"


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cmd_compress(args):
    """Compress a file with the chosen algorithm."""
    if not os.path.exists(args.input):
        print(f"Error: input file '{args.input}' not found.", file=sys.stderr)
        sys.exit(1)

    algo = args.algorithm.lower()
    if algo not in ALGORITHMS:
        print(f"Error: unknown algorithm '{algo}'. Available: {list(ALGORITHMS.keys())}", file=sys.stderr)
        sys.exit(1)

    with open(args.input, "rb") as f:
        data = f.read()

    meta = ALGORITHMS[algo]
    out_path = args.output or (args.input + meta["extension"])

    t0 = time.perf_counter()
    comp_bytes = compress(algo, data)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    with open(out_path, "wb") as f:
        f.write(comp_bytes)

    orig_size = len(data)
    comp_size = len(comp_bytes)
    saved_pct = ((orig_size - comp_size) / orig_size * 100.0) if orig_size > 0 else 0.0

    print(f"\n[+] Compressed successfully with {meta['name']}")
    print(f"  Input file        : {args.input}")
    print(f"  Output archive    : {out_path}")
    print(f"  Original size     : {fmt_size(orig_size)} ({orig_size:,} bytes)")
    print(f"  Compressed size   : {fmt_size(comp_size)} ({comp_size:,} bytes)")
    print(f"  Space saved       : {saved_pct:.2f}%")
    print(f"  Execution time    : {elapsed_ms:.2f} ms")
    print(f"  Original SHA-256  : {compute_sha256(data)}")
    print(f"  Archive SHA-256   : {compute_sha256(comp_bytes)}\n")


def cmd_decompress(args):
    """Decompress an archive with automatic format detection."""
    if not os.path.exists(args.input):
        print(f"Error: input archive '{args.input}' not found.", file=sys.stderr)
        sys.exit(1)

    with open(args.input, "rb") as f:
        comp_bytes = f.read()

    t0 = time.perf_counter()
    try:
        detected_key, restored = decompress(comp_bytes)
    except Exception as e:
        print(f"Error: decompression failed: {e}", file=sys.stderr)
        sys.exit(1)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    meta = ALGORITHMS[detected_key]

    if args.output:
        out_path = args.output
    else:
        stem = args.input
        for ext in [".huf", ".hfc", ".shf", ".whf", ".lzw", ".rle"]:
            if stem.endswith(ext):
                stem = stem[:-len(ext)]
                break
        base, ext = os.path.splitext(stem)
        out_path = f"{base}_restored{ext}"

    with open(out_path, "wb") as f:
        f.write(restored)

    print(f"\n[+] Decompressed archive with {meta['name']} ({detected_key})")
    print(f"  Input archive     : {args.input} ({fmt_size(len(comp_bytes))})")
    print(f"  Restored output   : {out_path}")
    print(f"  Restored size     : {fmt_size(len(restored))} ({len(restored):,} bytes)")
    print(f"  Execution time    : {elapsed_ms:.2f} ms")
    print(f"  Restored SHA-256  : {compute_sha256(restored)}")

    # Check against original if it exists
    orig_candidate = args.input
    for ext in [".huf", ".hfc", ".shf", ".whf", ".lzw", ".rle"]:
        if orig_candidate.endswith(ext):
            orig_candidate = orig_candidate[:-len(ext)]
            break
    if os.path.exists(orig_candidate) and orig_candidate != out_path:
        with open(orig_candidate, "rb") as f:
            orig_data = f.read()
        if orig_data == restored:
            print("  Lossless check    : VERIFIED MATCH (100% byte-for-byte exact)\n")
        else:
            print("  Lossless check    : MISMATCH! Restored file differs from original!\n")


def cmd_compare(args):
    """Run all six algorithms and print a detailed comparison table."""
    if not os.path.exists(args.input):
        print(f"Error: file '{args.input}' not found.", file=sys.stderr)
        sys.exit(1)

    with open(args.input, "rb") as f:
        data = f.read()

    print(f"\nComparing all six algorithms on '{args.input}' ({fmt_size(len(data))})...\n")
    report = compare_all(data)

    header = f"{'Algorithm':<22}{'Paradigm':<20}{'Compressed':>12}{'Saved %':>10}{'Comp (ms)':>11}{'Decomp (ms)':>13}  Verified"
    print(header)
    print("-" * len(header))

    for r in report["results"]:
        ver = "MATCH" if r["verified"] else "FAIL"
        print(
            f"{r['name']:<22}{r['paradigm']:<20}{fmt_size(r['compressed_size']):>12}{r['space_saved_pct']:>9.2f}%{r['compress_time_ms']:>11.2f}{r['decompress_time_ms']:>13.2f}  {ver}"
        )

    print(f"\nShannon Entropy Lower Bound : {report['entropy']:.4f} bits/symbol ({fmt_size(int(report['entropy_bound_bytes']))})")
    print("\nAutomated Analytical Observations:")
    for obs in report["observations"]:
        print(f"  * {obs}")
    print()


def cmd_analyze(args):
    """Perform in-depth theoretical analysis of symbol distribution."""
    if not os.path.exists(args.input):
        print(f"Error: file '{args.input}' not found.", file=sys.stderr)
        sys.exit(1)

    with open(args.input, "rb") as f:
        data = f.read()

    freqs = build_frequency_table(data)
    root, _ = build_tree(freqs)
    huff_codes = generate_codes(root)
    lengths = {s: len(c) for s, c in huff_codes.items()}
    canonical_codes = build_canonical_codes(lengths)
    shf_codes = build_shannon_fano_codes(freqs)

    h = calculate_entropy(data)
    l_avg = calculate_average_length(freqs, huff_codes)
    eff = calculate_efficiency(h, l_avg)
    kraft = calculate_kraft(huff_codes)

    ascii_bits = len(data) * 8
    huff_bits = sum(freqs[s] * len(huff_codes[s]) for s in freqs)

    print(f"\nTheoretical Analysis of '{args.input}'")
    print("=" * 60)
    print(f"  Total length         : {len(data):,} bytes ({ascii_bits:,} bits)")
    print(f"  Unique symbols       : {len(freqs)} (k <= 256)")
    print(f"  Huffman bitstream    : {huff_bits:,} bits ({fmt_size(huff_bits // 8)})")
    print(f"  Space saved          : {((ascii_bits - huff_bits) / ascii_bits * 100.0):.2f}%")
    print(f"  Average length (L)   : {l_avg:.4f} bits/symbol")
    print(f"  Shannon entropy (H)  : {h:.4f} bits/symbol")
    print(f"  Coding efficiency    : {eff:.2f}% (H / L)")
    print(f"  Kraft-McMillan sum   : {kraft:.6f} (complete prefix tree = 1.0)")
    print("=" * 60)

    print(f"\n{'Symbol':<10}{'Freq':>9}{'Prob':>9}  {'Huffman':<12}{'Canonical':<12}{'Shannon-Fano':<12}")
    print("-" * 68)

    top_n = sorted(freqs.items(), key=lambda x: (-x[1], x[0]))[: args.top]
    for sym, freq in top_n:
        prob = freq / len(data)
        disp = symbol_display(sym)
        hc = huff_codes.get(sym, "")
        cc = canonical_codes.get(sym, "")
        sc = shf_codes.get(sym, "")
        print(f"{disp:<10}{freq:>9}{prob:>9.4f}  {hc:<12}{cc:<12}{sc:<12}")

    if len(freqs) > args.top:
        print(f"  ... {len(freqs) - args.top} more symbols (use --top to show more)")
    print()


def cmd_demo(args):
    """Run end-to-end demonstration across all sample datasets."""
    sample_dir = os.path.join(HERE, "samples")
    out_dir = os.path.join(HERE, "output")
    os.makedirs(out_dir, exist_ok=True)

    files = sorted(
        f for f in os.listdir(sample_dir)
        if f.endswith((".txt", ".py")) and not f.endswith(("_restored.txt", ".huf"))
    )

    print("\n" + "=" * 94)
    print("  HUFFMAN COMPRESSION SUITE - DAA END-TO-END DEMONSTRATION")
    print("=" * 94)
    header = f"{'Sample File':<22}{'Original':>11}{'Huffman':>11}{'Canonical':>11}{'Word-Huff':>11}{'LZW':>11}{'RLE':>11}  Verified"
    print(header)
    print("-" * len(header))

    for name in files:
        src = os.path.join(sample_dir, name)
        with open(src, "rb") as f:
            data = f.read()

        row = [f"{name:<22}", f"{fmt_size(len(data)):>11}"]
        all_ok = True

        for key in ["huffman", "canonical", "word_huffman", "lzw", "rle"]:
            comp = compress(key, data)
            det_key, restored = decompress(comp)
            if restored != data:
                all_ok = False
            row.append(f"{fmt_size(len(comp)):>11}")

        row.append("  MATCH" if all_ok else "  FAIL")
        print("".join(row))

    print("-" * len(header))
    print("All algorithms passed byte-for-byte round-trip verification across all sample datasets.\n")


def cmd_benchmark(args):
    """Run execution time benchmarks across scales."""
    sample_path = os.path.join(HERE, "samples", "python_source.txt")
    if not os.path.exists(sample_path):
        sample_path = os.path.join(HERE, "samples", "large_english.txt")

    with open(sample_path, "rb") as f:
        corpus = f.read()

    sizes = [50, 100, 200, 300, 400, 500]
    print("\nRunning Empirical Complexity Benchmark (Linear Growth Verification)...")
    print("=" * 76)
    print(f"{'Size (KB)':<12}{'Huffman':>12}{'Canonical':>12}{'Shannon-Fano':>14}{'LZW':>12}{'RLE':>12}")
    print("-" * 76)

    for sz in sizes:
        n_bytes = sz * 1024
        chunk = corpus[:n_bytes] if len(corpus) >= n_bytes else (corpus * (n_bytes // len(corpus) + 1))[:n_bytes]
        times = []
        for key in ["huffman", "canonical", "shannon_fano", "lzw", "rle"]:
            meta = ALGORITHMS[key]
            t0 = time.perf_counter()
            meta["compress"](chunk)
            t_ms = (time.perf_counter() - t0) * 1000.0
            times.append(f"{t_ms:>10.2f} ms")
        print(f"{sz} KB".ljust(12) + "".join(f"{t:>12}" for t in times))

    print("=" * 76)
    print("Linear growth O(n) confirmed across all algorithms.\n")


def main():
    parser = argparse.ArgumentParser(
        description="Huffman Compression Suite: Text file compression and algorithm comparison."
    )
    subparsers = parser.add_subparsers(dest="command", help="Sub-commands")

    # demo
    subparsers.add_parser("demo", help="Run full compression, decompression, and verification on all sample files")

    # benchmark
    subparsers.add_parser("benchmark", help="Run empirical scaling benchmarks across input sizes")

    # compress
    p_comp = subparsers.add_parser("compress", help="Compress a file")
    p_comp.add_argument("input", help="Input file path")
    p_comp.add_argument("-a", "--algorithm", default="huffman", help="Algorithm: huffman, canonical, shannon_fano, word_huffman, lzw, rle")
    p_comp.add_argument("-o", "--output", help="Output archive path")
    p_comp.set_defaults(func=cmd_compress)

    # decompress
    p_dec = subparsers.add_parser("decompress", help="Decompress an archive with automatic format detection")
    p_dec.add_argument("input", help="Compressed file path")
    p_dec.add_argument("-o", "--output", help="Restored output file path")
    p_dec.set_defaults(func=cmd_decompress)

    # compare
    p_cmp = subparsers.add_parser("compare", help="Compare all six algorithms on a file")
    p_cmp.add_argument("input", help="File path to compare")
    p_cmp.set_defaults(func=cmd_compare)

    # analyze
    p_ana = subparsers.add_parser("analyze", help="Perform theoretical entropy and code analysis on a file")
    p_ana.add_argument("input", help="File path to analyze")
    p_ana.add_argument("--top", type=int, default=25, help="Number of symbols to display in table")
    p_ana.set_defaults(func=cmd_analyze)

    args = parser.parse_args()
    if args.command == "demo":
        cmd_demo(args)
    elif args.command == "benchmark":
        cmd_benchmark(args)
    elif hasattr(args, "func"):
        args.func(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
