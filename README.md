# Huffman Compression Suite: DAA Text File Compression & Analysis Tool

A comprehensive **Design and Analysis of Algorithms (DAA)** project that implements **Huffman coding (greedy method)** alongside **five comparison algorithms** across different algorithmic paradigms. Includes formal optimality proofs, empirical scaling benchmarks, information-theoretic lower bounds, an automated test suite, a full command-line interface, and an interactive web front end.

---

## 1. DAA Concepts & Algorithm Suite

The suite implements **six compression algorithms** representing three core algorithm design paradigms:

| Algorithm | Paradigm | Time Complexity | Space Complexity | Header Format | Key Characteristics |
|---|---|---|---|---|---|
| **Huffman Coding** | Greedy | $O(n + k \log k)$ | $O(n)$ | Frequencies ($15 + 5k$ bytes) | Bottom-up min-heap tree; optimal symbol-by-symbol prefix code |
| **Canonical Huffman** | Greedy + Sorting | $O(n + k \log k)$ | $O(n)$ | Code lengths ($15 + 2k$ bytes) | Standardized codes used in DEFLATE/ZIP/PNG/JPEG; smaller header |
| **Shannon-Fano** | Divide & Conquer | $O(n + k^2)$ | $O(n)$ | Frequencies ($15 + 5k$ bytes) | Top-down recursive balanced weight split; non-optimal baseline |
| **Word-level Huffman** | Greedy on Words | $O(n + w \log w)$ | $O(n)$ | Word token dictionary | Codes recurring English words as tokens; beats byte-level on large text |
| **LZW** | Dictionary / Hashing | $O(n)$ expected | $O(n)$ | None (17-byte header, rebuilt) | Dynamically replaces substrings; variable-width bit packing (9–16 bits) |
| **Run-Length Encoding (RLE)** | Brute-force scan | $O(n)$ | $O(n)$ | 12-byte header | Replaces consecutive runs with `(count, byte)`; baseline |

---

## 2. Theoretical Analysis & Optimality Proofs

### 2.1 Huffman Optimality Proof
A prefix code tree $T$ has bit cost:
$$B(T) = \sum_{c} f(c) \cdot \text{depth}(c)$$

