"""
Algorithms package for the Huffman Compression Suite.
"""

from .bitio import (
    BitReader,
    BitWriter,
    PrefixTrie,
    calculate_average_length,
    calculate_efficiency,
    calculate_entropy,
    calculate_kraft,
)
from .huffman import (
    HuffmanNode,
    build_canonical_codes,
    build_frequency_table,
    build_tree,
    compress_canonical,
    compress_huffman,
    decompress_canonical,
    decompress_huffman,
    generate_codes,
    symbol_display,
)
from .lzw import compress_lzw, decompress_lzw
from .registry import (
    ALGORITHMS,
    compare_all,
    compress,
    decompress,
    detect_format,
    list_algorithms,
)
from .rle import compress_rle, decompress_rle
from .shannon_fano import (
    build_shannon_fano_codes,
    compress_shannon_fano,
    decompress_shannon_fano,
)
from .word_huffman import compress_word_huffman, decompress_word_huffman

__all__ = [
    "BitReader",
    "BitWriter",
    "PrefixTrie",
    "calculate_entropy",
    "calculate_kraft",
    "calculate_average_length",
    "calculate_efficiency",
    "HuffmanNode",
    "build_frequency_table",
    "build_tree",
    "generate_codes",
    "symbol_display",
    "build_canonical_codes",
    "compress_huffman",
    "decompress_huffman",
    "compress_canonical",
    "decompress_canonical",
    "build_shannon_fano_codes",
    "compress_shannon_fano",
    "decompress_shannon_fano",
    "compress_word_huffman",
    "decompress_word_huffman",
    "compress_lzw",
    "decompress_lzw",
    "compress_rle",
    "decompress_rle",
    "ALGORITHMS",
    "compress",
    "decompress",
    "detect_format",
    "compare_all",
    "list_algorithms",
]
