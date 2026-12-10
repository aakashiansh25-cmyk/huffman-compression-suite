/**
 * Huffman Compression Suite Frontend Application
 * Pure Vanilla JavaScript & SVG (Zero external dependencies)
 */

const App = (() => {
  // Application State
  const state = {
    samples: [],
    playgroundData: null,
    mergeSteps: [],
    currentStepIndex: 0,
    playInterval: null,
    selectedCompareSample: "",
    compareFile: null,
    fileToCompress: null,
    fileToDecompress: null,
  };

  // -------------------------------------------------------------------------
  // Initialization & Tab Navigation
  // -------------------------------------------------------------------------
  function init() {
    setupTabs();
    setupDropZones();
    loadSampleList();
    // Load default preset on startup
    loadPreset("abracadabra");
  }

  function setupTabs() {
    const tabBtns = document.querySelectorAll(".tab-btn");
    tabBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        tabBtns.forEach((b) => b.classList.remove("active"));
        document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
        btn.classList.add("active");
        const targetId = btn.getAttribute("data-tab");
        const targetContent = document.getElementById(targetId);
        if (targetContent) targetContent.classList.add("active");
      });
    });
  }

  function setupDropZones() {
    const compZone = document.getElementById("compress-dropzone");
    const decompZone = document.getElementById("decompress-dropzone");

    ["dragenter", "dragover"].forEach((evt) => {
      compZone.addEventListener(evt, (e) => {
        e.preventDefault();
        compZone.classList.add("dragover");
      });
      decompZone.addEventListener(evt, (e) => {
        e.preventDefault();
        decompZone.classList.add("dragover");
      });
    });

    ["dragleave", "drop"].forEach((evt) => {
      compZone.addEventListener(evt, (e) => {
        e.preventDefault();
        compZone.classList.remove("dragover");
      });
      decompZone.addEventListener(evt, (e) => {
        e.preventDefault();
        decompZone.classList.remove("dragover");
      });
    });

    compZone.addEventListener("drop", (e) => {
      if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        handleFileToCompress(e.dataTransfer.files[0]);
      }
    });

    decompZone.addEventListener("drop", (e) => {
      if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        handleFileToDecompress(e.dataTransfer.files[0]);
      }
    });
  }

  async function loadSampleList() {
    try {
      const res = await fetch("/api/samples");
      const list = await res.json();
      state.samples = list;

      const pSel = document.getElementById("sample-select-playground");
      const cSel = document.getElementById("compare-sample-select");

      list.forEach((s) => {
        const opt1 = document.createElement("option");
        opt1.value = s.filename;
        opt1.textContent = s.label;
        pSel.appendChild(opt1);

        const opt2 = document.createElement("option");
        opt2.value = s.filename;
        opt2.textContent = s.label;
        cSel.appendChild(opt2);
      });
    } catch (err) {
      console.error("Error fetching samples:", err);
    }
  }

  // -------------------------------------------------------------------------
  // Playground Tab
  // -------------------------------------------------------------------------
  const PRESETS = {
    abracadabra: "abracadabra",
    skewed: "a".repeat(50) + "b".repeat(20) + "c".repeat(10) + "d".repeat(5) + "e".repeat(2) + "f",
    all_equal: "abcdefgh".repeat(10),
  };

  function loadPreset(key) {
    if (PRESETS[key]) {
      document.getElementById("playground-text").value = PRESETS[key];
      analyzePlayground();
    }
  }

  async function loadSampleIntoPlayground(fn) {
    if (!fn) return;
    try {
      const res = await fetch(`/api/samples/${encodeURIComponent(fn)}`);
      const data = await res.json();
      if (data.text) {
        document.getElementById("playground-text").value = data.text;
        analyzePlayground();
      }
    } catch (err) {
      alert("Failed to load sample: " + err.message);
    }
  }

  async function analyzePlayground() {
    const text = document.getElementById("playground-text").value;
    if (!text) {
      alert("Please enter text or choose a preset.");
      return;
    }

    try {
      const res = await fetch("/api/huffman", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const data = await res.json();
      if (data.error) {
        alert(data.error);
        return;
      }
      state.playgroundData = data;
      renderPlayground(data);

      // Load steps into Tree Builder
      state.mergeSteps = data.merge_steps || [];
      initTreeBuilder();
    } catch (err) {
      alert("Error analyzing text: " + err.message);
    }
  }

  function renderPlayground(data) {
    const st = data.statistics;
    document.getElementById("stat-ascii-bits").textContent = `${st.ascii_bits.toLocaleString()} b`;
    document.getElementById("stat-total-bytes").textContent = `${st.total_bytes.toLocaleString()} bytes`;
    document.getElementById("stat-huffman-bits").textContent = `${st.huffman_bits.toLocaleString()} b`;
    document.getElementById("stat-saved-pct").textContent = `${st.space_saved_pct}% saved`;
    document.getElementById("stat-avg-bits").textContent = st.avg_bits_per_symbol;
    document.getElementById("stat-efficiency").textContent = `${st.efficiency_pct}%`;
    // Code Table
    const tbody = document.getElementById("code-table-body");
    tbody.innerHTML = "";
    data.code_table.forEach((row) => {
      const tr = document.createElement("tr");
      tr.id = `row-sym-${row.symbol}`;
      tr.innerHTML = `
        <td><span class="symbol-badge">${escapeHtml(row.label)}</span></td>
        <td><strong>${row.freq}</strong></td>
        <td><span class="code-badge">${row.huffman_code}</span></td>
        <td>${row.huffman_len} ${row.huffman_len === 1 ? "bit" : "bits"}</td>
      `;
      tr.addEventListener("mouseenter", () => highlightSymbolInBitstream(row.symbol));
      tr.addEventListener("mouseleave", () => clearBitstreamHighlights());
      tbody.appendChild(tr);
    });

    // Bitstream
    const bitBox = document.getElementById("bitstream-container");
    bitBox.innerHTML = "";
    const tokens = data.bitstream_tokens || [];
    tokens.forEach((tok) => {
      const span = document.createElement("span");
      span.className = "bit-chunk";
      span.textContent = tok.code;
      span.title = `Symbol: ${tok.label} | Code: ${tok.code}`;
      span.dataset.symbol = tok.symbol;
      span.addEventListener("mouseenter", () => highlightTableRow(tok.symbol));
      span.addEventListener("mouseleave", () => clearTableHighlights());
      bitBox.appendChild(span);
    });

    const info = document.getElementById("bitstream-info");
    if (data.is_stream_truncated) {
      info.textContent = `Showing first ${tokens.length} encoded characters of ${st.total_bytes} bytes.`;
    } else {
      info.textContent = `Showing full bitstream (${tokens.length} characters). Hover any code to link with table.`;
    }
  }

  function highlightSymbolInBitstream(sym) {
    document.querySelectorAll(`.bit-chunk[data-symbol="${sym}"]`).forEach((el) => {
      el.classList.add("active");
    });
  }

  function clearBitstreamHighlights() {
    document.querySelectorAll(".bit-chunk.active").forEach((el) => {
      el.classList.remove("active");
    });
  }

  function highlightTableRow(sym) {
    clearTableHighlights();
    const row = document.getElementById(`row-sym-${sym}`);
    if (row) {
      row.classList.add("highlighted-row");
      row.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }

  function clearTableHighlights() {
    document.querySelectorAll("tr.highlighted-row").forEach((el) => {
      el.classList.remove("highlighted-row");
    });
  }

  function sendPlaygroundToTree() {
    const tabBtn = document.querySelector('[data-tab="tab-tree"]');
    if (tabBtn) tabBtn.click();
  }

  // -------------------------------------------------------------------------
  // Tree Builder Tab
  // -------------------------------------------------------------------------
  function initTreeBuilder() {
    const steps = state.mergeSteps;
    const slider = document.getElementById("tree-slider");
    slider.max = Math.max(0, steps.length - 1);
    slider.value = 0;
    state.currentStepIndex = 0;
    renderCurrentTreeStep();
  }

  function treeFirst() {
    state.currentStepIndex = 0;
    syncTreeSlider();
    renderCurrentTreeStep();
  }

  function treePrev() {
    if (state.currentStepIndex > 0) {
      state.currentStepIndex--;
      syncTreeSlider();
      renderCurrentTreeStep();
    }
  }

  function treeNext() {
    if (state.currentStepIndex < state.mergeSteps.length - 1) {
      state.currentStepIndex++;
      syncTreeSlider();
      renderCurrentTreeStep();
    } else if (state.playInterval) {
      treePlayToggle(); // Stop autoplay at end
    }
  }

  function treeFinal() {
    state.currentStepIndex = Math.max(0, state.mergeSteps.length - 1);
    syncTreeSlider();
    renderCurrentTreeStep();
  }

  function treeSeek(val) {
    state.currentStepIndex = parseInt(val, 10);
    renderCurrentTreeStep();
  }

  function syncTreeSlider() {
    document.getElementById("tree-slider").value = state.currentStepIndex;
  }

  function treePlayToggle() {
    const btn = document.getElementById("tree-play-btn");
    if (state.playInterval) {
      clearInterval(state.playInterval);
      state.playInterval = null;
      btn.textContent = "▶ Play";
      btn.classList.replace("btn-secondary", "btn-primary");
    } else {
      if (state.currentStepIndex >= state.mergeSteps.length - 1) {
        state.currentStepIndex = 0;
        syncTreeSlider();
      }
      btn.textContent = "⏸ Pause";
      btn.classList.replace("btn-primary", "btn-secondary");
      state.playInterval = setInterval(() => {
        treeNext();
      }, 1000);
    }
  }

  function renderCurrentTreeStep() {
    const steps = state.mergeSteps;
    if (!steps || steps.length === 0) return;

    const step = steps[state.currentStepIndex];
    document.getElementById("tree-step-label").textContent = `Step ${state.currentStepIndex} of ${steps.length - 1}`;
    document.getElementById("tree-step-desc").textContent = step.description;

    // Render Heap Chips
    const heapContainer = document.getElementById("heap-chips-container");
    heapContainer.innerHTML = "";

    const heapItems = step.heap || [];
    heapItems.forEach((item, idx) => {
      const chip = document.createElement("div");
      chip.className = "heap-chip";
      // Outline the first two items in the heap if there's a subsequent merge
      if (state.currentStepIndex < steps.length - 1 && (idx === 0 || idx === 1)) {
        chip.classList.add("outlined-min");
      }
      chip.innerHTML = `<span>${escapeHtml(item.label)}</span> <span>(${item.freq})</span>`;
      heapContainer.appendChild(chip);
    });

    // Render SVG Forest / Tree
    renderSvgForest(heapItems);
  }

  function renderSvgForest(heapItems) {
    const svg = document.getElementById("tree-svg");
    svg.innerHTML = "";

    if (!heapItems || heapItems.length === 0) return;

    // Layout each subtree side by side
    const PADDING_X = 30;
    const PADDING_Y = 40;
    const NODE_RADIUS = 18;
    const LEVEL_HEIGHT = 65;

    // Helper: compute leaf count & subtree bounding width
    function getLeafCount(node) {
      if (!node) return 0;
      if (node.is_leaf || (!node.left && !node.right)) return 1;
      return getLeafCount(node.left) + getLeafCount(node.right);
    }

    let currentX = PADDING_X;
    const leafGap = 42;

    heapItems.forEach((item) => {
      const rootNode = item.tree;
      const leafCount = Math.max(1, getLeafCount(rootNode));
      const treeWidth = leafCount * leafGap;

      // Assign coordinate positions
      let nextLeafX = currentX;

      function layoutNode(node, depth) {
        if (!node) return;
        if (node.is_leaf || (!node.left && !node.right)) {
          node.x = nextLeafX + leafGap / 2;
          node.y = PADDING_Y + depth * LEVEL_HEIGHT;
          nextLeafX += leafGap;
        } else {
          layoutNode(node.left, depth + 1);
          layoutNode(node.right, depth + 1);
          const leftX = node.left ? node.left.x : nextLeafX;
          const rightX = node.right ? node.right.x : nextLeafX;
          node.x = (leftX + rightX) / 2;
          node.y = PADDING_Y + depth * LEVEL_HEIGHT;
        }
      }

      layoutNode(rootNode, 0);

      // Draw Subtree Lines & Nodes
      function drawSubtree(node) {
        if (!node) return;

        // Draw branch to left
        if (node.left) {
          drawLine(svg, node.x, node.y, node.left.x, node.left.y, "0");
          drawSubtree(node.left);
        }
        // Draw branch to right
        if (node.right) {
          drawLine(svg, node.x, node.y, node.right.x, node.right.y, "1");
          drawSubtree(node.right);
        }

        // Draw node circle & text
        drawNode(svg, node, NODE_RADIUS);
      }

      drawSubtree(rootNode);

      currentX += treeWidth + 30;
    });

    svg.setAttribute("width", Math.max(800, currentX + PADDING_X));
  }

  function drawLine(svg, x1, y1, x2, y2, label) {
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", x1);
    line.setAttribute("y1", y1);
    line.setAttribute("x2", x2);
    line.setAttribute("y2", y2);
    line.setAttribute("stroke", "#cbd5e1");
    line.setAttribute("stroke-width", "2");
    svg.appendChild(line);

    // Label '0' or '1'
    const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
    text.setAttribute("class", "tree-edge-label");
    text.setAttribute("x", (x1 + x2) / 2 + (label === "0" ? -8 : 8));
    text.setAttribute("y", (y1 + y2) / 2);
    text.setAttribute("fill", "#64748b");
    text.setAttribute("font-size", "11px");
    text.setAttribute("font-weight", "bold");
    text.setAttribute("text-anchor", "middle");
    text.textContent = label;
    svg.appendChild(text);
  }

  function drawNode(svg, node, r) {
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");

    const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    circle.setAttribute("cx", node.x);
    circle.setAttribute("cy", node.y);
    circle.setAttribute("r", r);

    if (node.is_leaf) {
      circle.setAttribute("fill", "#d97706"); // Amber for symbols
      circle.setAttribute("stroke", "#b45309");
    } else {
      circle.setAttribute("fill", "#0284c7"); // Teal for internal parents
      circle.setAttribute("stroke", "#0369a1");
    }
    circle.setAttribute("stroke-width", "2");
    g.appendChild(circle);

    const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
    text.setAttribute("class", "tree-node-label");
    text.setAttribute("x", node.x);
    text.setAttribute("y", node.y + 4);
    text.setAttribute("fill", "#ffffff");
    text.setAttribute("font-size", node.is_leaf ? "11px" : "12px");
    text.setAttribute("font-weight", "bold");
    text.setAttribute("text-anchor", "middle");
    text.textContent = node.is_leaf ? (node.label || node.freq) : node.freq;
    g.appendChild(text);

    // If leaf, display symbol frequency right below
    if (node.is_leaf) {
      const sub = document.createElementNS("http://www.w3.org/2000/svg", "text");
      sub.setAttribute("class", "tree-frequency-label");
      sub.setAttribute("x", node.x);
      sub.setAttribute("y", node.y + r + 14);
      sub.setAttribute("fill", "#64748b");
      sub.setAttribute("font-size", "10px");
      sub.setAttribute("text-anchor", "middle");
      sub.textContent = `f=${node.freq}`;
      g.appendChild(sub);
    }

    svg.appendChild(g);
  }

  // -------------------------------------------------------------------------
  // Compare Algorithms Tab
  // -------------------------------------------------------------------------
  function selectCompareSample(val) {
    state.selectedCompareSample = val;
    state.compareFile = null;
    document.getElementById("compare-file-input").value = "";
  }

  function uploadCompareFile(file) {
    state.compareFile = file;
    state.selectedCompareSample = "";
    document.getElementById("compare-sample-select").value = "";
  }

  async function runComparison() {
    const btn = document.querySelector("#tab-compare button.btn-primary");
    const origText = btn ? btn.textContent : "";
    if (btn) {
      btn.textContent = "Comparing all algorithms...";
      btn.disabled = true;
    }

    let payload = {};
    let isFormData = false;

    if (state.compareFile) {
      const fd = new FormData();
      fd.append("file", state.compareFile);
      payload = fd;
      isFormData = true;
    } else if (state.selectedCompareSample) {
      payload = JSON.stringify({ sample: state.selectedCompareSample });
    } else {
      const text = document.getElementById("playground-text").value || "abracadabra";
      payload = JSON.stringify({ text });
    }

    try {
      const res = await fetch("/api/compare", {
        method: "POST",
        headers: isFormData ? {} : { "Content-Type": "application/json" },
        body: payload,
      });
      const data = await res.json();
      if (data.error) {
        alert(data.error);
        return;
      }
      renderComparison(data);
    } catch (err) {
      alert("Comparison failed: " + err.message);
    } finally {
      if (btn) {
        btn.textContent = origText;
        btn.disabled = false;
      }
    }
  }

  function renderComparison(data) {
    const visibleAlgorithms = new Set(["Huffman Coding", "Word-level Huffman", "LZW", "Run-Length Encoding (RLE)"]);
    data.results = (data.results || []).filter((r) => visibleAlgorithms.has(r.name));
    document.getElementById("compare-results-card").style.display = "block";

    // Results Table
    const tbody = document.getElementById("compare-table-body");
    tbody.innerHTML = "";

    data.results.forEach((r) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><strong>${escapeHtml(r.name)}</strong></td>
        <td>${escapeHtml(r.paradigm)}</td>
        <td><code>${escapeHtml(r.time_complexity)}</code></td>
        <td><small>${escapeHtml(r.header_info)}</small></td>
        <td><strong>${r.compressed_size.toLocaleString()} B</strong></td>
        <td><span style="color: ${r.space_saved_pct >= 0 ? 'var(--success)' : 'var(--danger)'}; font-weight:700;">${r.space_saved_pct}%</span></td>
        <td>${r.compress_time_ms} ms</td>
        <td>${r.decompress_time_ms} ms</td>
        <td>
          ${r.verified ? '<span class="badge-verified">&check; Matched</span>' : '<span class="badge-failed">&cross; Mismatch</span>'}
        </td>
      `;
      tbody.appendChild(tr);
    });

    // Draw Comparison Bar Chart
    drawCompareChart(data);

    // Observations
    const obsList = document.getElementById("compare-observations-list");
    obsList.innerHTML = "";
    (data.observations || []).forEach((obs) => {
      const li = document.createElement("li");
      li.textContent = obs;
      obsList.appendChild(li);
    });
  }

  function drawCompareChart(data) {
    const svg = document.getElementById("compare-svg-chart");
    svg.innerHTML = "";

    const width = svg.clientWidth || 800;
    const height = 300;
    const margin = { top: 30, right: 30, bottom: 60, left: 70 };
    const chartW = width - margin.left - margin.right;
    const chartH = height - margin.top - margin.bottom;

    const results = data.results;
    const origSize = data.original_size;
    const entropyBound = data.entropy_bound_bytes;

    const maxVal = Math.max(origSize, ...results.map((r) => r.compressed_size)) * 1.15 || 100;

    // Y Axis scale
    const yScale = (val) => chartH - (val / maxVal) * chartH;

    // Draw reference line: Original Size (Red)
    const origY = margin.top + yScale(origSize);
    drawRefLine(svg, margin.left, origY, margin.left + chartW, origY, "#ef4444", `Original (${origSize} B)`);

    // Draw reference line: Entropy Bound (Blue dashed)
    if (entropyBound > 0) {
      const entY = margin.top + yScale(entropyBound);
      drawRefLine(svg, margin.left, entY, margin.left + chartW, entY, "#0284c7", `Entropy Limit (${Math.round(entropyBound)} B)`, true);
    }

    // Bars
    const barW = Math.min(50, (chartW / results.length) * 0.65);
    const stepX = chartW / results.length;

    results.forEach((r, i) => {
      const x = margin.left + i * stepX + (stepX - barW) / 2;
      const barH = (r.compressed_size / maxVal) * chartH;
      const y = margin.top + chartH - barH;

      const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      rect.setAttribute("x", x);
      rect.setAttribute("y", y);
      rect.setAttribute("width", barW);
      rect.setAttribute("height", Math.max(2, barH));
      rect.setAttribute("fill", r.compressed_size <= origSize ? "#0284c7" : "#f59e0b");
      rect.setAttribute("rx", "4");
      svg.appendChild(rect);

      // Value label on bar
      const valText = document.createElementNS("http://www.w3.org/2000/svg", "text");
      valText.setAttribute("x", x + barW / 2);
      valText.setAttribute("y", y - 6);
      valText.setAttribute("text-anchor", "middle");
      valText.setAttribute("font-size", "11px");
      valText.setAttribute("font-weight", "bold");
      valText.setAttribute("fill", "#0f172a");
      valText.textContent = `${r.compressed_size} B`;
      svg.appendChild(valText);

      // X Label
      const lbl = document.createElementNS("http://www.w3.org/2000/svg", "text");
      lbl.setAttribute("x", x + barW / 2);
      lbl.setAttribute("y", margin.top + chartH + 20);
      lbl.setAttribute("text-anchor", "middle");
      lbl.setAttribute("font-size", "11px");
      lbl.setAttribute("fill", "#64748b");
      lbl.textContent = r.name.split(" ")[0];
      svg.appendChild(lbl);
    });
  }

  function drawRefLine(svg, x1, y1, x2, y2, color, label, dashed = false) {
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", x1);
    line.setAttribute("y1", y1);
    line.setAttribute("x2", x2);
    line.setAttribute("y2", y2);
    line.setAttribute("stroke", color);
    line.setAttribute("stroke-width", "1.5");
    if (dashed) line.setAttribute("stroke-dasharray", "4 4");
    svg.appendChild(line);

    const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
    txt.setAttribute("x", x2 - 6);
    txt.setAttribute("y", y1 - 4);
    txt.setAttribute("text-anchor", "end");
    txt.setAttribute("font-size", "10px");
    txt.setAttribute("font-weight", "bold");
    txt.setAttribute("fill", color);
    txt.textContent = label;
    svg.appendChild(txt);
  }

  // -------------------------------------------------------------------------
  // Compress Files Tab
  // -------------------------------------------------------------------------
  function handleFileToCompress(file) {
    if (!file) return;
    state.fileToCompress = file;
    document.getElementById("compress-file-name").textContent = `${file.name} (${file.size.toLocaleString()} bytes)`;
  }

  function handleFileToDecompress(file) {
    if (!file) return;
    state.fileToDecompress = file;
    document.getElementById("decompress-file-name").textContent = `${file.name} (${file.size.toLocaleString()} bytes)`;
  }

  async function executeCompress() {
    if (!state.fileToCompress) {
      alert("Please select a file to compress first.");
      return;
    }
    const algo = document.getElementById("compress-algo-select").value;
    const fd = new FormData();
    fd.append("file", state.fileToCompress);
    fd.append("algorithm", algo);

    const btn = document.getElementById("btn-do-compress");
    btn.textContent = "Compressing...";
    btn.disabled = true;

    try {
      const res = await fetch("/api/compress", {
        method: "POST",
        headers: { Accept: "application/json" },
        body: fd,
      });
      const data = await res.json();
      if (data.error) {
        alert(data.error);
        return;
      }

      // Display results card
      const resBox = document.getElementById("compress-result-box");
      resBox.style.display = "block";
      document.getElementById("res-orig-size").textContent = `${data.original_size.toLocaleString()} B`;
      document.getElementById("res-orig-sha").textContent = data.original_sha256.substring(0, 16) + "...";
      document.getElementById("res-comp-size").textContent = `${data.compressed_size.toLocaleString()} B`;
      document.getElementById("res-saved-pct").textContent = `${data.space_saved_pct}%`;
      document.getElementById("res-comp-time").textContent = `${data.time_ms} ms`;
      document.getElementById("res-comp-sha").textContent = data.compressed_sha256.substring(0, 16) + "...";

      // Download file automatically
      downloadBase64(data.compressed_b64, data.filename, "application/octet-stream");
    } catch (err) {
      alert("Compression error: " + err.message);
    } finally {
      btn.textContent = "Compress & Download";
      btn.disabled = false;
    }
  }

  async function executeDecompress() {
    if (!state.fileToDecompress) {
      alert("Please select a compressed file first.");
      return;
    }

    const fd = new FormData();
    fd.append("file", state.fileToDecompress);

    const btn = document.getElementById("btn-do-decompress");
    btn.textContent = "Decompressing...";
    btn.disabled = true;

    try {
      const res = await fetch("/api/decompress", {
        method: "POST",
        headers: { Accept: "application/json" },
        body: fd,
      });
      const data = await res.json();
      if (data.error) {
        alert(data.error);
        return;
      }

      const resBox = document.getElementById("decompress-result-box");
      resBox.style.display = "block";
      document.getElementById("res-dec-algo").textContent = `${data.algorithm_name} (${data.detected_algorithm})`;
      document.getElementById("res-dec-size").textContent = `${data.restored_size.toLocaleString()} B`;
      document.getElementById("res-dec-time").textContent = `${data.time_ms} ms`;
      document.getElementById("res-dec-sha").textContent = data.sha256.substring(0, 16) + "...";

      // Trigger restored file download
      downloadBase64(data.restored_b64, data.download_filename, "application/octet-stream");
    } catch (err) {
      alert("Decompression error: " + err.message);
    } finally {
      btn.textContent = "Decompress & Download";
      btn.disabled = false;
    }
  }

  function downloadBase64(b64, filename, mime) {
    const byteCharacters = atob(b64);
    const byteNumbers = new Array(byteCharacters.length);
    for (let i = 0; i < byteCharacters.length; i++) {
      byteNumbers[i] = byteCharacters.charCodeAt(i);
    }
    const byteArray = new Uint8Array(byteNumbers);
    const blob = new Blob([byteArray], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  // -------------------------------------------------------------------------
  // Benchmark Tab
  // -------------------------------------------------------------------------
  async function runBenchmark() {
    const btn = document.querySelector("#tab-benchmark button.btn-primary");
    const origText = btn ? btn.textContent : "";
    if (btn) {
      btn.textContent = "Running Benchmark (please wait ~5-8s)...";
      btn.disabled = true;
    }

    const resBox = document.getElementById("benchmark-results-box");
    resBox.style.display = "block";

    try {
      const res = await fetch("/api/benchmark", { method: "POST" });
      const data = await res.json();
      renderBenchmark(data);
    } catch (err) {
      alert("Benchmark failed: " + err.message);
    } finally {
      if (btn) {
        btn.textContent = origText;
        btn.disabled = false;
      }
    }
  }

  function renderBenchmark(data) {
    const tableHead = document.getElementById("bench-table-head");
    tableHead.innerHTML = "<th>Size (KB)</th>";
    const visibleKeys = new Set(["huffman", "word_huffman", "lzw", "rle"]);
    const algos = (data.algorithms || []).filter((a) => visibleKeys.has(a.key));
    data.algorithms = algos;
    algos.forEach((a) => {
      const th = document.createElement("th");
      th.textContent = `${a.name} (ms)`;
      tableHead.appendChild(th);
    });

    const tbody = document.getElementById("bench-table-body");
    tbody.innerHTML = "";
    data.results.forEach((row) => {
      const tr = document.createElement("tr");
      let html = `<td><strong>${row.size_kb} KB</strong></td>`;
      algos.forEach((a) => {
        const ar = row.algorithms[a.key];
        html += `<td>${ar ? ar.compress_time_ms : "-"} ms</td>`;
      });
      tr.innerHTML = html;
      tbody.appendChild(tr);
    });

    // Draw Line Charts
    drawLineChart("bench-time-svg", data, "compress_time_ms", "Time (ms)");
    drawLineChart("bench-saved-svg", data, "space_saved_pct", "Saved %");
  }

  function drawLineChart(svgId, data, metricKey, yAxisLabel) {
    const svg = document.getElementById(svgId);
    svg.innerHTML = "";

    const width = svg.clientWidth || 800;
    const height = 280;
    const margin = { top: 30, right: 120, bottom: 40, left: 60 };
    const chartW = width - margin.left - margin.right;
    const chartH = height - margin.top - margin.bottom;

    const sizes = data.sizes_kb;
    const algos = data.algorithms;

    // Determine Y Max
    let maxVal = 1;
    let minVal = 0;
    data.results.forEach((row) => {
      algos.forEach((a) => {
        const val = row.algorithms[a.key][metricKey];
        if (val > maxVal) maxVal = val;
        if (val < minVal) minVal = val;
      });
    });
    maxVal *= 1.15;

    const xScale = (size) => ((size - sizes[0]) / (sizes[sizes.length - 1] - sizes[0])) * chartW;
    const yScale = (val) => chartH - ((val - minVal) / (maxVal - minVal)) * chartH;

    // Palette for lines
    const colors = ["#0284c7", "#10b981", "#f59e0b", "#6366f1", "#ec4899", "#8b5cf6"];

    algos.forEach((a, aIdx) => {
      const color = colors[aIdx % colors.length];
      let pathD = "";

      data.results.forEach((row, rIdx) => {
        const x = margin.left + xScale(row.size_kb);
        const y = margin.top + yScale(row.algorithms[a.key][metricKey]);
        pathD += (rIdx === 0 ? "M" : "L") + `${x},${y} `;

        // Point dot
        const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        dot.setAttribute("cx", x);
        dot.setAttribute("cy", y);
        dot.setAttribute("r", "3.5");
        dot.setAttribute("fill", color);
        svg.appendChild(dot);
      });

      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", pathD);
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", color);
      path.setAttribute("stroke-width", "2");
      svg.appendChild(path);

      // Legend Item
      const legY = margin.top + aIdx * 20 + 10;
      const legLine = document.createElementNS("http://www.w3.org/2000/svg", "line");
      legLine.setAttribute("x1", margin.left + chartW + 15);
      legLine.setAttribute("y1", legY);
      legLine.setAttribute("x2", margin.left + chartW + 35);
      legLine.setAttribute("y2", legY);
      legLine.setAttribute("stroke", color);
      legLine.setAttribute("stroke-width", "2");
      svg.appendChild(legLine);

      const legTxt = document.createElementNS("http://www.w3.org/2000/svg", "text");
      legTxt.setAttribute("x", margin.left + chartW + 42);
      legTxt.setAttribute("y", legY + 3);
      legTxt.setAttribute("font-size", "10px");
      legTxt.setAttribute("fill", "#475569");
      legTxt.textContent = a.name.split(" ")[0];
      svg.appendChild(legTxt);
    });

    // X Axis Labels
    sizes.forEach((s) => {
      const x = margin.left + xScale(s);
      const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
      txt.setAttribute("x", x);
      txt.setAttribute("y", margin.top + chartH + 20);
      txt.setAttribute("font-size", "10px");
      txt.setAttribute("text-anchor", "middle");
      txt.setAttribute("fill", "#64748b");
      txt.textContent = `${s}K`;
      svg.appendChild(txt);
    });
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  return {
    init,
    loadPreset,
    loadSampleIntoPlayground,
    analyzePlayground,
    sendPlaygroundToTree,
    treeFirst,
    treePrev,
    treeNext,
    treeFinal,
    treeSeek,
    treePlayToggle,
    selectCompareSample,
    uploadCompareFile,
    runComparison,
    handleFileToCompress,
    handleFileToDecompress,
    executeCompress,
    executeDecompress,
    runBenchmark,
  };
})();

document.addEventListener("DOMContentLoaded", App.init);
