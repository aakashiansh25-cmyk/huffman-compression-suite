"""
Comprehensive DAA Test Suite for Huffman Compression Suite.

Covers:
  7.1 Round-trip tests for all 6 algorithms:
      - Empty data, single byte, 1,000 repetitions of single byte
      - Two symbols, all 256 byte values
      - English, Hindi, and Japanese UTF-8 text
      - Long runs (RLE best case) and LZW 'KwKwK' pattern
      - 15 random binary inputs of varied lengths
      - First 60 KB of all sample datasets
  7.2 Theory tests:
      - Prefix-free property for Huffman and Shannon-Fano
      - Kraft-McMillan inequality (sum == 1.0 for complete Huffman binary trees)
      - Shannon entropy lower bound: H <= L < H + 1
      - CLRS textbook example (a:45, b:13, c:12, d:16, e:9, f:5 -> exactly 224 bits)
      - Canonical Huffman code lengths identical to standard Huffman
      - Shannon-Fano counter-example: 87 bits (Huffman) vs 89 bits (Shannon-Fano)
      - 200 randomized distributions: Huffman is never worse than Shannon-Fano
  7.3 Operational and robustness checks:
      - Magic number format auto-detection
      - Unknown format rejection
      - Deterministic tie-breaking across multiple runs
"""

import os
import random
import unittest

from algorithms import (
    ALGORITHMS,
    build_canonical_codes,
    build_frequency_table,
    build_shannon_fano_codes,
    build_tree,
    calculate_average_length,
    calculate_entropy,
    calculate_kraft,
    compare_all,
    compress,
    decompress,
    detect_format,
    generate_codes,
)

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_DIR = os.path.join(os.path.dirname(HERE), "samples")


class TestRoundTrips(unittest.TestCase):
    """7.1 Round-trip losslessness tests for all six compression algorithms."""

    def _verify_all_algos(self, name: str, data: bytes):
        for key in ALGORITHMS:
            with self.subTest(algorithm=key, test_case=name):
                comp = compress(key, data)
                det_key, restored = decompress(comp)
                self.assertEqual(det_key, key, f"Detected key {det_key} did not match expected {key}")
                self.assertEqual(
                    restored,
                    data,
                    f"Round-trip mismatch for {key} on {name}: original len={len(data)}, restored len={len(restored)}",
                )

    def test_empty(self):
        """Empty byte string (0 bytes)."""
        self._verify_all_algos("empty", b"")

    def test_single_byte(self):
        """Single byte input."""
        self._verify_all_algos("single_byte", b"X")

    def test_single_byte_repeated_1000(self):
        """Single unique byte repeated 1,000 times."""
        self._verify_all_algos("single_repeated_1000", b"A" * 1000)

    def test_two_symbols(self):
        """Two symbols alternating."""
        self._verify_all_algos("two_symbols", (b"A" * 10 + b"B" * 5) * 40)

    def test_all_256_byte_values(self):
        """All 256 possible byte values (0x00 to 0xFF)."""
        self._verify_all_algos("all_256_bytes", bytes(range(256)))

    def test_multilingual_utf8(self):
        """English, Hindi (Devanagari), and Japanese UTF-8 text."""
        hindi = "कंप्यूटर विज्ञान और एल्गोरिदम डिजाइन - हफमैन कोडिंग तकनीक।"
        japanese = "アルゴリズム設計と解析：ハフマン符号化の最適性証明。"
        english = "The quick brown fox jumps over the lazy dog."
        combined = f"{english}\n{hindi}\n{japanese}\n".encode("utf-8")
        self._verify_all_algos("multilingual_utf8", combined)

    def test_long_runs_rle_best_case(self):
        """Long contiguous byte runs exceeding single-byte run limit (255)."""
        runs = b"M" * 300 + b"N" * 600 + b"P" * 10
        self._verify_all_algos("long_runs", runs)

    def test_lzw_kwkwk_pattern(self):
        """Classic LZW edge case: abababab... and banana."""
        self._verify_all_algos("lzw_kwkwk_abab", b"abababababababababababababababab")
        self._verify_all_algos("lzw_kwkwk_banana", b"banana_banana_banana_banana")

    def test_fifteen_random_binary_inputs(self):
        """15 random binary inputs of varied lengths."""
        rng = random.Random(1337)
        for i in range(15):
            length = rng.randint(1, 4096)
            data = bytes(rng.randint(0, 255) for _ in range(length))
            self._verify_all_algos(f"random_binary_{i}_len_{length}", data)

    def test_first_60kb_of_samples(self):
        """First 60 KB of each sample file."""
        if not os.path.exists(SAMPLE_DIR):
            self.skipTest("Sample directory not found")
        for fn in os.listdir(SAMPLE_DIR):
            if fn.endswith((".txt", ".py")):
                path = os.path.join(SAMPLE_DIR, fn)
                with open(path, "rb") as f:
                    chunk = f.read(60 * 1024)
                self._verify_all_algos(f"sample_{fn}", chunk)


