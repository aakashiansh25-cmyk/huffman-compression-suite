"""
Graphical interface for the Huffman compression tool.

    python gui.py

Tabs
    Try it          type any text and see its codes and encoded bits live
    Huffman tree    watch the greedy algorithm build the tree, merge by merge
    Compress files  compress / decompress real files and verify the result
"""

import filecmp
import os
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

from huffman import analyze, build_frequency_table, build_tree, compress_file, decompress_file, symbol_display

HERE = os.path.dirname(os.path.abspath(__file__))

# palette
BG = "#EEF1F4"
SURFACE = "#FFFFFF"
INK = "#1E2830"
MUTED = "#66727D"
LINE = "#C9D1D8"
TEAL = "#1F6F78"
TEAL_LIGHT = "#D6E9EB"
AMBER = "#E8A33D"
SLATE = "#3B4A5A"

DEFAULT_TEXT = "this is an example of a huffman tree"


def pick_font(candidates, size, weight="normal"):
    families = set(tkfont.families())
    for name in candidates:
        if name in families:
            return (name, size, weight)
    return ("TkDefaultFont", size, weight)


def fmt_size(n):
    if n < 1024:
        return f"{n} B"
    if n < 1024 ** 2:
        return f"{n / 1024:.2f} KB"
    return f"{n / 1024 ** 2:.2f} MB"


# ==========================================================================
# Tree canvas: draws a forest of subtrees (one per heap entry)
# ==========================================================================
class TreeCanvas(tk.Frame):
    LEAF_GAP = 46
    LEVEL_GAP = 64
    R = 17

    def __init__(self, master, fonts):
        super().__init__(master, bg=SURFACE)
        self.fonts = fonts
        self.canvas = tk.Canvas(self, bg=SURFACE, highlightthickness=0)
        xs = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        ys = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=xs.set, yscrollcommand=ys.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        # mouse wheel scrolling
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))
        self.canvas.bind("<Shift-MouseWheel>", lambda e: self.canvas.xview_scroll(int(-e.delta / 120), "units"))
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))

    def draw(self, forest, highlight=None):
        c = self.canvas
        c.delete("all")
        if not forest:
            c.create_text(30, 30, anchor="nw", text="Nothing to draw yet. Type some text in the Try it tab.",
                          fill=MUTED, font=self.fonts["body"])
            return

        pos = {}
        next_x = [40]

        def layout(node, depth):
            children = [ch for ch in (node.left, node.right) if ch is not None]
            if not children:
                x = next_x[0]
                next_x[0] += self.LEAF_GAP
            else:
                for ch in children:
                    layout(ch, depth + 1)
                x = sum(pos[id(ch)][0] for ch in children) / len(children)
            pos[id(node)] = (x, 40 + depth * self.LEVEL_GAP)

        for root in forest:
            layout(root, 0)
            next_x[0] += self.LEAF_GAP * 0.6  # gap between separate trees

        def edges(node):
            x1, y1 = pos[id(node)]
            for bit, ch in (("0", node.left), ("1", node.right)):
                if ch is None:
                    continue
                x2, y2 = pos[id(ch)]
                c.create_line(x1, y1, x2, y2, fill=LINE, width=2)
                mx, my = (x1 + x2) / 2, (y1 + y2) / 2
                c.create_text(mx + (-9 if bit == "0" else 9), my - 6, text=bit, fill=TEAL, font=self.fonts["small_bold"])
                edges(ch)

        def nodes(node):
            x, y = pos[id(node)]
            r = self.R
            if node.is_leaf():
                c.create_rectangle(x - r, y - r, x + r, y + r, fill=AMBER, outline="")
                label = symbol_display(node.symbol)
                if label == "space":
                    label = "␣"
                font = self.fonts["leaf"] if len(label) <= 2 else self.fonts["tiny"]
                c.create_text(x, y, text=label, fill=INK, font=font)
                c.create_text(x, y + r + 10, text=str(node.freq), fill=MUTED, font=self.fonts["tiny"])
            else:
                is_new = highlight is not None and node is highlight
                fill = TEAL if is_new else SLATE
                label = str(node.freq)
                rx = max(r, 6 + 3.6 * len(label))  # widen into a pill for big counts
                font = self.fonts["small_bold"] if len(label) <= 3 else self.fonts["tiny"]
                if is_new:
                    c.create_oval(x - rx - 5, y - r - 5, x + rx + 5, y + r + 5, fill=TEAL_LIGHT, outline="")
                c.create_oval(x - rx, y - r, x + rx, y + r, fill=fill, outline="")
                c.create_text(x, y, text=label, fill="white", font=font)
            for ch in (node.left, node.right):
                if ch is not None:
                    nodes(ch)

        for root in forest:
            edges(root)
        for root in forest:
            nodes(root)

        bbox = c.bbox("all")
        total_w = bbox[2] + 40
        c.configure(scrollregion=(0, 0, total_w, bbox[3] + 40))
        # when a single big tree is wider than the view, centre on its root
        view_w = c.winfo_width()
        if len(forest) == 1 and total_w > view_w > 1:
            root_x = pos[id(forest[0])][0]
            c.xview_moveto(max(0.0, (root_x - view_w / 2) / total_w))
        else:
            c.xview_moveto(0)


