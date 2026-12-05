(function () {
  var D = window.CLIENTBENCH;
  if (!D || !document.getElementById("ranking")) return;

  var hwSel = document.getElementById("hardware");
  var metricSel = document.getElementById("metric");
  var showOverrides = document.getElementById("overrides");
  var tabs = document.getElementById("scene-tabs");

  var W = D.weights || { speed: 0.4, lows: 0.4, smooth: 0.2 };
  var FLOOR = D.stutterFloor || 100;
  var metrics = [
    { key: "score", label: "ClientBench score" },
    { key: "speed", label: "Speed (average FPS)" },
    { key: "lows", label: "1% lows" },
    { key: "smooth", label: "Smoothness (stutter time)" }
  ];
  var cols = [
    { key: "client", label: "Client" },
    { key: "avgFps", label: "Avg FPS", num: true },
    { key: "low1P99", label: "1% low", num: true },
    { key: "low01", label: "0.1% low", num: true },
    { key: "stutterMsPerMin", label: "Stutter time", num: true, asc: true },
    { key: "runs", label: "Runs", num: true },
    { key: "parity", label: "Visuals" },
    { key: "raw", label: "Data" }
  ];
  var scene = D.scenes[0].id, sortKey = "avgFps", sortDir = -1;

  function fmt(n, d) { return n == null || isNaN(n) ? "-" : Number(n).toFixed(d == null ? 1 : d); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function find(list, id) { return list.filter(function (x) { return x.id === id; })[0] || {}; }
  function clientKey(r) { return r.client + "|" + r.clientVersion + "|" + (r.overrides ? 1 : 0); }
  function overlaps(a, b) { return a.avgFpsCI && b.avgFpsCI && a.avgFpsCI[0] <= b.avgFpsCI[1] && b.avgFpsCI[0] <= a.avgFpsCI[1]; }
  function clamp(q) { return Math.min(4, Math.max(0.25, q)); }
  function gmean(list) { return list.length ? Math.exp(list.reduce(function (s, q) { return s + Math.log(q); }, 0) / list.length) : null; }
  function vsBase(q) { return q == null ? "-" : (q >= 1 ? "+" : "") + fmt((q - 1) * 100, 0) + "%"; }
  function clientCell(r) {
    return esc(r.client) +
      (r.selfMade ? '<span class="tag self" title="Made by this site\'s maintainer">maintainer\'s client</span>' : "") +
      (r.baseline ? '<span class="tag" title="Every score is measured against this">baseline</span>' : "") +
      (r.pack ? '<span class="tag" title="Mods anyone can install, without a client">mods only</span>' : "") +
      (r.overrides ? '<span class="tag">overrides</span>' : "") +
      '<span class="sub">' + esc(r.clientVersion) + " | MC " + esc(r.mcVersion) + " | " + esc(r.loader || "") + "</span>";
  }

  function parts(r, base) {
    if (!base || r.avgFps == null || r.low1P99 == null || r.stutterMsPerMin == null) return null;
    var speed = clamp(r.avgFps / base.avgFps), lows = clamp(r.low1P99 / base.low1P99);
    var smooth = clamp((base.stutterMsPerMin + FLOOR) / (r.stutterMsPerMin + FLOOR));
    return { speed: speed, lows: lows, smooth: smooth, score: Math.pow(speed, W.speed) * Math.pow(lows, W.lows) * Math.pow(smooth, W.smooth) };
  }

  function hardwareList() {
    return hwSel.value === "all" ? D.hardware.map(function (h) { return h.id; }) : [hwSel.value];
  }
  function rowsFor(hws) {
    return D.results.filter(function (r) { return hws.indexOf(r.hardware) >= 0 && (showOverrides.checked || !r.overrides); });
  }
  function baseFor(rows, hw, sc) {
    return rows.filter(function (r) { return r.baseline && r.hardware === hw && r.scene === sc; })[0] || null;
  }

  function render() {
    var hws = hardwareList(), all = rowsFor(hws), m = find(metrics.map(function (x) { return { id: x.key, m: x }; }), metricSel.value).m;
    var hwInfo = find(D.hardware, hwSel.value);
    document.getElementById("hw-note").textContent = hwSel.value === "all"
      ? "Scores from every machine combined. Each one is measured against vanilla on its own machine, so they can be pooled."
      : hwInfo.kind === "estimate" ? "Estimate from a calibrated constrained profile. Published error: " + (hwInfo.error || "see Method") + "." : "";

    var clients = {}, order = [];
    var fpsScenes = D.scenes.filter(function (s) { return !s.unit; });
    all.forEach(function (r) {
      var k = clientKey(r);
      if (!clients[k]) { clients[k] = { key: k, info: r, scenes: {}, p: { score: [], speed: [], lows: [], smooth: [] }, wins: 0 }; order.push(k); }
      clients[k].scenes[r.hardware + "|" + r.scene] = r;
      if (find(D.scenes, r.scene).unit) return;
      var p = parts(r, baseFor(all, r.hardware, r.scene));
      r._p = p;
      if (!p) return;
      ["score", "speed", "lows", "smooth"].forEach(function (key) { clients[k].p[key].push(p[key]); });
    });

    var bests = {};
    hws.forEach(function (hw) {
      fpsScenes.forEach(function (s) {
        var rows = all.filter(function (r) { return r.hardware === hw && r.scene === s.id && r._p; });
        if (rows.length < 2) return;
        rows.sort(function (a, b) { return b._p[m.key] - a._p[m.key]; });
        var best = rows[0];
        var tied = m.key === "speed" ? rows.slice(1).some(function (r) { return overlaps(r, best); }) : rows[1]._p[m.key] > best._p[m.key] * 0.97;
        bests[hw + "|" + s.id] = { row: best, tied: tied };
        if (!tied) clients[clientKey(best)].wins++;
      });
    });

    order.forEach(function (k) {
      var c = clients[k];
      ["score", "speed", "lows", "smooth"].forEach(function (key) { c[key] = gmean(c.p[key]); });
    });
    order.sort(function (a, b) { return (clients[b][m.key] || 0) - (clients[a][m.key] || 0); });

    renderRanking(order, clients, fpsScenes.length * hws.filter(function (hw) { return all.some(function (r) { return r.hardware === hw; }); }).length, m);
    renderMatrix(order, clients, bests, m, hws);
    renderDetail(all.filter(function (r) { return r.scene === scene; }));
  }

  function renderRanking(order, clients, nScenes, m) {
    var root = document.getElementById("ranking");
    if (!order.length) { root.innerHTML = '<div class="empty">No results published for this hardware yet. Every result will ship with its raw data.</div>'; return; }
    if (!order.some(function (k) { return clients[k].score != null; })) {
      root.innerHTML = '<div class="empty">No vanilla baseline on this hardware yet, so there is no score. The scene results below still apply.</div>'; return;
    }
    var top = Math.max.apply(null, order.map(function (k) { return clients[k][m.key] || 0; }));
    var html = '<table><thead><tr><th>#</th><th>Client</th><th>Score</th><th>Speed</th><th>1% lows</th><th>Smoothness</th><th>Scenes won</th><th>Scenes tested</th></tr></thead><tbody>';
    order.forEach(function (k, i) {
      var c = clients[k], s = c.score == null ? null : 100 * c.score, v = c[m.key];
      html += '<tr' + (c.info.baseline ? ' class="aside"' : "") + '><td class="rank">' + (c.score == null ? "-" : i + 1) + "</td><td>" + clientCell(c.info) + "</td>" +
        '<td class="num">' + fmt(s, 0) + '<span class="bar"><i style="width:' + (v ? Math.round(100 * v / top) : 0) + '%"></i></span></td>' +
        '<td class="num">' + vsBase(c.speed) + "</td>" +
        '<td class="num">' + vsBase(c.lows) + "</td>" +
        '<td class="num">' + vsBase(c.smooth) + "</td>" +
        '<td class="num">' + c.wins + "</td>" +
        '<td class="num">' + c.p.score.length + " of " + nScenes + "</td></tr>";
    });
    root.innerHTML = html + "</tbody></table>";
  }

  function cellValue(r, m) {
    if (m.key === "score") return { v: fmt(100 * r._p.score, 0), sub: fmt(r.avgFps) + " FPS" };
    if (m.key === "speed") return { v: fmt(r.avgFps), sub: vsBase(r._p.speed) };
    if (m.key === "lows") return { v: fmt(r.low1P99), sub: vsBase(r._p.lows) };
    return { v: fmt(r.stutterMsPerMin, 0) + " ms", sub: vsBase(r._p.smooth) };
  }

  function renderMatrix(order, clients, bests, m, hws) {
    var root = document.getElementById("matrix");
    if (!order.length) { root.innerHTML = ""; return; }
    var multi = hws.length > 1;
    var html = "<table><thead><tr><th>Scene</th>" + order.map(function (k) { return "<th>" + esc(clients[k].info.client) + "</th>"; }).join("") + "</tr></thead><tbody>";
    hws.forEach(function (hw) {
      D.scenes.forEach(function (s) {
        var have = order.some(function (k) { return clients[k].scenes[hw + "|" + s.id]; });
        if (!have) return;
        var b = bests[hw + "|" + s.id];
        html += '<tr' + (s.unit ? ' class="aside"' : "") + '><td><a href="#results" data-scene="' + s.id + '">' + esc(s.name) + "</a>" +
          '<span class="sub">' + (multi ? esc(find(D.hardware, hw).name) + " | " : "") + (s.unit ? esc(s.unit) + ", not in score" : (b && b.tied ? "tie" : "")) + "</span></td>";
        order.forEach(function (k) {
          var r = clients[k].scenes[hw + "|" + s.id];
          if (!r) { html += '<td class="num">-</td>'; return; }
          if (s.unit) { html += '<td class="num">' + fmt(r.avgFps) + "</td>"; return; }
          if (!r._p) { html += '<td class="num">' + fmt(r.avgFps) + '<span class="sub">no baseline</span></td>'; return; }
          var c = cellValue(r, m), isBest = b && r === b.row && !b.tied;
          html += '<td class="num' + (isBest ? " best" : "") + '">' + c.v + '<span class="sub">' + c.sub + "</span></td>";
        });
        html += "</tr>";
      });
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
        low1P99: '<td class="num">' + fmt(r.low1P99) + (r.low1Avg != null ? '<span class="sub">avg ' + fmt(r.low1Avg) + "</span>" : "") + "</td>",
        low01: '<td class="num">' + fmt(r.low01) + "</td>",
        stutterMsPerMin: '<td class="num">' + fmt(r.stutterMsPerMin, 0) + " ms/min" + (r.stuttersPerMin != null ? '<span class="sub">' + fmt(r.stuttersPerMin, r.stuttersPerMin < 10 ? 1 : 0) + " stutters/min</span>" : "") + "</td>",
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
  var withData = D.hardware.filter(function (h) { return D.results.some(function (r) { return r.hardware === h.id; }); });
  if (withData.length > 1) hwSel.add(new Option("All hardware (combined)", "all"));
  D.hardware.forEach(function (h) {
    var n = D.results.filter(function (r) { return r.hardware === h.id; }).length;
    var o = new Option(h.name + (h.kind === "estimate" ? " (estimate)" : "") + (n ? "" : " - no results yet"), h.id);
    o.disabled = !n;
    hwSel.add(o);
  });
  if (withData.length) hwSel.value = withData.length > 1 ? "all" : withData[0].id;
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
