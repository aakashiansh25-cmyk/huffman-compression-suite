"""
Huffman Coding & Canonical Huffman Coding.

Implements:
- Standard Greedy Huffman Coding (Min-Heap priority queue).
- Merge step tracing with full heap and forest state for interactive visualizer.
- Canonical Huffman Coding with compact 2k-byte header.
- Full round-trip compression and decompression with HUF1 and HUF2 file formats.
"""

import heapq
import struct
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from .bitio import BitReader, BitWriter, PrefixTrie

MAGIC_HUFFMAN = b"HUF1"
MAGIC_CANONICAL = b"HUF2"


def symbol_display(s: Optional[int]) -> str:
    """Human-readable display for a byte (0-255)."""
    if s is None:
        return ""
    if s == 32:
        return "[space]"
    if s == 10:
        return "\\n"
    if s == 13:
        return "\\r"
    if s == 9:
        return "\\t"
    if 33 <= s <= 126:
        return chr(s)
    return f"0x{s:02X}"


class HuffmanNode:
    """A node in the Huffman binary code tree."""

    __slots__ = ("freq", "symbol", "left", "right", "id")

    _id_counter = 0

    def __init__(
        self,
        freq: int,
        symbol: Optional[int] = None,
        left: Optional["HuffmanNode"] = None,
        right: Optional["HuffmanNode"] = None,
    ):
        self.freq = freq
        self.symbol = symbol
        self.left = left
        self.right = right
        HuffmanNode._id_counter += 1
        self.id = HuffmanNode._id_counter

    def is_leaf(self) -> bool:
        return self.left is None and self.right is None

    def to_dict(self) -> Dict[str, Any]:
        """Convert tree to a nested dictionary for JSON serialization."""
        d: Dict[str, Any] = {
            "id": self.id,
            "freq": self.freq,
            "is_leaf": self.is_leaf(),
        }
        if self.is_leaf():
            d["symbol"] = self.symbol
            d["label"] = symbol_display(self.symbol)
        else:
            d["label"] = str(self.freq)
            d["left"] = self.left.to_dict() if self.left else None
            d["right"] = self.right.to_dict() if self.right else None
        return d


def build_frequency_table(data: bytes) -> Dict[int, int]:
    """Count frequency of every byte in data. O(n)."""
    return dict(Counter(data))


def build_tree(
    freq_table: Dict[int, int], record_trace: bool = False
) -> Tuple[Optional[HuffmanNode], List[Dict[str, Any]]]:
    """
    Build Huffman tree using a min-heap priority queue. O(k log k).
    
    Greedy strategy:
      Always join the two subtrees with the lowest frequency.
      Ties broken deterministically by (freq, insertion_counter).
      
    Returns (root, trace_steps).
    """
    steps: List[Dict[str, Any]] = []
    if not freq_table:
        return None, steps

    # Initial leaves
    heap: List[Tuple[int, int, HuffmanNode]] = []
    counter = 0

    # Sort symbols by (frequency, symbol_id) for determinism
    for sym, freq in sorted(freq_table.items(), key=lambda item: (item[1], item[0])):
        node = HuffmanNode(freq=freq, symbol=sym)
        heapq.heappush(heap, (freq, counter, node))
        counter += 1

    def capture_heap_forest():
        # Sorted snapshot of trees currently in the heap
        snapshot = []
        for f, c, n in sorted(heap, key=lambda item: (item[0], item[1])):
            snapshot.append({
                "freq": f,
                "label": symbol_display(n.symbol) if n.is_leaf() else f"Parent({n.freq})",
                "tree": n.to_dict()
            })
        return snapshot

    # Record initial step (forest of single-node trees)
    if record_trace:
        steps.append({
            "step": 0,
            "action": "init",
            "description": f"Initialized min-heap with {len(heap)} leaf symbols.",
            "heap": capture_heap_forest(),
            "merged": None
        })

    # Edge case: single unique symbol in data
    if len(heap) == 1:
        f, _, only = heapq.heappop(heap)
        root = HuffmanNode(freq=f, left=only, right=None)
        if record_trace:
            steps.append({
                "step": 1,
                "action": "merge",
                "description": f"Single symbol '{symbol_display(only.symbol)}' given root with 1-bit code '0'.",
                "heap": [{"freq": root.freq, "label": f"Root({root.freq})", "tree": root.to_dict()}],
                "merged": {
                    "left": only.to_dict(),
                    "right": None,
                    "parent": root.to_dict()
                }
            })
        return root, steps

    step_idx = 1
    while len(heap) > 1:
        f1, c1, a = heapq.heappop(heap)
        f2, c2, b = heapq.heappop(heap)
        parent = HuffmanNode(freq=f1 + f2, left=a, right=b)
        heapq.heappush(heap, (parent.freq, counter, parent))
        counter += 1

        if record_trace:
            lbl_a = symbol_display(a.symbol) if a.is_leaf() else f"Node({a.freq})"
            lbl_b = symbol_display(b.symbol) if b.is_leaf() else f"Node({b.freq})"
            desc = f"Extracted min nodes '{lbl_a}' ({f1}) and '{lbl_b}' ({f2}); merged into parent with frequency {parent.freq}."
            steps.append({
                "step": step_idx,
                "action": "merge",
                "description": desc,
                "heap": capture_heap_forest(),
                "merged": {
                    "left": a.to_dict(),
                    "right": b.to_dict(),
                    "parent": parent.to_dict()
                }
            })
            step_idx += 1

    root = heap[0][2]
    return root, steps


