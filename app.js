(function () {
  var D = window.CLIENTBENCH;
  var root = document.getElementById("results");
  if (!D || !root) return;

  var sceneSel = document.getElementById("scene");
  var hwSel = document.getElementById("hardware");
  var showOverrides = document.getElementById("overrides");

  D.scenes.forEach(function (s) { sceneSel.add(new Option(s.name, s.id)); });
  D.hardware.forEach(function (h) {
    hwSel.add(new Option(h.name + (h.kind === "estimate" ? " (estimate)" : ""), h.id));
  });

  if (D.results.length) hwSel.value = D.results[0].hardware;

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
  var sortKey = "avgFps", sortDir = -1;

  function fmt(n, d) { return n == null ? "-" : Number(n).toFixed(d == null ? 1 : d); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  function render() {
    var scene = sceneSel.value, hw = hwSel.value;
    var rows = D.results.filter(function (r) {
      return r.scene === scene && r.hardware === hw && (showOverrides.checked || !r.overrides);
    });

    document.getElementById("scene-desc").textContent =
      (D.scenes.filter(function (s) { return s.id === scene; })[0] || {}).description || "";
    var hwInfo = D.hardware.filter(function (h) { return h.id === hw; })[0] || {};
    document.getElementById("hw-note").textContent = hwInfo.kind === "estimate"
      ? "Estimate from a calibrated constrained profile. Published error: " + (hwInfo.error || "see Method") + "."
      : "";

    if (!rows.length) {
      root.innerHTML = '<div class="empty">No results published for this scene and hardware yet.<br>' +
        'The first runs are in progress. Every result will ship with its raw data.</div>';
      return;
    }

    rows.sort(function (a, b) {
      var x = a[sortKey], y = b[sortKey];
      if (typeof x === "string") return sortDir * String(x).localeCompare(String(y));
      return sortDir * ((x == null ? -Infinity : x) - (y == null ? -Infinity : y));
    });

    var unit = (D.scenes.filter(function (s) { return s.id === scene; })[0] || {}).unit;
    var shown = unit ? cols.filter(function (c) { return ["client", "avgFps", "runs", "raw"].indexOf(c.key) >= 0; }) : cols;
    var best = rows.slice().sort(function (a, b) { return b.avgFps - a.avgFps; })[0];

    var html = "<table><thead><tr>" + shown.map(function (c) {
      var s = c.key === sortKey ? ' aria-sort="' + (sortDir < 0 ? "descending" : "ascending") + '"' : "";
      return '<th data-key="' + c.key + '"' + s + ">" + (unit && c.key === "avgFps" ? unit : c.label) + "</th>";
    }).join("") + "</tr></thead><tbody>";

    rows.forEach(function (r) {
      var tie = r !== best && r.avgFpsCI && best.avgFpsCI && r.avgFpsCI[0] <= best.avgFpsCI[1] && best.avgFpsCI[0] <= r.avgFpsCI[1];
      var ci = r.avgFpsCI ? '<span class="sub">' + fmt(r.avgFpsCI[0]) + "-" + fmt(r.avgFpsCI[1]) + "</span>" : "";
      var cells = {
        client: "<td>" + esc(r.client) +
          (r.selfMade ? '<span class="tag self" title="Made by this site\'s maintainer">maintainer\'s client</span>' : "") +
          (tie ? '<span class="tag tie" title="Confidence intervals overlap with the top result">tie</span>' : "") +
          (r.overrides ? '<span class="tag">overrides</span>' : "") +
          '<span class="sub">' + esc(r.clientVersion) + " | MC " + esc(r.mcVersion) + " | " + esc(r.loader || "") + "</span></td>",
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
        var k = th.getAttribute("data-key");
        var col = cols.filter(function (c) { return c.key === k; })[0];
        if (k === sortKey) sortDir = -sortDir;
        else { sortKey = k; sortDir = col.asc || !col.num ? 1 : -1; }
        render();
      });
    });
  }

  document.getElementById("method-version").textContent = D.methodVersion;
  document.getElementById("updated").textContent = D.updated || "no results yet";
  [sceneSel, hwSel, showOverrides].forEach(function (el) { el.addEventListener("change", render); });
  render();
})();
