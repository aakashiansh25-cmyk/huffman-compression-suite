"""
Bit I/O, Prefix-tree decoding, and Information-Theoretic Metrics.

Provides:
- BitWriter: Accumulates bits and packs them into bytes with padding tracking.
- BitReader: Sequential bit-by-bit reading from packed bytes.
- PrefixTrie: Fast decoding trie for prefix-free codes.
- Entropy, Kraft-McMillan, average code length, and coding efficiency calculations.
"""

import math
from collections import Counter
from typing import Any, Dict, Optional, Tuple


class BitWriter:
    """Accumulates individual bits and outputs packed bytes."""

    def __init__(self):
        self._buffer = bytearray()
        self._current_byte = 0
        self._bits_in_byte = 0
        self._total_bits = 0

    def write_bit(self, bit: int) -> None:
        """Write a single bit (0 or 1)."""
        self._current_byte = (self._current_byte << 1) | (1 if bit else 0)
        self._bits_in_byte += 1
        self._total_bits += 1

        if self._bits_in_byte == 8:
            self._buffer.append(self._current_byte)
            self._current_byte = 0
            self._bits_in_byte = 0

    def write_bits(self, bit_str: str) -> None:
        """Write a string of '0' and '1' characters."""
        for ch in bit_str:
            self.write_bit(1 if ch == "1" else 0)

    def write_int(self, val: int, bit_count: int) -> None:
        """Write an unsigned integer using exactly bit_count bits (MSB first)."""
        for i in range(bit_count - 1, -1, -1):
            self.write_bit((val >> i) & 1)

    def flush(self) -> Tuple[bytes, int]:
        """
        Pad the final byte with zeros (if needed) and return (packed_bytes, padding_count).
        padding_count is in range 0..7.
        """
        padding = 0
        if self._bits_in_byte > 0:
            padding = 8 - self._bits_in_byte
            self._current_byte <<= padding
            self._buffer.append(self._current_byte)
            self._current_byte = 0
            self._bits_in_byte = 0
        return bytes(self._buffer), padding

    @property
    def total_bits(self) -> int:
        return self._total_bits


class BitReader:
    """Reads sequential bits from packed bytes."""

    def __init__(self, data: bytes, total_bits: Optional[int] = None):
        self._data = data
        self._byte_index = 0
        self._bits_left_in_byte = 0
        self._current_byte = 0
        self._total_bits = len(data) * 8 if total_bits is None else total_bits
        self._bits_read = 0

    def has_more(self) -> bool:
        return self._bits_read < self._total_bits and self._byte_index < len(self._data) or self._bits_left_in_byte > 0

    def read_bit(self) -> int:
        """Read a single bit (0 or 1). Returns 0 if stream is exhausted."""
        if not self.has_more():
            return 0
        if self._bits_left_in_byte == 0:
            if self._byte_index < len(self._data):
                self._current_byte = self._data[self._byte_index]
                self._byte_index += 1
                self._bits_left_in_byte = 8
            else:
                return 0
        self._bits_left_in_byte -= 1
        self._bits_read += 1
        return (self._current_byte >> self._bits_left_in_byte) & 1

    def read_bits(self, bit_count: int) -> int:
        """Read bit_count bits as an unsigned integer."""
        val = 0
        for _ in range(bit_count):
            val = (val << 1) | self.read_bit()
        return val


class TrieNode:
    __slots__ = ("left", "right", "symbol", "is_leaf")

    def __init__(self):
        self.left: Optional[TrieNode] = None
        self.right: Optional[TrieNode] = None
        self.symbol: Any = None
        self.is_leaf: bool = False


class PrefixTrie:
    """Trie structure for decoding prefix-free binary codes."""

    def __init__(self):
        self.root = TrieNode()

    def insert(self, symbol: Any, code_str: str) -> None:
        """Insert a symbol and its binary code string into the trie."""
        node = self.root
        for ch in code_str:
            if ch == "0":
                if node.left is None:
                    node.left = TrieNode()
                node = node.left
            elif ch == "1":
                if node.right is None:
                    node.right = TrieNode()
                node = node.right
            else:
                raise ValueError(f"Invalid bit in code: {ch}")
        node.symbol = symbol
        node.is_leaf = True


# --------------------------------------------------------------------------
# Information-Theoretic Metrics
# --------------------------------------------------------------------------
def calculate_entropy(data: bytes) -> float:
    """
    Shannon entropy H = - sum(p_i * log2(p_i)).
    Returns minimum average bits per symbol for a memoryless source.
    """
    if not data:
        return 0.0
    n = len(data)
    counts = Counter(data)
    h = 0.0
    for count in counts.values():
        p = count / n
        if p > 0:
            h -= p * math.log2(p)
    return h


def calculate_entropy_from_frequencies(freq_table: Dict[Any, int]) -> float:
    """Calculate Shannon entropy from a frequency dictionary."""
    total = sum(freq_table.values())
    if total == 0:
        return 0.0
    h = 0.0
    for count in freq_table.values():
        if count > 0:
            p = count / total
            h -= p * math.log2(p)
    return h


def calculate_average_length(freq_table: Dict[Any, int], code_table: Dict[Any, str]) -> float:
    """
    Average code length L = sum(p_i * length(code_i)).
    """
    total = sum(freq_table.values())
    if total == 0:
        return 0.0
    l_sum = 0.0
    for symbol, freq in freq_table.items():
        code = code_table.get(symbol, "")
        l_sum += (freq / total) * len(code)
    return l_sum


def calculate_kraft(code_table: Dict[Any, str]) -> float:
    """
    Kraft-McMillan sum = sum(2^(-length(code_i))).
    For any prefix code, Kraft sum <= 1. For complete binary trees, exactly 1.
    """
    if not code_table:
        return 0.0
    return sum(2.0 ** (-len(code)) for code in code_table.values() if len(code) > 0)


def calculate_efficiency(entropy: float, avg_length: float) -> float:
    """
    Coding efficiency = (H / L) * 100%.
    """
    if avg_length <= 0:
        return 100.0 if entropy <= 0 else 0.0
    eff = (entropy / avg_length) * 100.0
    return min(100.0, eff)
