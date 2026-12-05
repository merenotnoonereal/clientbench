(function () {
  var D = window.CLIENTBENCH;
  if (!D || !document.getElementById("ranking")) return;

  var hwSel = document.getElementById("hardware");
  var metricSel = document.getElementById("metric");
  var showOverrides = document.getElementById("overrides");
  var tabs = document.getElementById("scene-tabs");

  var metrics = [
    { key: "avgFps", label: "Average FPS" },
    { key: "low1P99", label: "1% low (P99)" },
    { key: "low1Avg", label: "1% low (avg)" },
    { key: "low01", label: "0.1% low" },
    { key: "stuttersPerMin", label: "Stutters per minute", asc: true }
  ];
  var cols = [
    { key: "client", label: "Client" },
    { key: "avgFps", label: "Avg FPS", num: true },
    { key: "low1P99", label: "1% low (P99)", num: true },
    { key: "low1Avg", label: "1% low (avg)", num: true },
    { key: "low01", label: "0.1% low", num: true },
    { key: "stuttersPerMin", label: "Stutters/min", num: true, asc: true },
    { key: "runs", label: "Runs", num: true },
    { key: "parity", label: "Visuals" },
    { key: "raw", label: "Data" }
  ];
  var scene = D.scenes[0].id, sortKey = "avgFps", sortDir = -1;

  function fmt(n, d) { return n == null ? "-" : Number(n).toFixed(d == null ? 1 : d); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function find(list, id) { return list.filter(function (x) { return x.id === id; })[0] || {}; }
  function clientKey(r) { return r.client + "|" + r.clientVersion + "|" + (r.overrides ? 1 : 0); }
  function metric() { return find(metrics.map(function (m) { return { id: m.key, m: m }; }), metricSel.value).m; }
  function overlaps(a, b) { return a.avgFpsCI && b.avgFpsCI && a.avgFpsCI[0] <= b.avgFpsCI[1] && b.avgFpsCI[0] <= a.avgFpsCI[1]; }
  function clientCell(r) {
    return esc(r.client) +
      (r.selfMade ? '<span class="tag self" title="Made by this site\'s maintainer">maintainer\'s client</span>' : "") +
      (r.overrides ? '<span class="tag">overrides</span>' : "") +
      '<span class="sub">' + esc(r.clientVersion) + " | MC " + esc(r.mcVersion) + " | " + esc(r.loader || "") + "</span>";
  }

  function rowsFor(hw) {
    return D.results.filter(function (r) { return r.hardware === hw && (showOverrides.checked || !r.overrides); });
  }

  // Best result in a scene for the chosen metric, and whether it's a statistical tie.
  function sceneBest(rows, m) {
    var have = rows.filter(function (r) { return r[m.key] != null; });
    if (!have.length) return null;
    have.sort(function (a, b) { return m.asc ? a[m.key] - b[m.key] : b[m.key] - a[m.key]; });
    var best = have[0];
    var tied = m.key === "avgFps" && have.slice(1).some(function (r) { return overlaps(r, best); });
    return { row: best, tied: tied };
  }
  function ratio(r, best, m) {
    if (r[m.key] == null || !best[m.key]) return null;
    return m.asc ? (r[m.key] ? best[m.key] / r[m.key] : 1) : r[m.key] / best[m.key];
  }

  function render() {
    var hw = hwSel.value, m = metric(), all = rowsFor(hw);
    var hwInfo = find(D.hardware, hw);
    document.getElementById("hw-note").textContent = hwInfo.kind === "estimate"
      ? "Estimate from a calibrated constrained profile. Published error: " + (hwInfo.error || "see Method") + "." : "";

    var clients = {}, order = [];
    all.forEach(function (r) {
      var k = clientKey(r);
      if (!clients[k]) { clients[k] = { key: k, info: r, scenes: {}, ratios: [], wins: 0 }; order.push(k); }
      clients[k].scenes[r.scene] = r;
    });

    var fpsScenes = D.scenes.filter(function (s) { return !s.unit; });
    var bests = {};
    D.scenes.forEach(function (s) {
      var rows = all.filter(function (r) { return r.scene === s.id; });
      var b = sceneBest(rows, s.unit ? { key: "avgFps" } : m);
      bests[s.id] = b;
      if (!b || s.unit) return;
      rows.forEach(function (r) {
        var q = ratio(r, b.row, m);
        if (q != null) clients[clientKey(r)].ratios.push(q);
      });
      if (!b.tied && rows.length > 1) clients[clientKey(b.row)].wins++;
    });
    order.forEach(function (k) {
      var c = clients[k];
      c.score = c.ratios.length ? 100 * Math.exp(c.ratios.reduce(function (s, q) { return s + Math.log(q); }, 0) / c.ratios.length) : null;
    });
    order.sort(function (a, b) { return (clients[b].score || 0) - (clients[a].score || 0); });

    renderRanking(order, clients, fpsScenes.length);
    renderMatrix(order, clients, bests, m);
    renderDetail(all.filter(function (r) { return r.scene === scene; }));
  }

  function renderRanking(order, clients, nScenes) {
    var root = document.getElementById("ranking");
    if (!order.length) { root.innerHTML = '<div class="empty">No results published for this hardware yet. Every result will ship with its raw data.</div>'; return; }
    var html = '<table><thead><tr><th>#</th><th>Client</th><th>Score</th><th>Scenes won</th><th>Scenes tested</th></tr></thead><tbody>';
    order.forEach(function (k, i) {
      var c = clients[k], s = c.score;
      html += '<tr><td class="rank">' + (i + 1) + "</td><td>" + clientCell(c.info) + "</td>" +
        '<td class="num">' + fmt(s) + '<span class="bar"><i style="width:' + (s || 0) + '%"></i></span></td>' +
        '<td class="num">' + c.wins + "</td>" +
        '<td class="num">' + c.ratios.length + " of " + nScenes + "</td></tr>";
    });
    root.innerHTML = html + "</tbody></table>";
  }

  function renderMatrix(order, clients, bests, m) {
    var root = document.getElementById("matrix");
    if (!order.length) { root.innerHTML = ""; return; }
    var html = "<table><thead><tr><th>Scene</th>" + order.map(function (k) { return "<th>" + esc(clients[k].info.client) + "</th>"; }).join("") + "</tr></thead><tbody>";
    D.scenes.forEach(function (s) {
      var b = bests[s.id];
      if (!b) return;
      var mm = s.unit ? { key: "avgFps" } : m;
      html += '<tr' + (s.unit ? ' class="aside"' : "") + '><td><a href="#results" data-scene="' + s.id + '">' + esc(s.name) + "</a>" +
        '<span class="sub">' + (s.unit ? esc(s.unit) + ", not in score" : (b.tied ? "tie" : "")) + "</span></td>";
      order.forEach(function (k) {
        var r = clients[k].scenes[s.id];
        if (!r || r[mm.key] == null) { html += '<td class="num">-</td>'; return; }
        var isBest = r === b.row, q = ratio(r, b.row, mm);
        var tie = !isBest && mm.key === "avgFps" && overlaps(r, b.row);
        var gap = isBest ? (b.tied ? "tie" : "best") : tie ? "tie" : (mm.asc ? "+" + fmt((1 / q - 1) * 100, 0) + "%" : "-" + fmt((1 - q) * 100, 0) + "%");
        html += '<td class="num' + (isBest && !b.tied ? " best" : "") + '">' + fmt(r[mm.key], mm.asc ? 2 : 1) + '<span class="sub">' + gap + "</span></td>";
      });
      html += "</tr>";
    });
    root.innerHTML = html + "</tbody></table>";
    root.querySelectorAll("a[data-scene]").forEach(function (a) {
      a.addEventListener("click", function () { scene = a.getAttribute("data-scene"); render(); });
    });
  }

  function renderDetail(rows) {
    var root = document.getElementById("detail");
    tabs.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-selected", b.value === scene ? "true" : "false"); });
    var sc = find(D.scenes, scene);
    document.getElementById("scene-desc").textContent = sc.description || "";
    if (!rows.length) { root.innerHTML = '<div class="empty">No results for this scene on this hardware yet.</div>'; return; }

    rows.sort(function (a, b) {
      var x = a[sortKey], y = b[sortKey];
      if (typeof x === "string") return sortDir * String(x).localeCompare(String(y));
      return sortDir * ((x == null ? -Infinity : x) - (y == null ? -Infinity : y));
    });
    var shown = sc.unit ? cols.filter(function (c) { return ["client", "avgFps", "runs", "raw"].indexOf(c.key) >= 0; }) : cols;
    var html = "<table><thead><tr>" + shown.map(function (c) {
      var s = c.key === sortKey ? ' aria-sort="' + (sortDir < 0 ? "descending" : "ascending") + '"' : "";
      return '<th data-key="' + c.key + '"' + s + ">" + (sc.unit && c.key === "avgFps" ? sc.unit : c.label) + "</th>";
    }).join("") + "</tr></thead><tbody>";
    rows.forEach(function (r) {
      var ci = r.avgFpsCI ? '<span class="sub">' + fmt(r.avgFpsCI[0]) + "-" + fmt(r.avgFpsCI[1]) + "</span>" : "";
      var cells = {
        client: "<td>" + clientCell(r) + "</td>",
        avgFps: '<td class="num">' + fmt(r.avgFps) + ci + "</td>",
        low1P99: '<td class="num">' + fmt(r.low1P99) + "</td>",
        low1Avg: '<td class="num">' + fmt(r.low1Avg) + "</td>",
        low01: '<td class="num">' + fmt(r.low01) + "</td>",
        stuttersPerMin: '<td class="num">' + fmt(r.stuttersPerMin, 2) + "</td>",
        runs: '<td class="num">' + fmt(r.runs, 0) + "</td>",
        parity: '<td class="' + esc(r.parity) + '">' + esc(r.parity || "pending") + "</td>",
        raw: "<td>" + (r.raw ? '<a href="' + esc(r.raw) + '">raw</a>' : "-") + "</td>"
      };
      html += "<tr>" + shown.map(function (c) { return cells[c.key]; }).join("") + "</tr>";
    });
    root.innerHTML = html + "</tbody></table>";
    root.querySelectorAll("th").forEach(function (th) {
      th.addEventListener("click", function () {
        var k = th.getAttribute("data-key"), col = find(cols.map(function (c) { return { id: c.key, c: c }; }), k).c;
        if (k === sortKey) sortDir = -sortDir;
        else { sortKey = k; sortDir = col.asc || !col.num ? 1 : -1; }
        render();
      });
    });
  }

  metrics.forEach(function (m) { metricSel.add(new Option(m.label, m.key)); });
  D.hardware.forEach(function (h) {
    var n = D.results.filter(function (r) { return r.hardware === h.id; }).length;
    var o = new Option(h.name + (h.kind === "estimate" ? " (estimate)" : "") + (n ? "" : " - no results yet"), h.id);
    o.disabled = !n;
    hwSel.add(o);
  });
  var firstWithData = D.hardware.filter(function (h) { return D.results.some(function (r) { return r.hardware === h.id; }); })[0];
  if (firstWithData) hwSel.value = firstWithData.id;
  D.scenes.forEach(function (s) {
    var b = document.createElement("button");
    b.type = "button"; b.value = s.id; b.textContent = s.name; b.setAttribute("role", "tab");
    b.addEventListener("click", function () { scene = s.id; render(); });
    tabs.appendChild(b);
  });

  document.getElementById("method-version").textContent = D.methodVersion;
  document.getElementById("updated").textContent = D.updated || "no results yet";
  [hwSel, metricSel, showOverrides].forEach(function (el) { el.addEventListener("change", render); });
  render();
})();
