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
    { key: "gpa", label: "Report card (GPA)" },
    { key: "speed", label: "Speed (average FPS)" },
    { key: "lows", label: "1% lows" },
    { key: "smooth", label: "Smoothness (stutter time)" },
    { key: "warm", label: "Warm-up time" }
  ];
  var WARM_FLOOR = D.warmupFloor || 10;
  var CURVE = D.curve || { middle: 2.5, perDoubling: 2.5, max: 4.5 };
  var LETTERS = [[4.15, "A+"], [3.85, "A"], [3.5, "A-"], [3.15, "B+"], [2.85, "B"], [2.5, "B-"],
    [2.15, "C+"], [1.85, "C"], [1.5, "C-"], [1.15, "D+"], [0.85, "D"], [0.5, "D-"], [-1, "F"]];
  var PARTS = ["speed", "lows", "smooth", "warm"];
  var cols = [
    { key: "client", label: "Client" },
    { key: "avgFps", label: "Avg FPS", num: true },
    { key: "low1P99", label: "1% low", num: true },
    { key: "low01", label: "0.1% low", num: true },
    { key: "stutterMsPerMin", label: "Stutter time", num: true, asc: true },
    { key: "warmupSeconds", label: "Warm-up", num: true, asc: true },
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
  function points(q, field) {
    if (q == null || !field) return null;
    return Math.min(CURVE.max, Math.max(0, CURVE.middle + CURVE.perDoubling * Math.log(q / field) / Math.LN2));
  }
  function letter(pts) {
    if (pts == null) return null;
    for (var i = 0; i < LETTERS.length; i++) if (pts >= LETTERS[i][0]) return { l: LETTERS[i][1], p: pts };
  }
  function mean(list) {
    var g = list.filter(function (x) { return x != null; });
    return g.length ? g.reduce(function (a, b) { return a + b; }, 0) / g.length : null;
  }
  function curve(items, get, set) {
    PARTS.forEach(function (key) {
      var field = gmean(items.map(function (x) { return get(x)[key]; }).filter(function (q) { return q != null; }));
      items.forEach(function (x) { set(x).pts[key] = points(get(x)[key], field); });
    });
    items.forEach(function (x) { var t = set(x); t.gpa = mean(PARTS.map(function (key) { return t.pts[key]; })); });
  }
  function gradeCell(pts, sub) {
    var g = letter(pts);
    return '<td class="num grade-cell">' + (g ? '<b class="grade g-' + g.l.charAt(0) + '">' + g.l + "</b>" : "-") + '<span class="sub">' + sub + "</span></td>";
  }
  function vsBase(q) { return q == null ? "-" : (q >= 1 ? "+" : "") + fmt((q - 1) * 100, 0) + "%"; }
  var LINKS = D.links || {};
  function clientCell(r) {
    var link = LINKS[r.client];
    return (link ? '<a class="client-link" href="' + esc(link) + '">' + esc(r.client) + "</a>" : esc(r.client)) +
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
    var warm = r.warmupSeconds != null && base.warmupSeconds != null ? clamp((base.warmupSeconds + WARM_FLOOR) / (r.warmupSeconds + WARM_FLOOR)) : null;
    return { speed: speed, lows: lows, smooth: smooth, warm: warm, score: Math.pow(speed, W.speed) * Math.pow(lows, W.lows) * Math.pow(smooth, W.smooth),
      pts: {}, gpa: null };
  }

  var LEVEL_SCENE = D.levelScene || "terrain-walk";
  var LEVELS = D.levels || [
    { below: 60, name: "Vanilla under 60 FPS" },
    { below: 144, name: "Vanilla 60 to 144 FPS" },
    { below: 360, name: "Vanilla 144 to 360 FPS" },
    { below: null, name: "Vanilla over 360 FPS" }
  ];
  function hwName(h) { return h.name || (h.cpu + " + " + h.gpu); }
  function vanillaFps(hw) {
    var b = D.results.filter(function (r) { return r.baseline && r.hardware === hw && r.scene === LEVEL_SCENE; })[0];
    return b ? b.avgFps : null;
  }
  function levelOf(hw) {
    var v = vanillaFps(hw);
    if (v == null) return -1;
    for (var i = 0; i < LEVELS.length; i++) if (LEVELS[i].below == null || v < LEVELS[i].below) return i;
    return LEVELS.length - 1;
  }
  function machinesWithData() {
    return D.hardware.filter(function (h) { return D.results.some(function (r) { return r.hardware === h.id; }); });
  }
  function hardwareList() {
    var v = hwSel.value;
    if (v === "all") return machinesWithData().map(function (h) { return h.id; });
    if (v.indexOf("level:") === 0) {
      var i = +v.slice(6);
      return machinesWithData().filter(function (h) { return levelOf(h.id) === i; }).map(function (h) { return h.id; });
    }
    return [v];
  }
  function rowsFor(hws) {
    return D.results.filter(function (r) { return hws.indexOf(r.hardware) >= 0 && (showOverrides.checked || !r.overrides); });
  }
  function baseFor(rows, hw, sc) {
    return rows.filter(function (r) { return r.baseline && r.hardware === hw && r.scene === sc; })[0] || null;
  }

  function render() {
    var hws = hardwareList(), all = rowsFor(hws), m = find(metrics.map(function (x) { return { id: x.key, m: x }; }), metricSel.value).m;
    document.getElementById("hw-note").textContent = hwNote(hws);

    var agg = aggregate(all), clients = agg.clients, order = agg.order;
    var fpsScenes = D.scenes.filter(function (s) { return !s.unit; });

    var bests = {};
    hws.forEach(function (hw) {
      fpsScenes.forEach(function (s) {
        var rows = all.filter(function (r) { return r.hardware === hw && r.scene === s.id && r._p && r._p[m.key] != null; });
        if (rows.length < 2) return;
        rows.sort(function (a, b) { return b._p[m.key] - a._p[m.key]; });
        var best = rows[0];
        var tied = m.key === "speed" ? rows.slice(1).some(function (r) { return overlaps(r, best); }) : rows[1]._p[m.key] > best._p[m.key] * 0.97;
        bests[hw + "|" + s.id] = { row: best, tied: tied };
        if (!tied) clients[clientKey(best)].wins++;
      });
    });

    order.sort(function (a, b) { return (clients[b][m.key] || 0) - (clients[a][m.key] || 0); });

    renderMachines();
    renderRanking(order, clients, fpsScenes.length * hws.filter(function (hw) { return all.some(function (r) { return r.hardware === hw; }); }).length, m);
    renderMatrix(order, clients, bests, m, hws);
    renderDetail(all.filter(function (r) { return r.scene === scene; }));
  }

  function hwNote(hws) {
    var levelScene = find(D.scenes, LEVEL_SCENE).name;
    if (hwSel.value === "all") return hws.length + " machines combined. Every client is scored against vanilla on its own machine, so the scores can be pooled.";
    if (hwSel.value.indexOf("level:") === 0) return hws.length + " machines where vanilla runs " + levelScene + " at " + LEVELS[+hwSel.value.slice(6)].name.replace("Vanilla ", "") + ", combined. Every client is scored against vanilla on its own machine.";
    var h = find(D.hardware, hws[0]), v = vanillaFps(h.id);
    var parts = [h.cpu, h.gpu, h.ram ? h.ram + " RAM" : null].filter(Boolean).join(", ");
    return parts + "." + (v != null ? " Vanilla runs " + levelScene + " at " + fmt(v) + " FPS here." : " No vanilla run on this machine yet.") +
      " Results from " + fmt(h.submissions || 1, 0) + (h.submissions > 1 ? " submissions" : " submission") + "." +
      (h.kind === "estimate" ? " Estimate from a calibrated constrained profile." : "");
  }

  function aggregate(all) {
    var clients = {}, order = [];
    all.forEach(function (r) {
      var k = clientKey(r);
      if (!clients[k]) { clients[k] = { key: k, info: r, scenes: {}, p: { score: [], speed: [], lows: [], smooth: [], warm: [] }, warmSecs: [], wins: 0 }; order.push(k); }
      clients[k].scenes[r.hardware + "|" + r.scene] = r;
      if (find(D.scenes, r.scene).unit) return;
      if (r.warmupSeconds != null) clients[k].warmSecs.push(r.warmupSeconds);
      var p = parts(r, baseFor(all, r.hardware, r.scene));
      r._p = p;
      if (!p) return;
      ["score", "speed", "lows", "smooth", "warm"].forEach(function (key) { if (p[key] != null) clients[k].p[key].push(p[key]); });
    });
    var groups = {};
    all.forEach(function (r) { if (r._p) (groups[r.hardware + "|" + r.scene] = groups[r.hardware + "|" + r.scene] || []).push(r); });
    Object.keys(groups).forEach(function (g) { curve(groups[g], function (r) { return r._p; }, function (r) { return r._p; }); });
    var scored = [];
    order.forEach(function (k) {
      var c = clients[k];
      ["score", "speed", "lows", "smooth", "warm"].forEach(function (key) { c[key] = gmean(c.p[key]); });
      c.pts = {}; c.gpa = null;
      if (c.score != null) scored.push(c);
    });
    curve(scored, function (c) { return c; }, function (c) { return c; });
    order.forEach(function (k) {
      var c = clients[k];
      var w = c.warmSecs.slice().sort(function (a, b) { return a - b; });
      c.warmTypical = w.length ? w[Math.floor(w.length / 2)] : null;
    });
    return { clients: clients, order: order };
  }

  function renderMachines() {
    var root = document.getElementById("machines");
    if (!root) return;
    var list = machinesWithData().slice().sort(function (a, b) { return (vanillaFps(b.id) || -1) - (vanillaFps(a.id) || -1); });
    if (!list.length) { root.innerHTML = '<div class="empty">No machines yet.</div>'; return; }
    var shown = hardwareList();
    var html = "<table><thead><tr><th>Machine</th><th>Vanilla FPS</th><th>Clients tested</th><th>Top client</th><th>Submissions</th></tr></thead><tbody>";
    list.forEach(function (h) {
      var rows = D.results.filter(function (r) { return r.hardware === h.id && (showOverrides.checked || !r.overrides); });
      var agg = aggregate(rows), top = null;
      agg.order.forEach(function (k) {
        var c = agg.clients[k];
        if (!c.info.baseline && c.score != null && (!top || c.score > top.score)) top = c;
      });
      var lv = levelOf(h.id), v = vanillaFps(h.id);
      html += '<tr class="pick' + (shown.length === 1 && shown[0] === h.id ? " on" : "") + '" data-hw="' + esc(h.id) + '"><td>' + esc(h.cpu || hwName(h)) +
        '<span class="sub">' + esc(h.gpu || "") + (h.ram ? " | " + esc(h.ram) + " RAM" : "") + "</span></td>" +
        '<td class="num">' + (v == null ? "-" : fmt(v)) + '<span class="sub">' + (lv < 0 ? "no vanilla run yet" : esc(LEVELS[lv].name.replace("Vanilla ", ""))) + "</span></td>" +
        '<td class="num">' + agg.order.filter(function (k) { return !agg.clients[k].info.baseline; }).length + "</td>" +
        "<td>" + (top ? esc(top.info.client) + '<span class="sub">score ' + fmt(100 * top.score, 0) + "</span>" : "-") + "</td>" +
        '<td class="num">' + fmt(h.submissions || 1, 0) + "</td></tr>";
    });
    root.innerHTML = html + "</tbody></table>";
    root.querySelectorAll("tr[data-hw]").forEach(function (tr) {
      tr.addEventListener("click", function () {
        hwSel.value = tr.getAttribute("data-hw"); render();
        document.getElementById("leaderboard").scrollIntoView({ behavior: "smooth" });
      });
    });
  }

  function renderRanking(order, clients, nScenes, m) {
    var root = document.getElementById("ranking");
    if (!order.length) { root.innerHTML = '<div class="empty">No results published for this hardware yet. Every result will ship with its raw data.</div>'; return; }
    if (!order.some(function (k) { return clients[k].score != null; })) {
      root.innerHTML = '<div class="empty">No vanilla baseline on this hardware yet, so there is no score. The scene results below still apply.</div>'; return;
    }
    var top = Math.max.apply(null, order.map(function (k) { return clients[k][m.key] || 0; }));
    var html = '<table><thead><tr><th>#</th><th>Client</th><th>Score</th><th>GPA</th><th>Speed</th><th>1% lows</th><th>Smoothness</th><th>Warm-up</th><th>Scenes won</th></tr></thead><tbody>';
    var rank = 0;
    order.forEach(function (k) {
      var c = clients[k], s = c.score == null ? null : 100 * c.score, v = c[m.key];
      html += '<tr' + (c.info.baseline ? ' class="aside"' : "") + '><td class="rank">' + (c.score == null || c.info.baseline ? "-" : ++rank) + '</td><td class="who">' + clientCell(c.info) + "</td>" +
        '<td class="num">' + fmt(s, 0) + '<span class="bar"><i style="width:' + (v ? Math.round(100 * v / top) : 0) + '%"></i></span></td>' +
        '<td class="num gpa">' + fmt(c.gpa, 1) + "</td>" +
        gradeCell(c.pts.speed, vsBase(c.speed)) +
        gradeCell(c.pts.lows, vsBase(c.lows)) +
        gradeCell(c.pts.smooth, vsBase(c.smooth)) +
        gradeCell(c.pts.warm, c.warmTypical == null ? "not measured" : fmt(c.warmTypical, 0) + " s") +
        '<td class="num">' + c.wins + '<span class="sub">of ' + c.p.score.length + (c.p.score.length < nScenes ? " tested, " + nScenes + " total" : "") + "</span></td></tr>";
    });
    root.innerHTML = html + "</tbody></table>";
  }

  function withGrade(r, key) { var g = letter(r._p.pts[key]); return (g ? g.l + " " + fmt(g.p, 1) + " | " : "") + vsBase(r._p[key]); }
  function cellValue(r, m) {
    if (m.key === "score") return { v: fmt(100 * r._p.score, 0), sub: fmt(r.avgFps) + " FPS" };
    if (m.key === "gpa") return { v: fmt(r._p.gpa, 1), sub: PARTS.map(function (k) { var g = letter(r._p.pts[k]); return g ? g.l : "-"; }).join(" ") };
    if (m.key === "speed") return { v: fmt(r.avgFps), sub: withGrade(r, "speed") };
    if (m.key === "lows") return { v: fmt(r.low1P99), sub: withGrade(r, "lows") };
    if (m.key === "warm") return { v: r.warmupSeconds == null ? "-" : fmt(r.warmupSeconds, 0) + " s", sub: r._p.warm == null ? "not measured" : withGrade(r, "warm") };
    return { v: fmt(r.stutterMsPerMin, 0) + " ms", sub: withGrade(r, "smooth") };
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
          '<span class="sub">' + (multi ? esc(hwName(find(D.hardware, hw))) + " | " : "") + (s.unit ? esc(s.unit) + ", not in score" : (b && b.tied ? "tie" : "")) + "</span></td>";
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
    var multi = hardwareList().length > 1;
    var shown = sc.unit ? cols.filter(function (c) { return ["client", "avgFps", "runs", "raw"].indexOf(c.key) >= 0; }) : cols;
    var html = "<table><thead><tr>" + shown.map(function (c) {
      var s = c.key === sortKey ? ' aria-sort="' + (sortDir < 0 ? "descending" : "ascending") + '"' : "";
      return '<th data-key="' + c.key + '"' + s + ">" + (sc.unit && c.key === "avgFps" ? sc.unit : c.label) + "</th>";
    }).join("") + "</tr></thead><tbody>";
    rows.forEach(function (r) {
      var ci = r.avgFpsCI ? '<span class="sub">' + fmt(r.avgFpsCI[0]) + "-" + fmt(r.avgFpsCI[1]) + "</span>" : "";
      var cells = {
        client: "<td>" + clientCell(r) + (multi ? '<span class="sub">' + esc(hwName(find(D.hardware, r.hardware))) + "</span>" : "") + "</td>",
        avgFps: '<td class="num">' + fmt(r.avgFps) + ci + "</td>",
        low1P99: '<td class="num">' + fmt(r.low1P99) + (r.low1Avg != null ? '<span class="sub">avg ' + fmt(r.low1Avg) + "</span>" : "") + "</td>",
        low01: '<td class="num">' + fmt(r.low01) + "</td>",
        warmupSeconds: '<td class="num">' + (r.warmupSeconds == null ? "-" : fmt(r.warmupSeconds, 0) + " s" + (r.warmupCapped ? '<span class="sub">did not level out</span>' : "")) + "</td>",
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
  var withData = machinesWithData();
  if (withData.length > 1) hwSel.add(new Option("All machines (combined)", "all"));
  LEVELS.map(function (l, i) { return i; }).reverse().concat([-1]).forEach(function (i) {
    var inLevel = withData.filter(function (h) { return levelOf(h.id) === i; });
    if (!inLevel.length) return;
    var g = document.createElement("optgroup");
    g.label = i < 0 ? "No vanilla run yet" : LEVELS[i].name + " in " + find(D.scenes, LEVEL_SCENE).name;
    if (i >= 0 && inLevel.length > 1) g.appendChild(new Option("All " + inLevel.length + " machines at this level", "level:" + i));
    inLevel.forEach(function (h) { g.appendChild(new Option(hwName(h) + (h.kind === "estimate" ? " (estimate)" : ""), h.id)); });
    hwSel.appendChild(g);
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
