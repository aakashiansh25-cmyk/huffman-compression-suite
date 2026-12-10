"""
Flask REST API and Static Server for Huffman Compression Suite.

Endpoints:
  GET  /                     -> Serve static/index.html single-page web app
  GET  /api/algorithms       -> Metadata for available compression algorithms
  GET  /api/samples          -> List available sample files
  GET  /api/samples/<name>   -> Retrieve sample content
  POST /api/huffman          -> Live playground analysis, code comparison & tree steps
  POST /api/compare          -> Compare the visible compression algorithms on text, sample, or file
  POST /api/compress         -> Compress file/text with chosen algorithm
  POST /api/decompress       -> Decompress file with automatic format detection
  POST /api/benchmark        -> Run execution time & scaling benchmarks
"""

import base64
import hashlib
import io
import os
import time
from typing import Any, Dict, List

from flask import Flask, jsonify, request, send_file, send_from_directory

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
    list_algorithms,
    symbol_display,
)

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(HERE, "static")
SAMPLES_DIR = os.path.join(HERE, "samples")

app = Flask(__name__, static_folder=STATIC_DIR, static_url_path="")


@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/api/algorithms", methods=["GET"])
def api_algorithms():
    return jsonify(list_algorithms())


@app.route("/api/samples", methods=["GET"])
def api_samples():
    if not os.path.exists(SAMPLES_DIR):
        return jsonify([])
    samples = []
    for fn in sorted(os.listdir(SAMPLES_DIR)):
        if fn.endswith((".txt", ".py")) and not fn.endswith(("_restored.txt", ".huf")):
            path = os.path.join(SAMPLES_DIR, fn)
            samples.append({
                "filename": fn,
                "size": os.path.getsize(path),
                "label": f"{fn} ({os.path.getsize(path):,} bytes)",
            })
    return jsonify(samples)


@app.route("/api/samples/<filename>", methods=["GET"])
def api_sample_content(filename: str):
    # Prevent directory traversal
    safe_name = os.path.basename(filename)
    path = os.path.join(SAMPLES_DIR, safe_name)
    if not os.path.exists(path):
        return jsonify({"error": f"Sample '{safe_name}' not found"}), 404

    with open(path, "rb") as f:
        data = f.read(20000)  # load up to first 20KB for playground display
    text = data.decode("utf-8", errors="replace")
    return jsonify({
        "filename": safe_name,
        "size": os.path.getsize(path),
        "text": text,
        "is_truncated": os.path.getsize(path) > 20000,
    })


@app.route("/api/huffman", methods=["POST"])
def api_huffman():
    """
    Analyzes input text for the Playground and Tree Builder tabs:
    - Generates the Huffman code table.
    - Computes entropy, average code length, Kraft sum, coding efficiency.
    - Captures step-by-step min-heap and forest states for the Tree Visualizer.
    - Generates encoded bitstream with symbol-to-bit mapping for interactive hover.
    """
    req_json = request.get_json(silent=True) or {}
    text = req_json.get("text", "")
    data = text.encode("utf-8") if isinstance(text, str) else bytes(text)

    if not data:
        return jsonify({
            "error": "Empty input text.",
            "statistics": {},
            "code_table": [],
            "merge_steps": [],
            "bitstream": [],
        })

    freq_table = build_frequency_table(data)
    root, merge_steps = build_tree(freq_table, record_trace=True)
    huff_codes = generate_codes(root)

    entropy = calculate_entropy(data)
    l_avg = calculate_average_length(freq_table, huff_codes)
    efficiency = calculate_efficiency(entropy, l_avg)
    kraft = calculate_kraft(huff_codes)

    ascii_bits = len(data) * 8
    huff_bits = sum(freq_table[s] * len(huff_codes[s]) for s in freq_table)
    saved_pct = ((ascii_bits - huff_bits) / ascii_bits * 100.0) if ascii_bits > 0 else 0.0

    # Build side-by-side code table sorted descending by frequency
    table = []
    for sym, freq in sorted(freq_table.items(), key=lambda x: (-x[1], x[0])):
        h_code = huff_codes.get(sym, "")
        table.append({
            "symbol": sym,
            "label": symbol_display(sym),
            "freq": freq,
            "huffman_code": h_code,
            "huffman_len": len(h_code),
        })

    # Encode bit stream with token linkage for interactive highlighting (limit to 3000 symbols)
    stream_limit = min(len(data), 2000)
    stream_tokens = []
    for i in range(stream_limit):
        b = data[i]
        code = huff_codes[b]
        stream_tokens.append({
            "index": i,
            "symbol": b,
            "label": symbol_display(b),
            "code": code,
        })

    return jsonify({
        "statistics": {
            "total_bytes": len(data),
            "unique_symbols": len(freq_table),
            "ascii_bits": ascii_bits,
            "huffman_bits": huff_bits,
            "entropy": round(entropy, 4),
            "avg_bits_per_symbol": round(l_avg, 4),
            "efficiency_pct": round(efficiency, 2),
            "kraft_sum": round(kraft, 6),
            "space_saved_pct": round(saved_pct, 2),
        },
        "code_table": table,
        "merge_steps": merge_steps,
        "bitstream_tokens": stream_tokens,
        "is_stream_truncated": len(data) > stream_limit,
    })


