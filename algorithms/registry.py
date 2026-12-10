"""
Algorithm Registry, Unified Interface, Format Detection, and Comparison Runner.

Integrates all six compression algorithms:
  1. Huffman Coding (Greedy)
  2. Canonical Huffman Coding (Greedy + sorting)
  3. Shannon-Fano Coding (Divide and conquer)
  4. Word-Level Huffman Coding (Greedy on words)
  5. LZW (Dictionary / hashing)
  6. Run-Length Encoding (Brute-force scan)
"""

import hashlib
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from .bitio import calculate_entropy
from .huffman import (
    MAGIC_CANONICAL,
    MAGIC_HUFFMAN,
    compress_canonical,
    compress_huffman,
    decompress_canonical,
    decompress_huffman,
)
from .lzw import MAGIC_LZW, compress_lzw, decompress_lzw
from .rle import MAGIC_RLE, compress_rle, decompress_rle
from .shannon_fano import (
    MAGIC_SHANNON_FANO,
    compress_shannon_fano,
    decompress_shannon_fano,
)
from .word_huffman import (
    MAGIC_WORD_HUFFMAN,
    compress_word_huffman,
    decompress_word_huffman,
)

ALGORITHMS: Dict[str, Dict[str, Any]] = {
    "huffman": {
        "key": "huffman",
        "name": "Huffman Coding",
        "paradigm": "Greedy",
        "time_complexity": "O(n + k log k)",
        "space_complexity": "O(n)",
        "header_info": "Frequencies (15 + 5k bytes)",
        "best_on": "Text with uneven byte frequencies",
        "extension": ".huf",
        "magic": MAGIC_HUFFMAN,
        "compress": compress_huffman,
        "decompress": decompress_huffman,
    },
    "canonical": {
        "key": "canonical",
        "name": "Canonical Huffman",
        "paradigm": "Greedy + sorting",
        "time_complexity": "O(n + k log k)",
        "space_complexity": "O(n)",
        "header_info": "Code lengths (15 + 2k bytes)",
        "best_on": "Same as Huffman, smaller headers",
        "extension": ".hfc",
        "magic": MAGIC_CANONICAL,
        "compress": compress_canonical,
        "decompress": decompress_canonical,
    },
    "shannon_fano": {
        "key": "shannon_fano",
        "name": "Shannon-Fano",
        "paradigm": "Divide and conquer",
        "time_complexity": "O(n + k²)",
        "space_complexity": "O(n)",
        "header_info": "Frequencies (15 + 5k bytes)",
        "best_on": "Historical baseline; non-optimal split comparison",
        "extension": ".shf",
        "magic": MAGIC_SHANNON_FANO,
        "compress": compress_shannon_fano,
        "decompress": decompress_shannon_fano,
    },
    "word_huffman": {
        "key": "word_huffman",
        "name": "Word-level Huffman",
        "paradigm": "Greedy on words",
        "time_complexity": "O(n + w log w)",
        "space_complexity": "O(n)",
        "header_info": "Word dictionary & frequencies",
        "best_on": "Large natural-language text",
        "extension": ".whf",
        "magic": MAGIC_WORD_HUFFMAN,
        "compress": compress_word_huffman,
        "decompress": decompress_word_huffman,
    },
    "lzw": {
        "key": "lzw",
        "name": "LZW",
        "paradigm": "Dictionary / hashing",
        "time_complexity": "O(n) expected",
        "space_complexity": "O(n)",
        "header_info": "Self-rebuilding dictionary (17 bytes)",
        "best_on": "Repetitive text, code, large datasets",
        "extension": ".lzw",
        "magic": MAGIC_LZW,
        "compress": compress_lzw,
        "decompress": decompress_lzw,
    },
    "rle": {
        "key": "rle",
        "name": "Run-Length Encoding (RLE)",
        "paradigm": "Brute-force scan",
        "time_complexity": "O(n)",
        "space_complexity": "O(n)",
        "header_info": "Original length (12 bytes)",
        "best_on": "Long runs of identical bytes",
        "extension": ".rle",
        "magic": MAGIC_RLE,
        "compress": compress_rle,
        "decompress": decompress_rle,
    },
}

MAGIC_MAP: Dict[bytes, str] = {
    meta["magic"]: key for key, meta in ALGORITHMS.items()
}


def list_algorithms() -> List[Dict[str, Any]]:
    """Return public metadata for all algorithms."""
    out = []
    for key, meta in ALGORITHMS.items():
        out.append({
            "key": key,
            "name": meta["name"],
            "paradigm": meta["paradigm"],
            "time_complexity": meta["time_complexity"],
            "space_complexity": meta["space_complexity"],
            "header_info": meta["header_info"],
            "best_on": meta["best_on"],
            "extension": meta["extension"],
            "magic": meta["magic"].decode("latin1"),
        })
    return out


def detect_format(data: bytes) -> str:
    """Identify which compression algorithm generated a file from its 4-byte magic header."""
    if len(data) < 4:
        raise ValueError("File too short to identify magic header")
    magic = data[:4]
    if magic in MAGIC_MAP:
        return MAGIC_MAP[magic]
    raise ValueError(f"Unknown file format or unrecognised magic number: {magic!r}")


def compress(algo_key: str, data: bytes) -> bytes:
    """Compress data using the specified algorithm key."""
    if algo_key not in ALGORITHMS:
        raise ValueError(f"Unknown algorithm: {algo_key}. Available: {list(ALGORITHMS.keys())}")
    return ALGORITHMS[algo_key]["compress"](data)


