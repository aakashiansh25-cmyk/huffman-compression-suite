"""
Lempel-Ziv-Welch (LZW) Compression.

Paradigm: Dictionary-based, using Hashing.
Idea:
  Instead of shortening individual symbols, LZW replaces repeated substrings
  with integer indices into a dynamically built dictionary.
  The dictionary is initialized with all 256 single-byte values (0-255).
  The decoder reconstructs the exact same dictionary from the code stream,
  so no dictionary table needs to be stored in the file header!

Features:
  - Variable bit-width encoding (starts at 9 bits, dynamically expands up to 16 bits).
  - Maximum dictionary capacity of 65,536 entries.
  - Proper handling of the classic LZW "KwKwK" decoder edge case.
  - Header (LZW1) stores original length, code count, and bit padding.
"""

import struct
from typing import Dict

from .bitio import BitReader, BitWriter

MAGIC_LZW = b"LZW1"
MAX_DICT_SIZE = 65536
INITIAL_CODE_WIDTH = 9
MAX_CODE_WIDTH = 16


def compress_lzw(data: bytes) -> bytes:
    """
    Compress bytes using LZW with variable-width bit packing.
    Format (LZW1):
      4 bytes: Magic b"LZW1"
      8 bytes: Original length (uint64)
      4 bytes: Number of codes (uint32)
      1 byte:  Padding bits in last byte (0..7)
      Rest: packed variable-width bits
    """
    orig_len = len(data)
    if orig_len == 0:
        return MAGIC_LZW + struct.pack(">QIB", 0, 0, 0)

    # Initialize dictionary with single byte patterns
    dictionary: Dict[bytes, int] = {bytes([i]): i for i in range(256)}
    next_code = 256
    code_width = INITIAL_CODE_WIDTH

    writer = BitWriter()
    codes_count = 0
    w = b""

    for b in data:
        c = bytes([b])
        wc = w + c
        if wc in dictionary:
            w = wc
        else:
            writer.write_int(dictionary[w], code_width)
            codes_count += 1
            if next_code < MAX_DICT_SIZE:
                dictionary[wc] = next_code
                next_code += 1
                if next_code > (1 << code_width) and code_width < MAX_CODE_WIDTH:
                    code_width += 1
            w = c

    if w:
        writer.write_int(dictionary[w], code_width)
        codes_count += 1

    packed_bits, padding = writer.flush()

    header = bytearray(MAGIC_LZW)
    header.extend(struct.pack(">QIB", orig_len, codes_count, padding))
    return bytes(header) + packed_bits


def decompress_lzw(data: bytes) -> bytes:
    """Decompress LZW1 format back into original bytes."""
    if len(data) < 17:
        raise ValueError("File too short to be valid LZW1 archive")

    magic = data[:4]
    if magic != MAGIC_LZW:
        raise ValueError(f"Invalid magic number: expected LZW1, got {magic!r}")

    orig_len, num_codes, padding = struct.unpack(">QIB", data[4:17])
    if orig_len == 0 or num_codes == 0:
        return b""

    packed_bits = data[17:]
    reader = BitReader(packed_bits, total_bits=len(packed_bits) * 8 - padding)

    # Initialize dictionary
    dict_table: Dict[int, bytes] = {i: bytes([i]) for i in range(256)}
    next_code = 256
    code_width = INITIAL_CODE_WIDTH

    first_code = reader.read_bits(code_width)
    if first_code not in dict_table:
        raise ValueError(f"Invalid initial LZW code: {first_code}")

    w = dict_table[first_code]
    output = bytearray(w)

    for _ in range(num_codes - 1):
        if next_code >= (1 << code_width) and code_width < MAX_CODE_WIDTH:
            code_width += 1

        k = reader.read_bits(code_width)

        if k in dict_table:
            entry = dict_table[k]
        elif k == next_code:
            # Special KwKwK case: current code refers to entry being added
            entry = w + w[:1]
        else:
            raise ValueError(f"Corrupted LZW stream: invalid code index {k}")

        output.extend(entry)

        if next_code < MAX_DICT_SIZE:
            dict_table[next_code] = w + entry[:1]
            next_code += 1

        w = entry

    result = bytes(output)[:orig_len]
    if len(result) != orig_len:
        raise ValueError(f"LZW length mismatch: expected {orig_len}, got {len(result)}")

    return result