@app.route("/api/compare", methods=["POST"])
def api_compare():
    """Run the compression comparison and return the four algorithms shown in the UI."""
    data = b""
    if "file" in request.files:
        data = request.files["file"].read()
    else:
        req_json = request.get_json(silent=True) or {}
        sample_name = req_json.get("sample")
        if sample_name:
            safe_name = os.path.basename(sample_name)
            p = os.path.join(SAMPLES_DIR, safe_name)
            if os.path.exists(p):
                with open(p, "rb") as f:
                    data = f.read()
        elif "text" in req_json:
            data = req_json["text"].encode("utf-8")

    if not data:
        return jsonify({"error": "No data provided for comparison."}), 400

    report = compare_all(data)
    visible_keys = {"huffman", "word_huffman", "lzw", "rle"}
    visible_names = {"Huffman Coding", "Word-level Huffman", "LZW", "Run-Length Encoding (RLE)"}
    report["results"] = [r for r in report.get("results", []) if r.get("key") in visible_keys or r.get("name") in visible_names]
    report["observations"] = [
        obs for obs in report.get("observations", [])
        if "canonical" not in obs.lower() and "shannon-fano" not in obs.lower()
    ]
    return jsonify(report)


@app.route("/api/compress", methods=["POST"])
def api_compress():
    """Compress a file or text with a selected algorithm."""
    algo_key = request.form.get("algorithm", "huffman")
    filename = "data.bin"

    if "file" in request.files:
        upload = request.files["file"]
        data = upload.read()
        filename = upload.filename or "data.bin"
    else:
        req_json = request.get_json(silent=True) or {}
        algo_key = req_json.get("algorithm", algo_key)
        text = req_json.get("text", "")
        data = text.encode("utf-8") if isinstance(text, str) else b""

    if not data and not (req_json and "text" in req_json):
        return jsonify({"error": "No file or text provided to compress"}), 400

    if algo_key not in ALGORITHMS:
        return jsonify({"error": f"Invalid algorithm: {algo_key}"}), 400

    t0 = time.perf_counter()
    compressed = compress(algo_key, data)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    orig_sha256 = hashlib.sha256(data).hexdigest()
    comp_sha256 = hashlib.sha256(compressed).hexdigest()

    meta = ALGORITHMS[algo_key]
    out_ext = meta["extension"]
    base, _ = os.path.splitext(filename)
    download_name = f"{base}{out_ext}"

    # If client requested JSON with base64 data
    if request.headers.get("Accept") == "application/json" or request.is_json:
        return jsonify({
            "algorithm": algo_key,
            "filename": download_name,
            "original_size": len(data),
            "compressed_size": len(compressed),
            "space_saved_pct": round((1.0 - len(compressed) / len(data)) * 100.0, 2) if len(data) > 0 else 0.0,
            "time_ms": round(elapsed_ms, 3),
            "original_sha256": orig_sha256,
            "compressed_sha256": comp_sha256,
            "compressed_b64": base64.b64encode(compressed).decode("ascii"),
        })

    # Direct file attachment download
    return send_file(
        io.BytesIO(compressed),
        mimetype="application/octet-stream",
        as_attachment=True,
        download_name=download_name,
    )