def generate_codes(root: Optional[HuffmanNode]) -> Dict[int, str]:
    """
    Generate prefix-free binary codes by traversing the Huffman tree. O(k).
    Left edge = '0', Right edge = '1'.
    """
    codes: Dict[int, str] = {}
    if root is None:
        return codes

    # Special case: single leaf with parent
    if root.is_leaf():
        codes[root.symbol] = "0"
        return codes
    if root.left and root.left.is_leaf() and root.right is None:
        codes[root.left.symbol] = "0"
        return codes

    def dfs(node: HuffmanNode, current_path: str):
        if node.is_leaf():
            codes[node.symbol] = current_path if current_path else "0"
            return
        if node.left:
            dfs(node.left, current_path + "0")
        if node.right:
            dfs(node.right, current_path + "1")

    dfs(root, "")
    return codes


# --------------------------------------------------------------------------
# Canonical Huffman Code Generation
# --------------------------------------------------------------------------
def build_canonical_codes(lengths: Dict[int, int]) -> Dict[int, str]:
    """
    Build canonical Huffman codes given symbol code lengths.
    
    Rule:
      1. Sort symbols primarily by code length ascending, secondarily by symbol value.
      2. First symbol gets code 0 with its specified bit length.
      3. Subsequent symbol gets (prev_code + 1) << (curr_len - prev_len).
    """
    if not lengths:
        return {}

    sorted_symbols = sorted(lengths.items(), key=lambda item: (item[1], item[0]))
    canonical_codes: Dict[int, str] = {}
    current_code_int = 0
    prev_len = sorted_symbols[0][1]

    for sym, length in sorted_symbols:
        current_code_int <<= (length - prev_len)
        canonical_codes[sym] = bin(current_code_int)[2:].zfill(length)
        current_code_int += 1
        prev_len = length

    return canonical_codes


# --------------------------------------------------------------------------
# Standard Huffman File Compression and Decompression (HUF1)
# --------------------------------------------------------------------------
def compress_huffman(data: bytes) -> bytes:
    """
    Compress data using standard Huffman coding.
    Format (HUF1):
      4 bytes: Magic b"HUF1"
      8 bytes: Original length (uint64 big-endian)
      1 byte:  Padding bits in last byte (0..7)
      2 bytes: k (unique symbols count, uint16 big-endian)
      k * 5 bytes: (1 byte symbol, 4 bytes uint32 frequency)
      Rest: packed bits
    """
    orig_len = len(data)
    if orig_len == 0:
        # Empty file representation
        return MAGIC_HUFFMAN + struct.pack(">QBH", 0, 0, 0)

    freq_table = build_frequency_table(data)
    root, _ = build_tree(freq_table, record_trace=False)
    codes = generate_codes(root)

    writer = BitWriter()
    for b in data:
        writer.write_bits(codes[b])
    packed_bits, padding = writer.flush()

    # Build header
    k = len(freq_table)
    header = bytearray(MAGIC_HUFFMAN)
    header.extend(struct.pack(">QBH", orig_len, padding, k))

    for sym, freq in sorted(freq_table.items()):
        header.extend(struct.pack(">BI", sym, freq))

    return bytes(header) + packed_bits


