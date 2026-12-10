"""
Word-Level Huffman Coding.

Paradigm: Greedy on Words and Separators.
Idea:
  Instead of compressing single bytes, treat recurring words (e.g. "the", "and")
  and delimiters as individual tokens.
  Builds a greedy Huffman tree over the token vocabulary.
  
Trade-off:
  - On large natural language corpora, word tokens compress below the single-byte
    entropy limit because whole words take only a few bits.
  - On small files, the dictionary header overhead can result in a negative compression ratio.
  - Completely lossless across any text, UTF-8, and binary data.
"""

import heapq
import re
import struct
from collections import Counter
from typing import Dict, List, Optional, Tuple

from .bitio import BitReader, BitWriter

MAGIC_WORD_HUFFMAN = b"WHF1"

# Token pattern: alphanumeric word, whitespace cluster, or any single other byte
TOKEN_REGEX = re.compile(rb"[A-Za-z0-9_]+|\s+|[\x00-\xff]")


def tokenize(data: bytes) -> List[bytes]:
    """Tokenize arbitrary bytes into words, whitespace, and punctuation tokens."""
    if not data:
        return []
    return TOKEN_REGEX.findall(data)


class WordNode:
    __slots__ = ("freq", "token", "left", "right")

    def __init__(
        self,
        freq: int,
        token: Optional[bytes] = None,
        left: Optional["WordNode"] = None,
        right: Optional["WordNode"] = None,
    ):
        self.freq = freq
        self.token = token
        self.left = left
        self.right = right

    def is_leaf(self) -> bool:
        return self.left is None and self.right is None


def build_word_tree(freq_table: Dict[bytes, int]) -> Optional[WordNode]:
    """Build Huffman tree over token vocabulary using a min-heap."""
    if not freq_table:
        return None

    heap: List[Tuple[int, int, WordNode]] = []
    counter = 0

    for token, freq in sorted(freq_table.items(), key=lambda x: (x[1], x[0])):
        heapq.heappush(heap, (freq, counter, WordNode(freq=freq, token=token)))
        counter += 1

    if len(heap) == 1:
        f, _, only = heapq.heappop(heap)
        return WordNode(freq=f, left=only, right=None)

    while len(heap) > 1:
        f1, _, a = heapq.heappop(heap)
        f2, _, b = heapq.heappop(heap)
        parent = WordNode(freq=f1 + f2, left=a, right=b)
        heapq.heappush(heap, (parent.freq, counter, parent))
        counter += 1

    return heap[0][2]


def generate_word_codes(root: Optional[WordNode]) -> Dict[bytes, str]:
    """DFS code extraction for token tree."""
    codes: Dict[bytes, str] = {}
    if root is None:
        return codes

    if root.is_leaf():
        codes[root.token] = "0"
        return codes
    if root.left and root.left.is_leaf() and root.right is None:
        codes[root.left.token] = "0"
        return codes

    def dfs(node: WordNode, path: str):
        if node.is_leaf():
            codes[node.token] = path if path else "0"
            return
        if node.left:
            dfs(node.left, path + "0")
        if node.right:
            dfs(node.right, path + "1")

    dfs(root, "")
    return codes


def compress_word_huffman(data: bytes) -> bytes:
    """
    Compress bytes using Word-level Huffman coding.
    Format (WHF1):
      4 bytes: Magic b"WHF1"
      8 bytes: Original length (uint64)
      4 bytes: Number of tokens (uint32)
      4 bytes: Number of unique tokens (uint32)
      For each unique token:
        2 bytes: token length (uint16)
        token_len bytes: token bytes
        4 bytes: frequency (uint32)
      1 byte:  Padding bits in last byte (0..7)
      Rest: packed bits
    """
    orig_len = len(data)
    if orig_len == 0:
        return MAGIC_WORD_HUFFMAN + struct.pack(">QIIB", 0, 0, 0, 0)

    tokens = tokenize(data)
    num_tokens = len(tokens)
    freq_table = dict(Counter(tokens))
    num_unique = len(freq_table)

    root = build_word_tree(freq_table)
    codes = generate_word_codes(root)

    writer = BitWriter()
    for tok in tokens:
        writer.write_bits(codes[tok])
    packed_bits, padding = writer.flush()

    header = bytearray(MAGIC_WORD_HUFFMAN)
    header.extend(struct.pack(">QII", orig_len, num_tokens, num_unique))

    for tok, freq in sorted(freq_table.items()):
        tok_len = len(tok)
        header.extend(struct.pack(">H", tok_len))
        header.extend(tok)
        header.extend(struct.pack(">I", freq))

    header.append(padding)
    return bytes(header) + packed_bits


def decompress_word_huffman(data: bytes) -> bytes:
    """Decompress WHF1 format back into original bytes."""
    if len(data) < 20:
        raise ValueError("File too short to be valid WHF1 archive")

    magic = data[:4]
    if magic != MAGIC_WORD_HUFFMAN:
        raise ValueError(f"Invalid magic number: expected WHF1, got {magic!r}")

    orig_len, num_tokens, num_unique = struct.unpack(">QII", data[4:20])
    if orig_len == 0 or num_tokens == 0:
        return b""

    offset = 20
    freq_table: Dict[bytes, int] = {}
    for _ in range(num_unique):
        if offset + 2 > len(data):
            raise ValueError("Truncated token length in WHF1 header")
        tok_len = struct.unpack(">H", data[offset:offset + 2])[0]
        offset += 2
        if offset + tok_len + 4 > len(data):
            raise ValueError("Truncated token data in WHF1 header")
        tok_bytes = data[offset:offset + tok_len]
        offset += tok_len
        freq = struct.unpack(">I", data[offset:offset + 4])[0]
        offset += 4
        freq_table[tok_bytes] = freq

    if offset >= len(data):
        raise ValueError("Missing padding or bitstream in WHF1 file")
    padding = data[offset]
    offset += 1
    packed_bits = data[offset:]

    root = build_word_tree(freq_table)
    if root is None:
        return b""

    reader = BitReader(packed_bits, total_bits=len(packed_bits) * 8 - padding)
    tokens_decoded = 0
    curr = root
    output = bytearray()

    if root.is_leaf():
        return root.token * num_tokens
    if root.left and root.left.is_leaf() and root.right is None:
        return root.left.token * num_tokens

    while tokens_decoded < num_tokens and reader.has_more():
        bit = reader.read_bit()
        curr = curr.right if bit == 1 else curr.left
        if curr is None:
            raise ValueError("Corrupted bitstream in Word-Huffman decode")
        if curr.is_leaf():
            output.extend(curr.token)
            tokens_decoded += 1
            curr = root

    result = bytes(output)
    if len(result) != orig_len:
        raise ValueError(f"Word-Huffman length mismatch: expected {orig_len}, got {len(result)}")

    return result