@app.route("/api/decompress", methods=["POST"])
def api_decompress():
    """Decompress an uploaded file with automatic format detection."""
    filename = "archive"
    if "file" in request.files:
        upload = request.files["file"]
        comp_data = upload.read()
        filename = upload.filename or "archive"
    else:
        req_json = request.get_json(silent=True) or {}
        comp_b64 = req_json.get("data_b64")
        if not comp_b64:
            return jsonify({"error": "No compressed data supplied"}), 400
        comp_data = base64.b64decode(comp_b64)

    try:
        t0 = time.perf_counter()
        detected_key, restored = decompress(comp_data)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
    except Exception as e:
        return jsonify({"error": f"Decompression failed: {str(e)}"}), 400

    restored_sha256 = hashlib.sha256(restored).hexdigest()
    meta = ALGORITHMS[detected_key]

    # Guess original extension by stripping compression extension
    download_name = filename
    for ext in [".huf", ".hfc", ".shf", ".whf", ".lzw", ".rle"]:
        if download_name.endswith(ext):
            download_name = download_name[:-len(ext)]
            break
    if not download_name or download_name == filename:
        download_name = f"{filename}_restored.txt"

    if request.headers.get("Accept") == "application/json" or request.is_json:
        return jsonify({
            "detected_algorithm": detected_key,
            "algorithm_name": meta["name"],
            "restored_size": len(restored),
            "compressed_size": len(comp_data),
            "time_ms": round(elapsed_ms, 3),
            "sha256": restored_sha256,
            "restored_b64": base64.b64encode(restored).decode("ascii"),
            "download_filename": download_name,
        })

    return send_file(
        io.BytesIO(restored),
        mimetype="application/octet-stream",
        as_attachment=True,
        download_name=download_name,
    )


@app.route("/api/benchmark", methods=["POST", "GET"])
def api_benchmark():
    """
    Run empirical performance benchmark on various data scales (50 KB to 500 KB)
    to demonstrate linear time growth O(n).
    """
    # Use python_source.txt or large_english.txt as the realistic corpus
    corpus_path = os.path.join(SAMPLES_DIR, "python_source.txt")
    if not os.path.exists(corpus_path):
        corpus_path = os.path.join(SAMPLES_DIR, "large_english.txt")

    with open(corpus_path, "rb") as f:
        corpus = f.read()

    sizes_kb = [50, 100, 200, 300, 400, 500]
    bench_data = []

    for size_kb in sizes_kb:
        n_bytes = size_kb * 1024
        # Slice corpus to exact byte length
        chunk = corpus[:n_bytes] if len(corpus) >= n_bytes else (corpus * (n_bytes // len(corpus) + 1))[:n_bytes]

        row: Dict[str, Any] = {"size_kb": size_kb, "size_bytes": n_bytes, "algorithms": {}}

        for key, meta in ALGORITHMS.items():
            if key not in {"huffman", "word_huffman", "lzw", "rle"}:
                continue
            t0 = time.perf_counter()
            comp = meta["compress"](chunk)
            t_comp = (time.perf_counter() - t0) * 1000.0

            t1 = time.perf_counter()
            restored = meta["decompress"](comp)
            t_decomp = (time.perf_counter() - t1) * 1000.0

            saved_pct = (1.0 - len(comp) / n_bytes) * 100.0

            row["algorithms"][key] = {
                "compressed_size": len(comp),
                "compress_time_ms": round(t_comp, 2),
                "decompress_time_ms": round(t_decomp, 2),
                "space_saved_pct": round(saved_pct, 2),
            }

        bench_data.append(row)

    return jsonify({
        "sizes_kb": sizes_kb,
        "results": bench_data,
        "algorithms": [a for a in list_algorithms() if a["key"] in {"huffman", "word_huffman", "lzw", "rle"}],
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
