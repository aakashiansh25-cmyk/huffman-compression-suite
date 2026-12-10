"""
Huffman Coding - core algorithm.

Works on raw bytes, so it can compress any file (plain text, UTF-8 text
in any language, even binary files).

Pipeline:
    data -> frequency table -> Huffman tree (greedy, min-heap)
         -> code table -> packed bits -> .huf file
    .huf file -> header (frequency table) -> rebuild same tree -> decode

Time complexity
    Frequency count      : O(n)
    Build tree           : O(k log k)     k = number of unique symbols (<= 256)
    Generate codes       : O(k)
    Encode               : O(n)
    Decode               : O(total bits) = O(n * average code length)
    Overall              : O(n + k log k)
Space complexity: O(n) for the output, O(k) for the tree and tables.
"""

import heapq
import math
import struct
import time
from collections import Counter

MAGIC = b"HUF1"


# --------------------------------------------------------------------------
# 1. Tree node
# --------------------------------------------------------------------------
class Node:
    """A node of the Huffman tree. Leaves hold a symbol (a byte 0-255)."""

    __slots__ = ("freq", "symbol", "left", "right")

    def __init__(self, freq, symbol=None, left=None, right=None):
        self.freq = freq
        self.symbol = symbol
        self.left = left
        self.right = right

    def is_leaf(self):
        return self.left is None and self.right is None


# --------------------------------------------------------------------------
# 2. Frequency table
# --------------------------------------------------------------------------
def build_frequency_table(data: bytes) -> dict:
    """Count how often every byte occurs. O(n)."""
    return dict(Counter(data))


# --------------------------------------------------------------------------
# 3. Huffman tree (the greedy step)
# --------------------------------------------------------------------------
def build_tree(freq_table: dict, record_steps: bool = False):
    """
    Greedy construction:
      - put every symbol in a min-heap keyed by frequency
      - repeatedly remove the two least frequent nodes,
        merge them into a parent whose frequency is their sum,
        and push the parent back
      - the last node left is the root

    Ties are broken by an insertion counter so the tree is deterministic.
    That matters: the decoder rebuilds the tree from the same frequency
    table and must get exactly the same shape.

    Returns (root, steps). steps is a list of merge descriptions when
    record_steps is True (used by the GUI to show the greedy process).
    """
    steps = []
    if not freq_table:
        return None, steps

    heap = []
    counter = 0
    # sort first so the heap order is fully determined by (freq, symbol)
    for symbol, freq in sorted(freq_table.items(), key=lambda x: (x[1], x[0])):
        heapq.heappush(heap, (freq, counter, Node(freq, symbol)))
        counter += 1

    # Special case: only one unique symbol. Give it a parent so it
    # still gets a 1-bit code ("0") instead of an empty code.
    if len(heap) == 1:
        freq, _, only = heap[0]
        root = Node(freq, left=only)
        if record_steps:
            steps.append((only, None, root))
        return root, steps

    while len(heap) > 1:
        f1, _, a = heapq.heappop(heap)
        f2, _, b = heapq.heappop(heap)
        parent = Node(f1 + f2, left=a, right=b)
        heapq.heappush(heap, (parent.freq, counter, parent))
        counter += 1
        if record_steps:
            steps.append((a, b, parent))

    return heap[0][2], steps


# --------------------------------------------------------------------------
# 4. Code table
# --------------------------------------------------------------------------
def generate_codes(root) -> dict:
    """Walk the tree: left edge = '0', right edge = '1'. O(k)."""
    codes = {}
    if root is None:
        return codes

    stack = [(root, "")]
    while stack:
        node, path = stack.pop()
        if node.is_leaf():
            codes[node.symbol] = path or "0"
            continue
        if node.right is not None:
            stack.append((node.right, path + "1"))
        if node.left is not None:
            stack.append((node.left, path + "0"))
    return codes


