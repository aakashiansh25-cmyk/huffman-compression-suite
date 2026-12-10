"""Run with:  python -m unittest discover tests -v"""
import os
import random
import tempfile
import unittest

from huffman import (
    analyze,
    build_frequency_table,
    build_tree,
    compress_bytes,
    compress_file,
    decompress_bytes,
    decompress_file,
    generate_codes,
)


class RoundTrip(unittest.TestCase):
    def check(self, data: bytes):
        self.assertEqual(decompress_bytes(compress_bytes(data)), data)

    def test_empty(self):
        self.check(b"")

    def test_single_character(self):
        self.check(b"a")

    def test_single_unique_character_repeated(self):
        self.check(b"zzzzzzzzzzzzzzzzzzzz")

    def test_two_symbols(self):
        self.check(b"abababababbbbbb")

    def test_english(self):
        self.check(b"the quick brown fox jumps over the lazy dog " * 50)

    def test_unicode_text(self):
        self.check("नमस्ते जयपुर, こんにちは, héllo".encode("utf-8"))

    def test_all_256_byte_values(self):
        self.check(bytes(range(256)) * 4)

    def test_random_binary(self):
        rng = random.Random(1)
        for _ in range(20):
            n = rng.randint(1, 5000)
            self.check(bytes(rng.randrange(256) for _ in range(n)))

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            src, huf, out = (os.path.join(d, x) for x in ("a.txt", "a.huf", "b.txt"))
            with open(src, "wb") as f:
                f.write(b"hello huffman\n" * 100)
            compress_file(src, huf)
            decompress_file(huf, out)
            with open(src, "rb") as a, open(out, "rb") as b:
                self.assertEqual(a.read(), b.read())

    def test_rejects_bad_file(self):
        with self.assertRaises(ValueError):
            decompress_bytes(b"not a huffman file")


class Properties(unittest.TestCase):
    def test_prefix_free(self):
        """No code may be a prefix of another, otherwise decoding is ambiguous."""
        codes = list(generate_codes(build_tree(build_frequency_table(b"abracadabra alakazam"))[0]).values())
        for a in codes:
            for b in codes:
                if a != b:
                    self.assertFalse(b.startswith(a), f"{a} is a prefix of {b}")

    def test_frequent_symbols_get_shorter_codes(self):
        data = b"a" * 100 + b"b" * 20 + b"c" * 5 + b"d"
        codes = generate_codes(build_tree(build_frequency_table(data))[0])
        self.assertLessEqual(len(codes[ord("a")]), len(codes[ord("b")]))
        self.assertLessEqual(len(codes[ord("b")]), len(codes[ord("c")]))

    def test_average_length_between_entropy_and_entropy_plus_one(self):
        """Huffman's optimality bound: H <= L < H + 1."""
        s = analyze(b"this is an example of a huffman tree" * 10)
        self.assertGreaterEqual(s["avg_code_length"] + 1e-9, s["entropy"])
        self.assertLess(s["avg_code_length"], s["entropy"] + 1)

    def test_predicted_size_matches_real_size(self):
        data = b"mississippi river banks " * 40
        self.assertEqual(analyze(data)["compressed_size"], len(compress_bytes(data)))

    def test_deterministic(self):
        data = b"aabbccdd" * 10
        self.assertEqual(compress_bytes(data), compress_bytes(data))


if __name__ == "__main__":
    unittest.main()