def decompress_huffman(data: bytes) -> bytes:
    """Decompress HUF1 format back into original bytes."""
    if len(data) < 15:
        raise ValueError("File too short to be valid HUF1 archive")

    magic = data[:4]
    if magic != MAGIC_HUFFMAN:
        raise ValueError(f"Invalid magic number: expected HUF1, got {magic!r}")

    orig_len, padding, k = struct.unpack(">QBH", data[4:15])
    if orig_len == 0:
        return b""

    offset = 15
    freq_table: Dict[int, int] = {}
    for _ in range(k):
        if offset + 5 > len(data):
            raise ValueError("Truncated header in HUF1 file")
        sym, freq = struct.unpack(">BI", data[offset:offset + 5])
        freq_table[sym] = freq
        offset += 5

    packed_bits = data[offset:]
    root, _ = build_tree(freq_table, record_trace=False)
    if root is None:
        return b""

    # Walk tree to decode exactly orig_len bytes
    reader = BitReader(packed_bits, total_bits=len(packed_bits) * 8 - padding)
    output = bytearray()
    curr = root

    # Special case: single unique symbol
    if root.is_leaf():
        return bytes([root.symbol]) * orig_len
    if root.left and root.left.is_leaf() and root.right is None:
        return bytes([root.left.symbol]) * orig_len

    while len(output) < orig_len and reader.has_more():
        bit = reader.read_bit()
        curr = curr.right if bit == 1 else curr.left
        if curr is None:
            raise ValueError("Corrupted bitstream: navigated outside Huffman tree")
        if curr.is_leaf():
            output.append(curr.symbol)
            curr = root

    if len(output) != orig_len:
        raise ValueError(f"Decompression size mismatch: expected {orig_len}, got {len(output)}")

    return bytes(output)


# --------------------------------------------------------------------------
# Canonical Huffman File Compression and Decompression (HUF2)
# --------------------------------------------------------------------------
def compress_canonical(data: bytes) -> bytes:
    """
    Compress data using Canonical Huffman coding.
    Format (HUF2):
      4 bytes: Magic b"HUF2"
      8 bytes: Original length (uint64)
      1 byte:  Padding bits in last byte (0..7)
      2 bytes: k (unique symbols count, uint16)
      k * 2 bytes: (1 byte symbol, 1 byte code length)
      Rest: packed bits
    """
    orig_len = len(data)
    if orig_len == 0:
        return MAGIC_CANONICAL + struct.pack(">QBH", 0, 0, 0)

    freq_table = build_frequency_table(data)
    root, _ = build_tree(freq_table, record_trace=False)
    huff_codes = generate_codes(root)
    lengths = {sym: len(code) for sym, code in huff_codes.items()}
    canonical_codes = build_canonical_codes(lengths)

    writer = BitWriter()
    for b in data:
        writer.write_bits(canonical_codes[b])
    packed_bits, padding = writer.flush()

    k = len(lengths)
    header = bytearray(MAGIC_CANONICAL)
    header.extend(struct.pack(">QBH", orig_len, padding, k))

    for sym, length in sorted(lengths.items()):
        header.extend(struct.pack(">BB", sym, length))

    return bytes(header) + packed_bits


def decompress_canonical(data: bytes) -> bytes:
    """Decompress HUF2 format back into original bytes."""
    if len(data) < 15:
        raise ValueError("File too short to be valid HUF2 archive")

    magic = data[:4]
    if magic != MAGIC_CANONICAL:
        raise ValueError(f"Invalid magic number: expected HUF2, got {magic!r}")

    orig_len, padding, k = struct.unpack(">QBH", data[4:15])
    if orig_len == 0:
        return b""

    offset = 15
    lengths: Dict[int, int] = {}
    for _ in range(k):
        if offset + 2 > len(data):
            raise ValueError("Truncated header in HUF2 file")
        sym, length = struct.unpack(">BB", data[offset:offset + 2])
        lengths[sym] = length
        offset += 2

    canonical_codes = build_canonical_codes(lengths)
    trie = PrefixTrie()
    for sym, code in canonical_codes.items():
        trie.insert(sym, code)

    packed_bits = data[offset:]
    reader = BitReader(packed_bits, total_bits=len(packed_bits) * 8 - padding)

    output = bytearray()
    curr = trie.root

    while len(output) < orig_len and reader.has_more():
        bit = reader.read_bit()
        curr = curr.right if bit == 1 else curr.left
        if curr is None:
            raise ValueError("Corrupted bitstream in canonical Huffman decode")
        if curr.is_leaf:
            output.append(curr.symbol)
            curr = trie.root

    if len(output) != orig_len:
        raise ValueError(f"Decompression size mismatch: expected {orig_len}, got {len(output)}")

    return bytes(output)
