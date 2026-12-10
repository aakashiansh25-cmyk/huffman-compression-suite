"""
Shannon-Fano Coding.

Paradigm: Divide and Conquer.
Idea:
  1. Sort symbols by frequency descending.
  2. Split list where the two halves have the most equal total frequency.
  3. Prepend '0' to left partition, '1' to right partition.
  4. Recurse until each sub-list contains a single symbol.

Non-optimality:
  Unlike Huffman's bottom-up greedy approach, top-down partitioning can
  make suboptimal choices early on (e.g., A=15, B=7, C=6, D=6, E=5 gives 89 bits
  under Shannon-Fano vs 87 bits under Huffman).
"""

import struct
from collections import Counter
from typing import Dict, List, Tuple

from .bitio import BitReader, BitWriter, PrefixTrie

MAGIC_SHANNON_FANO = b"SHF1"


def build_shannon_fano_codes(freq_table: Dict[int, int]) -> Dict[int, str]:
    """
    Construct Shannon-Fano prefix codes via divide and conquer. O(k log k + k^2).
    """
    if not freq_table:
        return {}

    # Sort descending by frequency, then ascending by symbol for determinism
    items = sorted(freq_table.items(), key=lambda x: (-x[1], x[0]))

    if len(items) == 1:
        return {items[0][0]: "0"}

    codes: Dict[int, str] = {sym: "" for sym, _ in items}

    def recursive_split(sublist: List[Tuple[int, int]]):
        if len(sublist) <= 1:
            return

        total_weight = sum(freq for _, freq in sublist)
        best_idx = 1
        best_diff = float("inf")
        running_left = 0

        # Find split index that minimizes |left - right|
        for i in range(len(sublist) - 1):
            running_left += sublist[i][1]
            right_weight = total_weight - running_left
            diff = abs(running_left - right_weight)
            if diff < best_diff:
                best_diff = diff
                best_idx = i + 1

        left_partition = sublist[:best_idx]
        right_partition = sublist[best_idx:]

        for sym, _ in left_partition:
            codes[sym] += "0"
        for sym, _ in right_partition:
            codes[sym] += "1"

        recursive_split(left_partition)
        recursive_split(right_partition)

    recursive_split(items)
    return codes


def compress_shannon_fano(data: bytes) -> bytes:
    """
    Compress data using Shannon-Fano coding.
    Format (SHF1):
      4 bytes: Magic b"SHF1"
      8 bytes: Original length (uint64)
      1 byte:  Padding bits in last byte (0..7)
      2 bytes: k (unique symbols count, uint16)
      k * 5 bytes: (1 byte symbol, 4 bytes uint32 frequency)
      Rest: packed bits
    """
    orig_len = len(data)
    if orig_len == 0:
        return MAGIC_SHANNON_FANO + struct.pack(">QBH", 0, 0, 0)

    freq_table = dict(Counter(data))
    codes = build_shannon_fano_codes(freq_table)

    writer = BitWriter()
    for b in data:
        writer.write_bits(codes[b])
    packed_bits, padding = writer.flush()

    k = len(freq_table)
    header = bytearray(MAGIC_SHANNON_FANO)
    header.extend(struct.pack(">QBH", orig_len, padding, k))

    for sym, freq in sorted(freq_table.items()):
        header.extend(struct.pack(">BI", sym, freq))

    return bytes(header) + packed_bits


def decompress_shannon_fano(data: bytes) -> bytes:
    """Decompress SHF1 format back into original bytes."""
    if len(data) < 15:
        raise ValueError("File too short to be valid SHF1 archive")

    magic = data[:4]
    if magic != MAGIC_SHANNON_FANO:
        raise ValueError(f"Invalid magic number: expected SHF1, got {magic!r}")

    orig_len, padding, k = struct.unpack(">QBH", data[4:15])
    if orig_len == 0:
        return b""

    offset = 15
    freq_table: Dict[int, int] = {}
    for _ in range(k):
        if offset + 5 > len(data):
            raise ValueError("Truncated header in SHF1 file")
        sym, freq = struct.unpack(">BI", data[offset:offset + 5])
        freq_table[sym] = freq
        offset += 5

    codes = build_shannon_fano_codes(freq_table)
    trie = PrefixTrie()
    for sym, code in codes.items():
        trie.insert(sym, code)

    packed_bits = data[offset:]
    reader = BitReader(packed_bits, total_bits=len(packed_bits) * 8 - padding)

    output = bytearray()
    curr = trie.root

    while len(output) < orig_len and reader.has_more():
        bit = reader.read_bit()
        curr = curr.right if bit == 1 else curr.left
        if curr is None:
            raise ValueError("Corrupted bitstream in Shannon-Fano decode")
        if curr.is_leaf:
            output.append(curr.symbol)
            curr = trie.root

    if len(output) != orig_len:
        raise ValueError(f"Decompression size mismatch: expected {orig_len}, got {len(output)}")

    return bytes(output)