1. **Greedy-Choice Property**: Let $x$ and $y$ be the two least frequent symbols. There exists an optimal tree in which $x$ and $y$ are sibling leaves at maximum depth. Swapping $x$ and $y$ with the deepest leaves in an optimal tree cannot increase total cost.
2. **Optimal Substructure**: Replacing $x$ and $y$ with composite symbol $z$ ($f(z) = f(x) + f(y)$) reduces the problem to an alphabet of size $k-1$. If $T'$ is optimal for the smaller alphabet, expanding $z$ into children $x$ and $y$ yields an optimal tree for the original alphabet:
$$B(T) = B(T') + f(x) + f(y)$$

### 2.2 Information-Theoretic Bounds
- **Shannon Entropy**: Absolute minimum average bits per symbol for a memoryless source:
  $$H = -\sum_{i=1}^k p_i \log_2 p_i$$
- **Huffman Bounds**: $H \le L < H + 1$, where $L$ is the average code length.
- **Kraft-McMillan Inequality**: $\sum_{i=1}^k 2^{-\ell_i} \le 1$. For complete Huffman binary trees, the Kraft sum is **identically 1.0**.

### 2.3 Shannon-Fano Counter-Example
With symbol frequencies **A: 15, B: 7, C: 6, D: 6, E: 5** (Total = 39):
- **Huffman Coding**: 87 bits (A: `0` [1b], B: `111` [3b], C: `101` [3b], D: `110` [3b], E: `100` [3b])
- **Shannon-Fano**: 89 bits (A: `00` [2b], B: `01` [2b], C: `10` [2b], D: `110` [3b], E: `111` [3b])

---

## 3. Project Structure

```
huffman_project/
├── algorithms/
│   ├── bitio.py          # BitWriter, BitReader, PrefixTrie, entropy, Kraft, efficiency
│   ├── huffman.py        # Standard Huffman (HUF1) & Canonical Huffman (HUF2) with step tracing
│   ├── shannon_fano.py   # Divide-and-conquer Shannon-Fano (SHF1)
│   ├── word_huffman.py   # Word-level Huffman tokenization and coding (WHF1)
│   ├── lzw.py            # LZW dictionary compression with variable bit-width (LZW1)
│   ├── rle.py            # Run-Length Encoding baseline (RLE1)
│   └── registry.py       # Algorithm registry, auto format detection, comparison runner
├── static/
│   ├── index.html        # Single-page web interface (6 tabs)
│   ├── style.css         # Modern, responsive CSS palette
│   └── app.js            # Vanilla JS API calls, SVG tree visualizer, interactive charts
├── samples/              # Test datasets (english, gpl3_license, python_source, hindi, repetitive, random)
├── tests/
│   └── test_compression_suite.py # 35 comprehensive automated unit and theory tests
├── app.py                # Flask server exposing REST API and serving UI
├── main.py               # Command-line interface
├── make_samples.py       # Dataset generator
├── requirements.txt      # Flask dependency
└── README.md             # Project documentation
```

---

## 4. Getting Started

### Installation
Python 3.8+ is required.
```bash
pip install -r requirements.txt
```

### 1. Launch the Web Application
```bash
python app.py
```
Open **http://127.0.0.1:5000** in your browser.

The web front end contains **5 interactive tabs**:
1. **Playground**: Live typing with presets (`abracadabra`, `skewed`, `Shannon-Fano trap`), symbol statistics (entropy, Kraft sum, efficiency), side-by-side code table, and color-linked bidirectional hover highlighting on the bitstream.
2. **Tree Builder**: Step-by-step min-heap visualizer with the next two lowest subtrees outlined in amber, merge descriptions, playback controls (First, Prev, Play/Pause, Next, Final), step slider, and dynamic SVG tree rendering.
3. **Compare Algorithms**: Side-by-side run of all 6 algorithms on typed text, sample files, or uploaded files, featuring an SVG bar chart with original size and entropy lines, results table, and automated analytical observations.
4. **Compress Files**: Drag-and-drop file upload, algorithm selector, download compressed file, automatic magic number format detection, decompress archive, and SHA-256 verification badge.
5. **Benchmark**: Interactive scaling benchmark measuring compression and decompression times against input size (50 KB to 500 KB) with dual SVG line charts verifying linear $O(n)$ growth.

---

## 5. Command-Line Interface (CLI)

### End-to-End Demo Across All Samples
```bash
python main.py demo
```

### Compress a File
```bash
python main.py compress samples/english.txt -a huffman
python main.py compress samples/english.txt -a canonical
python main.py compress samples/english.txt -a lzw
```

### Decompress a File (Automatic Format Detection)
The tool inspects the 4-byte magic number (`HUF1`, `HUF2`, `SHF1`, `WHF1`, `LZW1`, `RLE1`) and decompresses automatically:
```bash
python main.py decompress samples/english.txt.huf
python main.py decompress samples/english.txt.hfc
```

### Compare All Six Algorithms on a File
```bash
python main.py compare samples/english.txt
```

### Analyze Symbol Entropy and Frequency
```bash
python main.py analyze samples/english.txt --top 25
```

### Run Scaling Benchmark
```bash
python main.py benchmark
```

---

## 6. Automated Unit Tests

Run the full automated test suite (35 unit and theory tests):
```bash
python -m unittest discover tests -v
```

Tests verify:
- **7.1 Round-trip losslessness**: Empty byte string, single byte, 1,000 repetitions, two symbols, all 256 byte values, multilingual text (English, Hindi, Japanese), long runs (RLE), LZW KwKwK edge cases, 15 randomized binary inputs, and sample datasets.
- **7.2 Theoretical properties**: Prefix-free property for Huffman and Shannon-Fano, Kraft sum $\sum 2^{-\ell} = 1.0$, Shannon entropy bounds $H \le L < H + 1$, CLRS textbook example (224 bits), Canonical Huffman length invariance, Shannon-Fano counter-example (87 vs 89 bits), and 200 randomized trials proving Huffman $\le$ Shannon-Fano.
- **7.3 Operational integrity**: Format detection, corrupt file rejection, and deterministic tie-breaking.

---

## 7. Experimental Results

Measured space saved on benchmark datasets:

| Algorithm | english.txt (2.2 KB) | gpl3_license.txt (34 KB) | python_source.txt (833 KB) | repetitive.txt (51 KB) |
|---|---|---|---|---|
| **Huffman** | 37.3% | 43.7% | 43.3% | 83.2% |
| **Canonical Huffman** | 42.4% | 44.3% | 43.4% | 83.2% |
| **Shannon-Fano** | 37.0% | 43.5% | 43.3% | 83.2% |
| **Word-level Huffman**| -40.9% | 54.1% | 60.2% | 99.4% |
| **LZW** | 40.7% | 62.4% | 62.4% | 95.9% |
| **RLE** | -96.5% | -94.5% | -52.4% | 84.6% |

### Key Observations:
1. **Canonical Huffman vs Huffman**: Canonical Huffman matches Huffman's bit lengths exactly, but achieves higher space savings on small files due to its compact 2-byte-per-symbol header ($15 + 2k$ bytes) compared to standard Huffman ($15 + 5k$ bytes).
2. **Shannon-Fano**: Top-down divide-and-conquer splits are suboptimal compared to Huffman's bottom-up greedy merges.
3. **Word-Level Huffman**: Suffers on small files due to vocabulary header overhead, but outperforms byte-level Huffman on large English text.
4. **LZW**: Surpasses single-byte Shannon entropy on large corpora by exploiting multi-character repeated substrings.
5. **RLE**: Expands natural text by ~95% where run lengths are 1, but excels on repetitive data.