class TestTheoreticalProperties(unittest.TestCase):
    """7.2 Proof, optimality, and information-theoretic tests."""

    def test_prefix_free_property(self):
        """No Huffman or Shannon-Fano code may be a prefix of another."""
        data = b"design and analysis of greedy algorithms for compression"
        freqs = build_frequency_table(data)

        # Huffman
        root, _ = build_tree(freqs)
        huff_codes = generate_codes(root)
        code_list = list(huff_codes.values())
        for i, c1 in enumerate(code_list):
            for j, c2 in enumerate(code_list):
                if i != j:
                    self.assertFalse(
                        c2.startswith(c1),
                        f"Huffman code violation: '{c1}' is a prefix of '{c2}'",
                    )

        # Shannon-Fano
        shf_codes = build_shannon_fano_codes(freqs)
        shf_list = list(shf_codes.values())
        for i, c1 in enumerate(shf_list):
            for j, c2 in enumerate(shf_list):
                if i != j:
                    self.assertFalse(
                        c2.startswith(c1),
                        f"Shannon-Fano code violation: '{c1}' is a prefix of '{c2}'",
                    )

    def test_kraft_inequality_exact_one(self):
        """The Kraft sum of a complete Huffman binary tree is exactly 1."""
        sample_texts = [
            b"abracadabra",
            b"greedy algorithm divide and conquer dynamic programming",
            b"abcdefghijklmnopqrstuvwxyz",
        ]
        for text in sample_texts:
            freqs = build_frequency_table(text)
            root, _ = build_tree(freqs)
            codes = generate_codes(root)
            kraft = calculate_kraft(codes)
            self.assertAlmostEqual(kraft, 1.0, places=9, msg=f"Kraft sum {kraft} != 1.0 for {text}")

    def test_entropy_bounds(self):
        """Huffman's average code length L satisfies: H <= L < H + 1."""
        sample_path = os.path.join(SAMPLE_DIR, "english.txt")
        if os.path.exists(sample_path):
            with open(sample_path, "rb") as f:
                data = f.read()
        else:
            data = b"Design and analysis of greedy algorithms. Huffman coding guarantees optimality."

        freqs = build_frequency_table(data)
        root, _ = build_tree(freqs)
        codes = generate_codes(root)

        h = calculate_entropy(data)
        l_avg = calculate_average_length(freqs, codes)

        self.assertGreaterEqual(l_avg, h - 1e-9, f"Average length {l_avg} < entropy {h}")
        self.assertLess(l_avg, h + 1.0, f"Average length {l_avg} >= entropy + 1 ({h + 1.0})")

    def test_clrs_textbook_example(self):
        """CLRS Section 16.3: a:45, b:13, c:12, d:16, e:9, f:5 gives exactly 224 bits."""
        freqs = {
            ord("a"): 45,
            ord("b"): 13,
            ord("c"): 12,
            ord("d"): 16,
            ord("e"): 9,
            ord("f"): 5,
        }
        root, _ = build_tree(freqs)
        codes = generate_codes(root)
        total_bits = sum(freqs[sym] * len(codes[sym]) for sym in freqs)
        self.assertEqual(total_bits, 224, f"CLRS example expected 224 bits, got {total_bits}")

    def test_canonical_codes_match_lengths(self):
        """Canonical Huffman codes must have identical code lengths to standard Huffman codes."""
        data = b"The GNU General Public License is a free, copyleft license for software."
        freqs = build_frequency_table(data)
        root, _ = build_tree(freqs)
        huff_codes = generate_codes(root)
        lengths = {sym: len(c) for sym, c in huff_codes.items()}
        canonical_codes = build_canonical_codes(lengths)

        for sym in lengths:
            self.assertEqual(
                len(canonical_codes[sym]),
                len(huff_codes[sym]),
                f"Canonical length mismatch for byte {sym}",
            )

    def test_shannon_fano_counter_example(self):
        """Section 4.4 counter-example: A:15, B:7, C:6, D:6, E:5 gives 87 bits (Huffman) vs 89 bits (Shannon-Fano)."""
        data = b"A" * 15 + b"B" * 7 + b"C" * 6 + b"D" * 6 + b"E" * 5
        freqs = build_frequency_table(data)

        root, _ = build_tree(freqs)
        huff_codes = generate_codes(root)
        shf_codes = build_shannon_fano_codes(freqs)

        huff_bits = sum(freqs[b] * len(huff_codes[b]) for b in freqs)
        shf_bits = sum(freqs[b] * len(shf_codes[b]) for b in freqs)

        self.assertEqual(huff_bits, 87, f"Expected 87 bits for Huffman, got {huff_bits}")
        self.assertEqual(shf_bits, 89, f"Expected 89 bits for Shannon-Fano, got {shf_bits}")
        self.assertLess(huff_bits, shf_bits)

    def test_huffman_never_worse_than_shannon_fano_200_trials(self):
        """On 200 random frequency distributions, Huffman is NEVER worse than Shannon-Fano."""
        rng = random.Random(42)
        for trial in range(200):
            k = rng.randint(2, 40)
            symbols = rng.sample(range(256), k)
            freqs = {s: rng.randint(1, 1000) for s in symbols}

            root, _ = build_tree(freqs)
            huff = generate_codes(root)
            shf = build_shannon_fano_codes(freqs)

            h_bits = sum(freqs[s] * len(huff[s]) for s in freqs)
            s_bits = sum(freqs[s] * len(shf[s]) for s in freqs)

            self.assertLessEqual(
                h_bits,
                s_bits,
                f"Trial {trial}: Huffman ({h_bits} bits) was worse than Shannon-Fano ({s_bits} bits)!",
            )


class TestOperationalIntegrity(unittest.TestCase):
    """7.3 Format detection, error handling, and determinism."""

    def test_format_detection_and_magic_numbers(self):
        """Each compressed file is identified as the right format."""
        sample = b"Algorithm and Data Structure verification suite."
        for key in ALGORITHMS:
            comp = compress(key, sample)
            detected = detect_format(comp)
            self.assertEqual(detected, key)

    def test_unknown_format_rejected(self):
        """Unknown or corrupted magic headers raise a clear ValueError."""
        corrupt = b"BAD1\x00\x00\x00\x05..."
        with self.assertRaises(ValueError):
            detect_format(corrupt)
        with self.assertRaises(ValueError):
            decompress(corrupt)

    def test_deterministic_tie_breaking(self):
        """Compressing the same input twice gives identical byte output."""
        data = b"ababababacacacbcbcbc" * 25
        for key in ALGORITHMS:
            comp1 = compress(key, data)
            comp2 = compress(key, data)
            self.assertEqual(
                comp1,
                comp2,
                f"Compression for {key} was not deterministic across runs!",
            )


if __name__ == "__main__":
    unittest.main()