# --------------------------------------------------------------------------
# 5. Encoding / decoding of the bit stream
# --------------------------------------------------------------------------
def encode_bits(data: bytes, codes: dict):
    """
    Replace every byte with its code and pack the bits into real bytes.
    Returns (packed_bytes, padding_bits).
    """
    if not data:
        return b"", 0
    bit_string = "".join(codes[b] for b in data)
    padding = (8 - len(bit_string) % 8) % 8
    bit_string += "0" * padding
    packed = int(bit_string, 2).to_bytes(len(bit_string) // 8, "big")
    return packed, padding


# lookup table: byte value -> its 8 bits as a string
_BYTE_TO_BITS = [format(i, "08b") for i in range(256)]


def decode_bits(packed: bytes, root, original_length: int) -> bytes:
    """Walk the tree bit by bit; every time a leaf is reached, emit its symbol."""
    if original_length == 0 or root is None:
        return b""

    out = bytearray()
    node = root
    for byte in packed:
        for bit in _BYTE_TO_BITS[byte]:
            node = node.left if bit == "0" else node.right
            if node.is_leaf():
                out.append(node.symbol)
                if len(out) == original_length:
                    return bytes(out)
                node = root
    return bytes(out)


# --------------------------------------------------------------------------
# 6. File format
#
#   4 bytes  magic "HUF1"
#   8 bytes  original length (number of bytes)
#   1 byte   padding bits in the last byte
#   2 bytes  number of unique symbols k
#   k * 5    (symbol: 1 byte, frequency: 4 bytes)
#   ...      packed bit stream
# --------------------------------------------------------------------------
def compress_bytes(data: bytes) -> bytes:
    freq = build_frequency_table(data)
    root, _ = build_tree(freq)
    codes = generate_codes(root)
    packed, padding = encode_bits(data, codes)

    header = bytearray(MAGIC)
    header += struct.pack(">QBH", len(data), padding, len(freq))
    for symbol, f in sorted(freq.items()):
        header += struct.pack(">BI", symbol, f)
    return bytes(header) + packed


def decompress_bytes(blob: bytes) -> bytes:
    if blob[:4] != MAGIC:
        raise ValueError("Not a Huffman-compressed file (missing HUF1 header).")
    pos = 4
    original_length, _padding, k = struct.unpack_from(">QBH", blob, pos)
    pos += struct.calcsize(">QBH")

    freq = {}
    for _ in range(k):
        symbol, f = struct.unpack_from(">BI", blob, pos)
        freq[symbol] = f
        pos += 5

    root, _ = build_tree(freq)
    return decode_bits(blob[pos:], root, original_length)


def compress_file(src_path: str, dst_path: str) -> dict:
    with open(src_path, "rb") as f:
        data = f.read()
    t0 = time.perf_counter()
    blob = compress_bytes(data)
    elapsed = time.perf_counter() - t0
    with open(dst_path, "wb") as f:
        f.write(blob)
    stats = analyze(data)
    stats["compressed_size"] = len(blob)
    stats["compress_time"] = elapsed
    return stats


def decompress_file(src_path: str, dst_path: str) -> dict:
    with open(src_path, "rb") as f:
        blob = f.read()
    t0 = time.perf_counter()
    data = decompress_bytes(blob)
    elapsed = time.perf_counter() - t0
    with open(dst_path, "wb") as f:
        f.write(data)
    return {"output_size": len(data), "decompress_time": elapsed}


# --------------------------------------------------------------------------
# 7. Analysis
# --------------------------------------------------------------------------
def entropy(freq_table: dict, total: int) -> float:
    """Shannon entropy in bits/symbol: the theoretical lower bound."""
    if total == 0:
        return 0.0
    return -sum((f / total) * math.log2(f / total) for f in freq_table.values())


def analyze(data: bytes) -> dict:
    """Everything worth showing about a compression run."""
    freq = build_frequency_table(data)
    root, _ = build_tree(freq)
    codes = generate_codes(root)
    n = len(data)

    encoded_bits = sum(freq[s] * len(codes[s]) for s in freq)
    header_bytes = 4 + struct.calcsize(">QBH") + 5 * len(freq)
    compressed_size = header_bytes + math.ceil(encoded_bits / 8)

    avg_len = encoded_bits / n if n else 0.0
    h = entropy(freq, n)
    # fixed-length code: the minimum bits needed to give every symbol a unique code
    fixed_bits = max(1, math.ceil(math.log2(len(freq)))) if freq else 0

    table = sorted(
        (
            {
                "symbol": s,
                "display": symbol_display(s),
                "freq": freq[s],
                "prob": freq[s] / n,
                "code": codes[s],
                "length": len(codes[s]),
            }
            for s in freq
        ),
        key=lambda r: (-r["freq"], r["symbol"]),
    )

    return {
        "original_size": n,
        "compressed_size": compressed_size,
        "header_bytes": header_bytes,
        "encoded_bits": encoded_bits,
        "unique_symbols": len(freq),
        "avg_code_length": avg_len,
        "entropy": h,
        "efficiency": (h / avg_len * 100) if avg_len else 100.0,
        "fixed_length_bits": fixed_bits,
        "ratio": (compressed_size / n) if n else 0.0,
        "space_saved": (1 - compressed_size / n) * 100 if n else 0.0,
        "table": table,
        "root": root,
    }


def symbol_display(symbol: int) -> str:
    """Readable label for a byte value."""
    special = {32: "space", 10: "\\n", 13: "\\r", 9: "\\t"}
    if symbol in special:
        return special[symbol]
    if 33 <= symbol <= 126:
        return chr(symbol)
    return f"0x{symbol:02X}"