# ==========================================================================
# Main application
# ==========================================================================
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Huffman Compressor")
        self.geometry("1180x760")
        self.minsize(960, 620)
        self.configure(bg=BG)

        sans = ["Segoe UI", "Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
        mono = ["Consolas", "Menlo", "DejaVu Sans Mono", "Courier New", "Courier"]
        self.fonts = {
            "title": pick_font(sans, 17, "bold"),
            "h2": pick_font(sans, 12, "bold"),
            "body": pick_font(sans, 10),
            "small_bold": pick_font(sans, 9, "bold"),
            "tiny": pick_font(sans, 8),
            "leaf": pick_font(sans, 11, "bold"),
            "stat": pick_font(sans, 15, "bold"),
            "mono": pick_font(mono, 10),
        }
        self._style()

        # state shared between tabs
        self.data = DEFAULT_TEXT.encode()
        self.source_name = "typed text"
        self.steps = []
        self.step_index = 0
        self.playing = False
        self.file_path = None
        self.huf_path = None
        self.restored_path = None
        self._pending = None

        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=20, pady=(16, 6))
        tk.Label(header, text="Huffman Compressor", bg=BG, fg=INK, font=self.fonts["title"]).pack(side="left")
        tk.Label(header, text="Greedy prefix coding: frequent symbols get short codes, rare ones get long codes.",
                 bg=BG, fg=MUTED, font=self.fonts["body"]).pack(side="left", padx=14, pady=(5, 0))

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=20, pady=(4, 18))
        self._build_try_tab()
        self._build_tree_tab()
        self._build_file_tab()

        self.text_in.insert("1.0", DEFAULT_TEXT)
        self.refresh_all()

    # ------------------------------------------------------------------
    def _style(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", padding=(16, 7), font=self.fonts["body"], background=BG, foreground=MUTED)
        s.map("TNotebook.Tab", background=[("selected", SURFACE)], foreground=[("selected", INK)])
        s.configure("TFrame", background=SURFACE)
        s.configure("Treeview", font=self.fonts["body"], rowheight=24, background=SURFACE,
                    fieldbackground=SURFACE, foreground=INK, borderwidth=0)
        s.configure("Treeview.Heading", font=self.fonts["small_bold"], background=BG, foreground=INK, relief="flat")
        s.configure("Accent.TButton", font=self.fonts["small_bold"], background=TEAL, foreground="white",
                    padding=(14, 7), borderwidth=0)
        s.map("Accent.TButton", background=[("active", "#185A62"), ("disabled", LINE)])
        s.configure("Plain.TButton", font=self.fonts["body"], background=BG, foreground=INK, padding=(12, 6), borderwidth=0)
        s.map("Plain.TButton", background=[("active", LINE)])
        s.configure("Horizontal.TScale", background=SURFACE)

    def _stat_row(self, parent, items):
        """A row of big numbers with small labels underneath. Returns {key: label}."""
        row = tk.Frame(parent, bg=SURFACE)
        labels = {}
        for key, caption in items:
            cell = tk.Frame(row, bg=SURFACE)
            cell.pack(side="left", padx=(0, 34))
            v = tk.Label(cell, text="–", bg=SURFACE, fg=INK, font=self.fonts["stat"])
            v.pack(anchor="w")
            tk.Label(cell, text=caption, bg=SURFACE, fg=MUTED, font=self.fonts["tiny"]).pack(anchor="w")
            labels[key] = v
        return row, labels

    def _code_table(self, parent):
        frame = tk.Frame(parent, bg=SURFACE)
        cols = ("symbol", "freq", "prob", "len", "code")
        tv = ttk.Treeview(frame, columns=cols, show="headings")
        for col, text, w, anchor in (
            ("symbol", "Symbol", 70, "center"),
            ("freq", "Frequency", 85, "e"),
            ("prob", "Probability", 90, "e"),
            ("len", "Bits", 50, "center"),
            ("code", "Huffman code", 180, "w"),
        ):
            tv.heading(col, text=text, anchor=anchor)
            tv.column(col, width=w, anchor=anchor, stretch=(col == "code"))
        sb = ttk.Scrollbar(frame, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return frame, tv

    @staticmethod
    def _fill_table(tv, table):
        tv.delete(*tv.get_children())
        for r in table:
            tv.insert("", "end", values=(r["display"], r["freq"], f"{r['prob']:.4f}", r["length"], r["code"]))

    # ------------------------------------------------------------------
    # Tab 1: Try it
    # ------------------------------------------------------------------
    def _build_try_tab(self):
        tab = ttk.Frame(self.nb, padding=18)
        self.nb.add(tab, text="Try it")

        tk.Label(tab, text="Type or paste any text", bg=SURFACE, fg=INK, font=self.fonts["h2"]).pack(anchor="w")
        self.text_in = tk.Text(tab, height=4, wrap="word", font=self.fonts["mono"], bg=BG, fg=INK,
                               relief="flat", padx=10, pady=8, insertbackground=INK)
        self.text_in.pack(fill="x", pady=(6, 14))
        self.text_in.bind("<<Modified>>", self._on_text_change)

        row, self.try_stats = self._stat_row(tab, [
            ("chars", "bytes of input"),
            ("unique", "unique symbols"),
            ("ascii", "bits as 8-bit ASCII"),
            ("huff", "bits with Huffman"),
            ("avg", "average bits per symbol"),
            ("saved", "space saved (bits only)"),
        ])
        row.pack(anchor="w", pady=(0, 14))

        bar = tk.Frame(tab, bg=SURFACE)
        bar.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Button(bar, text="Watch the tree being built", style="Accent.TButton",
                   command=lambda: (self.use_text(), self.nb.select(1))).pack(side="left")
        for label, txt in (("Sample: abracadabra", "abracadabra"),
                           ("Sample: skewed", "aaaaaaaaaaaaaaaabbbbbbbbccccdde"),
                           ("Sample: all equal", "abcdefgh")):
            ttk.Button(bar, text=label, style="Plain.TButton",
                       command=lambda t=txt: self._set_text(t)).pack(side="left", padx=(8, 0))

        body = tk.Frame(tab, bg=SURFACE)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(1, weight=1)

        tk.Label(body, text="Code table", bg=SURFACE, fg=INK, font=self.fonts["h2"]).grid(row=0, column=0, sticky="w")
        tk.Label(body, text="Encoded bit stream (one code per input symbol)", bg=SURFACE, fg=INK,
                 font=self.fonts["h2"]).grid(row=0, column=1, sticky="w", padx=(18, 0))
        table_frame, self.try_table = self._code_table(body)
        table_frame.grid(row=1, column=0, sticky="nsew", pady=(6, 0))

        self.bits_out = tk.Text(body, wrap="word", font=self.fonts["mono"], bg=BG, fg=INK, relief="flat",
                                padx=10, pady=8, state="disabled")
        self.bits_out.grid(row=1, column=1, sticky="nsew", padx=(18, 0), pady=(6, 0))
        self.bits_out.tag_configure("alt", foreground=TEAL)

    def _set_text(self, txt):
        self.text_in.delete("1.0", "end")
        self.text_in.insert("1.0", txt)

    def _on_text_change(self, _event=None):
        self.text_in.edit_modified(False)
        if self._pending:
            self.after_cancel(self._pending)
        self._pending = self.after(250, self.use_text)

    def use_text(self):
        self._pending = None
        txt = self.text_in.get("1.0", "end-1c")
        self.data = txt.encode("utf-8")
        self.source_name = "typed text"
        self.refresh_all()

    def refresh_try(self):
        data = self.data if self.source_name == "typed text" else self.text_in.get("1.0", "end-1c").encode("utf-8")
        s = analyze(data)
        n = s["original_size"]
        self.try_stats["chars"].config(text=f"{n:,}")
        self.try_stats["unique"].config(text=f"{s['unique_symbols']}")
        self.try_stats["ascii"].config(text=f"{n * 8:,}")
        self.try_stats["huff"].config(text=f"{s['encoded_bits']:,}")
        self.try_stats["avg"].config(text=f"{s['avg_code_length']:.2f}")
        saved = (1 - s["encoded_bits"] / (n * 8)) * 100 if n else 0
        self.try_stats["saved"].config(text=f"{saved:.1f}%")
        self._fill_table(self.try_table, s["table"])

        codes = {r["symbol"]: r["code"] for r in s["table"]}
        self.bits_out.config(state="normal")
        self.bits_out.delete("1.0", "end")
        limit = 4000
        for i, b in enumerate(data[:limit]):
            self.bits_out.insert("end", codes[b] + " ", "alt" if i % 2 else ())
        if len(data) > limit:
            self.bits_out.insert("end", f"\n… showing the first {limit:,} symbols")
        self.bits_out.config(state="disabled")

    # ------------------------------------------------------------------
    # Tab 2: Huffman tree, step by step
    # ------------------------------------------------------------------
    def _build_tree_tab(self):
        tab = ttk.Frame(self.nb, padding=18)
        self.nb.add(tab, text="Huffman tree")

        top = tk.Frame(tab, bg=SURFACE)
        top.pack(fill="x")
        self.tree_source = tk.Label(top, text="", bg=SURFACE, fg=MUTED, font=self.fonts["body"])
        self.tree_source.pack(side="left")
        legend = tk.Frame(top, bg=SURFACE)
        legend.pack(side="right")
        for color, text in ((AMBER, "symbol (count below)"), (SLATE, "merged node (total count)"),
                            (TEAL, "node created in this step")):
            tk.Label(legend, text="■", fg=color, bg=SURFACE, font=self.fonts["h2"]).pack(side="left")
            tk.Label(legend, text=text, fg=MUTED, bg=SURFACE, font=self.fonts["tiny"]).pack(side="left", padx=(2, 12))

        self.step_label = tk.Label(tab, text="", bg=SURFACE, fg=INK, font=self.fonts["h2"], anchor="w", justify="left",
                                   wraplength=1080, height=2)
        self.step_label.pack(fill="x", pady=(10, 2))
        self.heap_label = tk.Label(tab, text="", bg=SURFACE, fg=MUTED, font=self.fonts["mono"], anchor="w",
                                   justify="left", wraplength=1080)
        self.heap_label.pack(fill="x", pady=(0, 8))

        controls = tk.Frame(tab, bg=SURFACE)
        controls.pack(fill="x", pady=(0, 10))
        ttk.Button(controls, text="Start", style="Plain.TButton", command=lambda: self.goto_step(0)).pack(side="left")
        ttk.Button(controls, text="Previous", style="Plain.TButton",
                   command=lambda: self.goto_step(self.step_index - 1)).pack(side="left", padx=(6, 0))
        ttk.Button(controls, text="Next merge", style="Accent.TButton",
                   command=lambda: self.goto_step(self.step_index + 1)).pack(side="left", padx=(6, 0))
        self.play_btn = ttk.Button(controls, text="Play", style="Plain.TButton", command=self.toggle_play)
        self.play_btn.pack(side="left", padx=(6, 0))
        ttk.Button(controls, text="Final tree", style="Plain.TButton",
                   command=lambda: self.goto_step(len(self.steps))).pack(side="left", padx=(6, 0))
        self.slider = ttk.Scale(controls, from_=0, to=1, orient="horizontal",
                                command=lambda v: self.goto_step(int(round(float(v))), from_slider=True))
        self.slider.pack(side="left", fill="x", expand=True, padx=(16, 0))

        self.tree_canvas = TreeCanvas(tab, self.fonts)
        self.tree_canvas.pack(fill="both", expand=True)

    def refresh_tree(self):
        self.playing = False
        self.play_btn.config(text="Play")
        freq = build_frequency_table(self.data)
        root, self.steps = build_tree(freq, record_steps=True)

        # leaves in the order they first enter the min-heap
        leaves = {}

        def collect(n):
            if n is None:
                return
            if n.is_leaf():
                leaves[n.symbol] = n
            collect(n.left)
            collect(n.right)

        collect(root)
        self.initial = [leaves[s] for s, _ in sorted(freq.items(), key=lambda x: (x[1], x[0]))]
        self.slider.configure(to=max(1, len(self.steps)))
        label = self.source_name
        self.tree_source.config(text=f"Showing: {label}  ({len(freq)} unique symbols, {len(self.steps)} merges)")
        self.goto_step(len(self.steps) if len(freq) > 60 else 0)

    def forest_at(self, k):
        forest = list(self.initial)
        for a, b, parent in self.steps[:k]:
            idx = min(i for i, t in enumerate(forest) if t is a or t is b)
            forest = [t for t in forest if t is not a and t is not b]
            forest.insert(min(idx, len(forest)), parent)
        return forest

    def goto_step(self, k, from_slider=False):
        k = max(0, min(k, len(self.steps)))
        self.step_index = k
        if not from_slider:
            self.slider.set(k)
        forest = self.forest_at(k)
        highlight = self.steps[k - 1][2] if k > 0 else None

        if not self.steps and not self.initial:
            self.step_label.config(text="No input.")
        elif k == 0:
            self.step_label.config(
                text=f"Step 0 of {len(self.steps)}: every symbol starts as its own tree in a min-heap, keyed by frequency.")
        else:
            a, b, p = self.steps[k - 1]
            name = lambda n: f"'{symbol_display(n.symbol)}' ({n.freq})" if n.is_leaf() else f"node ({n.freq})"
            if b is None:
                msg = f"Only one unique symbol, so it gets a parent and the code 0."
            else:
                msg = f"Take the two smallest: {name(a)} + {name(b)}  →  new node ({p.freq})"
            if k == len(self.steps):
                msg += "\nDone: one tree left. Read each code from the root: left edge = 0, right edge = 1."
            self.step_label.config(text=f"Step {k} of {len(self.steps)}: {msg}")

        heap = sorted(forest, key=lambda n: n.freq)
        shown = ", ".join(str(n.freq) for n in heap[:40]) + (" …" if len(heap) > 40 else "")
        self.heap_label.config(text=f"Heap now holds {len(heap)} tree(s) with counts: [{shown}]")
        self.tree_canvas.draw(forest, highlight)

    def toggle_play(self):
        self.playing = not self.playing
        self.play_btn.config(text="Pause" if self.playing else "Play")
        if self.playing:
            if self.step_index >= len(self.steps):
                self.goto_step(0)
            self._tick()

    def _tick(self):
        if not self.playing:
            return
        if self.step_index >= len(self.steps):
            self.playing = False
            self.play_btn.config(text="Play")
            return
        self.goto_step(self.step_index + 1)
        self.after(700, self._tick)

    # ------------------------------------------------------------------
    # Tab 3: Files
    # ------------------------------------------------------------------
    def _build_file_tab(self):
        tab = ttk.Frame(self.nb, padding=18)
        self.nb.add(tab, text="Compress files")

        bar = tk.Frame(tab, bg=SURFACE)
        bar.pack(fill="x")
        ttk.Button(bar, text="Choose a file…", style="Plain.TButton", command=self.choose_file).pack(side="left")
        self.compress_btn = ttk.Button(bar, text="Compress", style="Accent.TButton", command=self.do_compress,
                                       state="disabled")
        self.compress_btn.pack(side="left", padx=(8, 0))
        self.decompress_btn = ttk.Button(bar, text="Decompress", style="Accent.TButton", command=self.do_decompress,
                                         state="disabled")
        self.decompress_btn.pack(side="left", padx=(8, 0))
        self.verify_btn = ttk.Button(bar, text="Verify", style="Accent.TButton", command=self.do_verify,
                                     state="disabled")
        self.verify_btn.pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="Open a .huf file…", style="Plain.TButton", command=self.open_huf).pack(side="left", padx=(20, 0))
        ttk.Button(bar, text="Show this file's tree", style="Plain.TButton", command=self.show_file_tree).pack(side="left", padx=(8, 0))

        self.file_label = tk.Label(tab, text="No file chosen. Try one from the samples folder.", bg=SURFACE, fg=MUTED,
                                   font=self.fonts["body"], anchor="w")
        self.file_label.pack(fill="x", pady=(10, 12))

        row, self.file_stats = self._stat_row(tab, [
            ("orig", "original size"),
            ("comp", "compressed size"),
            ("saved", "space saved"),
            ("avg", "bits per symbol (ASCII uses 8)"),
            ("ent", "entropy, the theoretical minimum"),
            ("eff", "coding efficiency"),
        ])
        row.pack(anchor="w")

        self.size_bar = tk.Canvas(tab, height=54, bg=SURFACE, highlightthickness=0)
        self.size_bar.pack(fill="x", pady=(12, 12))

        body = tk.Frame(tab, bg=SURFACE)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(1, weight=1)
        tk.Label(body, text="Code table", bg=SURFACE, fg=INK, font=self.fonts["h2"]).grid(row=0, column=0, sticky="w")
        tk.Label(body, text="Activity", bg=SURFACE, fg=INK, font=self.fonts["h2"]).grid(row=0, column=1, sticky="w", padx=(18, 0))
        tf, self.file_table = self._code_table(body)
        tf.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        self.log = tk.Text(body, wrap="word", font=self.fonts["mono"], bg=BG, fg=INK, relief="flat",
                           padx=10, pady=8, state="disabled", height=8)
        self.log.grid(row=1, column=1, sticky="nsew", padx=(18, 0), pady=(6, 0))
        self.log.tag_configure("ok", foreground=TEAL)
        self.log.tag_configure("bad", foreground="#B3261E")

    def write_log(self, msg, tag=()):
        self.log.config(state="normal")
        self.log.insert("end", msg + "\n", tag)
        self.log.see("end")
        self.log.config(state="disabled")

    def _draw_size_bar(self, orig, comp):
        c = self.size_bar
        c.delete("all")
        c.update_idletasks()
        w = max(c.winfo_width(), 400) - 160
        for i, (label, val, color) in enumerate((("Original", orig, LINE), ("Compressed", comp, TEAL))):
            y = 6 + i * 24
            length = w * (val / orig) if orig else 0
            c.create_text(0, y + 9, anchor="w", text=label, fill=MUTED, font=self.fonts["tiny"])
            c.create_rectangle(80, y, 80 + max(length, 2), y + 18, fill=color, outline="")
            c.create_text(88 + length, y + 9, anchor="w", text=fmt_size(val), fill=INK, font=self.fonts["small_bold"])

    def _show_file_stats(self, s):
        self.file_stats["orig"].config(text=fmt_size(s["original_size"]))
        self.file_stats["comp"].config(text=fmt_size(s["compressed_size"]))
        self.file_stats["saved"].config(text=f"{s['space_saved']:.1f}%")
        self.file_stats["avg"].config(text=f"{s['avg_code_length']:.3f}")
        self.file_stats["ent"].config(text=f"{s['entropy']:.3f}")
        self.file_stats["eff"].config(text=f"{s['efficiency']:.1f}%")
        self._fill_table(self.file_table, s["table"])
        self._draw_size_bar(s["original_size"], s["compressed_size"])

    def choose_file(self):
        path = filedialog.askopenfilename(initialdir=os.path.join(HERE, "samples"), title="Choose a file to compress")
        if not path:
            return
        self.file_path = path
        self.huf_path = path + ".huf"
        base, ext = os.path.splitext(path)
        self.restored_path = f"{base}_restored{ext}"
        size = os.path.getsize(path)
        self.file_label.config(text=f"{path}   ({fmt_size(size)})", fg=INK)
        with open(path, "rb") as f:
            s = analyze(f.read())
        self._show_file_stats(s)
        self.compress_btn.config(state="normal")
        self.decompress_btn.config(state="disabled")
        self.verify_btn.config(state="disabled")
        self.write_log(f"Loaded {os.path.basename(path)} ({fmt_size(size)}, {s['unique_symbols']} unique symbols)")

    def do_compress(self):
        try:
            s = compress_file(self.file_path, self.huf_path)
        except OSError as e:
            messagebox.showerror("Could not compress", str(e))
            return
        self._show_file_stats(s)
        self.write_log(f"Compressed in {s['compress_time'] * 1000:.1f} ms → {os.path.basename(self.huf_path)} "
                       f"({fmt_size(s['compressed_size'])})", "ok")
        self.decompress_btn.config(state="normal")

    def do_decompress(self):
        try:
            r = decompress_file(self.huf_path, self.restored_path)
        except (OSError, ValueError) as e:
            messagebox.showerror("Could not decompress", str(e))
            return
        self.write_log(f"Decompressed in {r['decompress_time'] * 1000:.1f} ms → {os.path.basename(self.restored_path)}", "ok")
        if self.file_path:
            self.verify_btn.config(state="normal")

    def do_verify(self):
        same = filecmp.cmp(self.file_path, self.restored_path, shallow=False)
        if same:
            self.write_log("Verified: the restored file is byte-for-byte identical to the original.", "ok")
        else:
            self.write_log("Mismatch: the restored file differs from the original.", "bad")

    def open_huf(self):
        path = filedialog.askopenfilename(initialdir=os.path.join(HERE, "samples"), title="Open a compressed file",
                                          filetypes=[("Huffman files", "*.huf"), ("All files", "*.*")])
        if not path:
            return
        self.huf_path = path
        stem = path[:-4] if path.endswith(".huf") else path + ".out"
        base, ext = os.path.splitext(stem)
        self.restored_path = f"{base}_restored{ext}"
        self.file_path = stem if os.path.exists(stem) else None
        self.file_label.config(text=f"{path}   ({fmt_size(os.path.getsize(path))})", fg=INK)
        self.compress_btn.config(state="disabled")
        self.decompress_btn.config(state="normal")
        self.verify_btn.config(state="disabled")
        self.write_log(f"Opened {os.path.basename(path)}. Click Decompress to restore it.")

    def show_file_tree(self):
        if not self.file_path:
            messagebox.showinfo("No file", "Choose a file first.")
            return
        with open(self.file_path, "rb") as f:
            self.data = f.read()
        self.source_name = os.path.basename(self.file_path)
        self.refresh_tree()
        self.nb.select(1)

    # ------------------------------------------------------------------
    def refresh_all(self):
        self.refresh_try()
        self.refresh_tree()


if __name__ == "__main__":
    App().mainloop()