def decompress(data: bytes, algo_key: Optional[str] = None) -> Tuple[str, bytes]:
    """
    Decompress data. If algo_key is omitted, it is automatically detected
    from the file's 4-byte magic number.
    Returns (detected_algo_key, restored_bytes).
    """
    detected_key = detect_format(data)
    if algo_key and algo_key != detected_key:
        raise ValueError(
            f"Algorithm mismatch: requested {algo_key}, but file has magic {data[:4]!r} ({detected_key})"
        )
    restored = ALGORITHMS[detected_key]["decompress"](data)
    return detected_key, restored


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compare_all(data: bytes) -> Dict[str, Any]:
    """
    Run all six compression algorithms on data, measure sizes and execution times,
    verify byte-for-byte correctness, and generate analytical observations.
    """
    orig_size = len(data)
    orig_sha256 = compute_sha256(data)
    entropy = calculate_entropy(data)
    entropy_bound_bytes = (entropy * orig_size) / 8.0 if orig_size > 0 else 0.0

    results = []

    for key, meta in ALGORITHMS.items():
        # Measure compression time
        t0 = time.perf_counter()
        comp_bytes = meta["compress"](data)
        t_comp = (time.perf_counter() - t0) * 1000.0  # ms

        comp_size = len(comp_bytes)
        ratio = comp_size / orig_size if orig_size > 0 else 1.0
        saved_pct = ((orig_size - comp_size) / orig_size * 100.0) if orig_size > 0 else 0.0

        # Measure decompression time and verify
        t1 = time.perf_counter()
        restored_bytes = meta["decompress"](comp_bytes)
        t_decomp = (time.perf_counter() - t1) * 1000.0  # ms

        restored_sha256 = compute_sha256(restored_bytes)
        verified = (restored_bytes == data)

        results.append({
            "key": key,
            "name": meta["name"],
            "paradigm": meta["paradigm"],
            "time_complexity": meta["time_complexity"],
            "space_complexity": meta["space_complexity"],
            "header_info": meta["header_info"],
            "compressed_size": comp_size,
            "compression_ratio": round(ratio, 4),
            "space_saved_pct": round(saved_pct, 2),
            "compress_time_ms": round(t_comp, 3),
            "decompress_time_ms": round(t_decomp, 3),
            "verified": verified,
            "sha256": restored_sha256,
        })

    observations = generate_observations(orig_size, results, entropy)

    return {
        "original_size": orig_size,
        "sha256": orig_sha256,
        "entropy": round(entropy, 4),
        "entropy_bound_bytes": round(entropy_bound_bytes, 1),
        "results": results,
        "observations": observations,
    }


def generate_observations(
    orig_len: int, results: List[Dict[str, Any]], entropy: float
) -> List[str]:
    """Generate analytical observations comparing algorithm performance on this dataset."""
    obs = []
    by_key = {r["key"]: r for r in results}

    huf = by_key.get("huffman")
    can = by_key.get("canonical")
    shf = by_key.get("shannon_fano")
    wrd = by_key.get("word_huffman")
    lzw_res = by_key.get("lzw")
    rle_res = by_key.get("rle")

    if huf and can:
        diff_hdr = huf["compressed_size"] - can["compressed_size"]
        if diff_hdr > 0:
            obs.append(
                f"Canonical Huffman saved {diff_hdr} more bytes than standard Huffman purely due to its compact 2-byte-per-symbol header (HUF2) vs 5-byte frequencies (HUF1)."
            )
        else:
            obs.append(
                "Canonical Huffman produced the exact same bit stream lengths as standard Huffman."
            )

    if huf and shf:
        if huf["compressed_size"] < shf["compressed_size"]:
            obs.append(
                f"Huffman's greedy bottom-up tree was strictly more compact ({huf['compressed_size']} B) than Shannon-Fano's top-down splits ({shf['compressed_size']} B), showing why the greedy choice property is optimal."
            )
        else:
            obs.append(
                "Shannon-Fano matched Huffman on this distribution, but cannot beat it theoretically."
            )

    if wrd:
        if orig_len < 10000 and wrd["space_saved_pct"] < 0:
            obs.append(
                f"Word-level Huffman expanded small text ({wrd['space_saved_pct']}%) due to the overhead of transmitting its word token dictionary in the header."
            )
        elif wrd["space_saved_pct"] > (huf["space_saved_pct"] if huf else 0):
            obs.append(
                f"Word-level Huffman beat byte-level Huffman by {round(wrd['space_saved_pct'] - huf['space_saved_pct'], 1)}% because whole English words were coded in just a few bits."
            )

    if lzw_res:
        if lzw_res["compressed_size"] < (entropy * orig_len / 8.0) and orig_len > 1000:
            obs.append(
                "LZW compressed beyond the single-byte Shannon entropy limit by exploiting multi-character repeated substrings."
            )

    if rle_res:
        if rle_res["space_saved_pct"] < 0:
            obs.append(
                f"RLE increased file size ({rle_res['space_saved_pct']}%) because natural text has very short runs of identical characters (mostly length 1)."
            )
        else:
            obs.append(
                f"RLE achieved {rle_res['space_saved_pct']}% savings thanks to long contiguous runs of identical bytes."
            )

    return obs
