"""
Run-Length Encoding (RLE).

Paradigm: Brute-force single scan baseline.
Idea:
  Replaces contiguous runs of identical bytes with (count, byte) pairs.
  Count is an 8-bit integer in range 1..255.
  
Properties:
  - Highly effective for repetitive data and bitmaps with long uniform runs.
  - Roughly doubles the size of normal English text where run lengths are mostly 1.
  - Time complexity: O(n).
  - Space complexity: O(n).
"""

import struct

MAGIC_RLE = b"RLE1"


def compress_rle(data: bytes) -> bytes:
    """
    Compress bytes using Run-Length Encoding.
    Format (RLE1):
      4 bytes: Magic b"RLE1"
      8 bytes: Original length (uint64)
      Rest: sequence of (count, byte) pairs (2 bytes per run)
    """
    orig_len = len(data)
    if orig_len == 0:
        return MAGIC_RLE + struct.pack(">Q", 0)

    header = bytearray(MAGIC_RLE)
    header.extend(struct.pack(">Q", orig_len))

    n = len(data)
    i = 0
    while i < n:
        b = data[i]
        run_len = 1
        while i + run_len < n and data[i + run_len] == b and run_len < 255:
            run_len += 1
        header.append(run_len)
        header.append(b)
        i += run_len

    return bytes(header)


def decompress_rle(data: bytes) -> bytes:
    """Decompress RLE1 format back into original bytes."""
    if len(data) < 12:
        raise ValueError("File too short to be valid RLE1 archive")

    magic = data[:4]
    if magic != MAGIC_RLE:
        raise ValueError(f"Invalid magic number: expected RLE1, got {magic!r}")

    orig_len = struct.unpack(">Q", data[4:12])[0]
    if orig_len == 0:
        return b""

    output = bytearray()
    offset = 12
    n = len(data)

    while offset < n:
        if offset + 2 > n:
            raise ValueError("Truncated run-length pair in RLE1 archive")
        count = data[offset]
        val = data[offset + 1]
        output.extend(bytes([val]) * count)
        offset += 2

    result = bytes(output)
    if len(result) != orig_len:
        raise ValueError(f"RLE length mismatch: expected {orig_len}, got {len(result)}")

    return result
