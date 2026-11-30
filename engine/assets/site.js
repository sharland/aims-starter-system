/* Theme switch, menu, disclosure memory, copy link, print, section marking, table sorting
   and filtering, search. Nothing leaves the browser. */
(function () {
  "use strict";

  function store(key, value) {
    try { localStorage.setItem(key, value); } catch (e) {}
  }
  function read(key) {
    try { return localStorage.getItem(key); } catch (e) { return null; }
  }
  function each(list, fn) { Array.prototype.forEach.call(list, fn); }
  function escapeHtml(s) {
    return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" }[c]; });
  }

  // Theme: the system setting until the switch is used, then the choice is remembered.
  var root = document.documentElement;
  var themeButton = document.querySelector("[data-theme-switch]");
  function currentTheme() { return root.getAttribute("data-theme") === "dark" ? "dark" : "light"; }
  if (themeButton) {
    themeButton.addEventListener("click", function () {
      var next = currentTheme() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      store("aims-theme", next);
    });
  }
  if (window.matchMedia) {
    var media = window.matchMedia("(prefers-color-scheme: dark)");
    var follow = function (e) {
      if (read("aims-theme")) { return; }
      root.setAttribute("data-theme", e.matches ? "dark" : "light");
    };
    if (media.addEventListener) { media.addEventListener("change", follow); }
  }

  // The top bar grows when its links wrap onto a second line. Everything pinned beneath
  // it takes its height from --bar, so that is kept to what the bar really measures.
  var topbar = document.querySelector(".topbar");
  if (topbar && window.getComputedStyle) {
    var fitBar = function () {
      if (window.getComputedStyle(topbar).position === "sticky") { root.style.setProperty("--bar", topbar.offsetHeight + "px"); }
      else { root.style.removeProperty("--bar"); }
    };
    fitBar();
    window.addEventListener("resize", fitBar);
  }

  // Menu: on a narrow screen the sidebar opens from a button.
  var navToggle = document.querySelector("[data-nav-toggle]");
  if (navToggle) {
    navToggle.addEventListener("click", function () {
      var open = document.body.classList.toggle("nav-open");
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // Clauses and controls: filter the rows, and open or close them all.
  var stdFilter = document.querySelector("[data-std-filter]");
  if (stdFilter) {
    var stdRows = document.querySelectorAll("details.std-row");
    var stdCount = document.querySelector("[data-std-count]");
    stdFilter.addEventListener("input", function () {
      var words = stdFilter.value.toLowerCase().split(/\s+/).filter(Boolean);
      var shown = 0;
      each(stdRows, function (row) {
        var text = row.textContent.toLowerCase();
        var ok = words.every(function (w) { return text.indexOf(w) !== -1; });
        row.hidden = !ok;
        if (ok) { shown += 1; }
      });
      each(document.querySelectorAll(".std-group"), function (group) {
        group.hidden = words.length > 0 && !group.querySelector("details.std-row:not([hidden])");
      });
      if (stdCount) { stdCount.textContent = words.length ? shown + " of " + stdRows.length + " shown" : ""; }
    });
    var openAll = document.querySelector("[data-std-open]");
    if (openAll) {
      openAll.addEventListener("click", function () {
        var open = openAll.getAttribute("data-open") !== "1";
        each(stdRows, function (row) { row.open = open; });
        openAll.setAttribute("data-open", open ? "1" : "0");
        openAll.textContent = open ? "Close all" : "Open all";
      });
    }
  }

  // Crosswalk: which frameworks are shown. The boxes themselves hide and show the columns
  // (the stylesheet does that); this keeps to the limit, remembers the choice, and hides
  // rows with nothing in the chosen columns when asked. The frameworks page carries the
  // same boxes under the same key, so this serves both, and a page already open follows a
  // choice made on the other.
  var cwRoot = document.querySelector("[data-cw-root]");
  if (cwRoot) {
    var cwBoxes = cwRoot.querySelectorAll("[data-cw-pick]");
    var cwMax = parseInt(cwRoot.getAttribute("data-max"), 10);   // 0 is no limit
    if (isNaN(cwMax)) { cwMax = 3; }
    var cwKey = cwRoot.getAttribute("data-store-key");
    var cwMessage = cwRoot.querySelector("[data-cw-message]");
    var cwOnly = cwRoot.querySelector("[data-cw-only]");
    var cwPlain = cwMessage ? cwMessage.textContent : "";
    var cwChosen = function () {
      return Array.prototype.filter.call(cwBoxes, function (b) { return b.checked; }).map(function (b) { return b.value; });
    };
    var cwCount = function () {
      var text = cwChosen().length + " of " + cwBoxes.length;
      each(cwRoot.querySelectorAll("[data-cw-count]"), function (el) { el.textContent = text; });
    };
    var cwApplyOnly = function () {
      var ids = cwChosen();
      each(cwRoot.querySelectorAll("#cw-table tbody tr"), function (row) {
        var keep = !cwOnly || !cwOnly.checked || ids.some(function (id) {
          var cell = row.querySelector('[data-cw="' + id + '"]');
          return cell && cell.textContent.trim() !== "";
        });
        if (keep) { row.removeAttribute("data-cw-empty"); } else { row.setAttribute("data-cw-empty", ""); }
      });
    };
    each(cwBoxes, function (box) {
      box.addEventListener("change", function () {
        if (box.checked && cwMax && cwChosen().length > cwMax) {
          box.checked = false;
          if (cwMessage) { cwMessage.textContent = "That would be more than " + cwMax + ". Untick one first, then tick this one."; }
          return;
        }
        if (cwMessage) { cwMessage.textContent = cwPlain; }
        store(cwKey, JSON.stringify(cwChosen()));
        cwCount();
        cwApplyOnly();
      });
    });
    if (cwOnly) { cwOnly.addEventListener("change", cwApplyOnly); }
    // Follows the remembered choice by the same rules as the page does when it loads:
    // unknown names are dropped, the limit holds, and an empty choice means the defaults.
    var cwSync = function (raw) {
      var want;
      try { want = JSON.parse(raw); } catch (e) { return; }
      if (!Array.isArray(want)) { return; }
      var known = Array.prototype.map.call(cwBoxes, function (b) { return b.value; });
      want = want.filter(function (id) { return known.indexOf(id) !== -1; });
      if (cwMax) { want = want.slice(0, cwMax); }
      each(cwBoxes, function (b) { b.checked = want.length ? want.indexOf(b.value) !== -1 : b.defaultChecked; });
      cwCount();
      cwApplyOnly();
    };
    // A choice made on the other page, in another tab...
    window.addEventListener("storage", function (event) {
      if (event.key === cwKey && event.newValue) { cwSync(event.newValue); }
    });
    // ...or in this tab, when Back brings this page out of the browser's memory as it was.
    window.addEventListener("pageshow", function (event) {
      var raw = event.persisted ? read(cwKey) : null;
      if (raw) { cwSync(raw); }
    });
  }

  // A link to a row that is closed, or sits inside something closed, opens it.
  function openForHash() {
    var id = window.location.hash.slice(1);
    if (!id) { return; }
    var target = document.getElementById(id);
    var group = target && target.closest ? target.closest("details") : null;
    if (group && !group.open) { group.open = true; target.scrollIntoView(); }
  }
  window.addEventListener("hashchange", openForHash);
  openForHash();

  // Copy link and print. Printing opens every disclosure and puts them back afterwards.
  var copy = document.querySelector("[data-copy-link]");
  if (copy) {
    copy.addEventListener("click", function () {
      var url = window.location.href;
      var done = function () { copy.textContent = "Link copied"; setTimeout(function () { copy.textContent = "Copy link"; }, 1500); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(done, function () { window.prompt("Copy this link", url); });
      } else {
        window.prompt("Copy this link", url);
      }
    });
  }
  var print = document.querySelector("[data-print]");
  if (print) { print.addEventListener("click", function () { window.print(); }); }
  var reopened = [];
  window.addEventListener("beforeprint", function () {
    each(document.querySelectorAll("details:not([open])"), function (el) {
      el.setAttribute("data-printing", ""); el.open = true; reopened.push(el);
    });
  });
  window.addEventListener("afterprint", function () {
    reopened.forEach(function (el) { el.open = false; el.removeAttribute("data-printing"); });
    reopened = [];
  });

  // On this page: mark the section being read.
  var toc = document.querySelector("[data-toc]");
  if (toc && "IntersectionObserver" in window) {
    var links = {};
    each(toc.querySelectorAll("a[href^='#']"), function (a) { links[decodeURIComponent(a.getAttribute("href").slice(1))] = a; });
    var visible = {};
    var mark = function () {
      var first = null;
      Object.keys(links).forEach(function (id) { if (visible[id] && first === null) { first = id; } });
      if (first === null) { return; }
      Object.keys(links).forEach(function (id) {
        if (id === first) { links[id].setAttribute("aria-current", "true"); } else { links[id].removeAttribute("aria-current"); }
      });
    };
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { visible[e.target.id] = e.isIntersecting; });
      mark();
    }, { rootMargin: "-64px 0px -60% 0px" });
    Object.keys(links).forEach(function (id) { var h = document.getElementById(id); if (h) { observer.observe(h); } });
  }

  // Sortable tables: select a column heading to sort by it; again to reverse.
  function cellKey(cell) {
    if (!cell) { return ""; }
    var marked = cell.querySelector("[data-sort]");
    return (marked ? marked.getAttribute("data-sort") : cell.textContent).trim().toLowerCase();
  }
  function naturalCompare(a, b) {
    return a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" });
  }
  each(document.querySelectorAll("table[data-sortable]"), function (table) {
    var heads = table.querySelectorAll("thead th");
    each(heads, function (th, index) {
      // The buttons are part of the page as built, so nothing moves when this runs.
      var button = th.querySelector("button.sort");
      if (!button) { return; }
      button.addEventListener("click", function () {
        var body = table.tBodies[0];
        var dir = th.getAttribute("aria-sort") === "ascending" ? "descending" : "ascending";
        each(heads, function (h) { h.removeAttribute("aria-sort"); });
        th.setAttribute("aria-sort", dir);
        var rows = Array.prototype.slice.call(body.rows);
        rows.sort(function (r1, r2) {
          var d = naturalCompare(cellKey(r1.cells[index]), cellKey(r2.cells[index]));
          return dir === "ascending" ? d : -d;
        });
        rows.forEach(function (r) { body.appendChild(r); });
      });
    });
  });

  // Row filters: an input names the tables it filters.
  each(document.querySelectorAll("[data-filter-for]"), function (input) {
    var ids = input.getAttribute("data-filter-for").split(/\s+/);
    var apply = function () {
      var words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
      ids.forEach(function (id) {
        var table = document.getElementById(id);
        if (!table || !table.tBodies[0]) { return; }
        var shown = 0, rows = table.tBodies[0].rows;
        each(rows, function (row) {
          var text = row.textContent.toLowerCase();
          var ok = words.every(function (w) { return text.indexOf(w) !== -1; });
          row.hidden = !ok;
          if (ok) { shown += 1; }
        });
        var count = document.querySelector('[data-filter-count="' + id + '"]');
        if (count) { count.textContent = words.length ? shown + " of " + rows.length + " rows shown" : ""; }
      });
    };
    input.addEventListener("input", apply);
  });

  // Site maintenance: when the page comes from the serve command, its buttons come alive.
  // Opened from disk, or from a server that does not answer, the page stays as built.
  var maint = document.querySelector("[data-actions]");
  if (maint && /^https?:$/.test(window.location.protocol) && window.fetch) {
    var maintName = maint.getAttribute("data-site-name") || "";
    var maintStatus = maint.querySelector("[data-action-status]");
    var maintConfirm = maint.querySelector("[data-confirm]");
    var maintButtons = maint.querySelectorAll("button[data-action]");
    var maintToken = null, maintOn = {}, maintBusy = false, maintDone = false;
    var maintRefresh = function () {
      each(maintButtons, function (b) {
        var name = b.getAttribute("data-action");
        var ok = !maintBusy && !maintDone && maintOn[name] === true;
        if (name === "reset") { ok = ok && !!maintConfirm && maintConfirm.value.trim() === maintName; }
        b.disabled = !ok;
      });
    };
    var maintLine = function (text) {
      maintStatus.appendChild(document.createElement("br"));
      maintStatus.appendChild(document.createTextNode(text));
    };
    var maintLink = function (href, text) {
      var a = document.createElement("a");
      a.setAttribute("href", href);
      a.textContent = text;
      maintStatus.appendChild(document.createTextNode(" "));
      maintStatus.appendChild(a);
    };
    var maintShow = function (name, data) {
      if (!maintStatus) { return; }
      var lines = String(data.message || "").split("\n");
      maintStatus.textContent = lines[0];
      lines.slice(1).forEach(maintLine);
      if (data.ok && name === "reset") {
        if (Array.isArray(data.removed) && data.removed.length) { maintLine("Removed: " + data.removed.join(", ") + "."); }
        if (data.backup) { maintLine("A copy of what was there is in " + data.backup + "."); }
        maintLink("index.html", "Go to the overview");
      } else if (data.ok && name === "rebuild") {
        maintLink(window.location.href.split("#")[0], "Reload this page");
      }
      if (Array.isArray(data.warnings)) { data.warnings.forEach(function (w) { maintLine("Warning: " + w); }); }
    };
    var maintRun = function (name) {
      if (maintBusy || !maintToken) { return; }
      maintBusy = true;
      maintRefresh();
      if (maintStatus) { maintStatus.textContent = "Working..."; }
      var body = name === "reset" ? { confirm: maintConfirm ? maintConfirm.value.trim() : "" } : {};
      fetch("_actions/" + name, {
        method: "POST", cache: "no-store", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-Site-Token": maintToken },
        body: JSON.stringify(body)
      }).then(function (r) {
        // A page left open across a restart of the server holds a token it no longer knows.
        if (r.status === 404) { return { ok: false, message: "This page is out of date. Reload it and try again." }; }
        return r.json().then(null, function () {
          return { ok: false, message: "The server gave an answer that could not be read (" + r.status + ")." };
        });
      }).then(function (data) {
        maintBusy = false;
        if (data.ok && name === "reset") { maintDone = true; }
        maintShow(name, data);
        maintRefresh();
      }, function () {
        maintBusy = false;
        maintShow(name, { ok: false, message: "The server could not be reached. Is the serve command still running?" });
        maintRefresh();
      });
    };
    fetch("_actions/status", { cache: "no-store", credentials: "same-origin" }).then(function (r) {
      if (!r.ok) { throw new Error("no actions"); }
      return r.json();
    }).then(function (data) {
      if (!data || typeof data.token !== "string" || !data.actions) { return; }
      maintToken = data.token;
      maintOn = data.actions;
      if (typeof data.site_name === "string" && data.site_name) { maintName = data.site_name; }
      each(maintButtons, function (b) {
        b.addEventListener("click", function () { maintRun(b.getAttribute("data-action")); });
      });
      if (maintConfirm) { maintConfirm.addEventListener("input", maintRefresh); }
      maintRefresh();
      if (maintStatus) { maintStatus.textContent = "Served from this computer. The buttons are live."; }
    }, function () {});
  }

  // "/" puts the cursor in the search box.
  var box = document.querySelector('.search input[name="q"]');
  document.addEventListener("keydown", function (e) {
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey || !box) { return; }
    var t = e.target, tag = t && t.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (t && t.isContentEditable)) { return; }
    e.preventDefault();
    box.focus();
  });

  // Search: runs on the search page once the index script has loaded, and again as the
  // query is typed.
  var results = document.querySelector("[data-search-results]");
  if (!results) { return; }
  var heading = document.querySelector("[data-search-query]");
  var tools = document.querySelector("[data-search-tools]");
  var groupSelect = document.querySelector("[data-search-group]");
  var countEl = document.querySelector("[data-search-count]");
  var index = window.AIMS_SEARCH;

  function countIn(lower, word) {
    var n = 0, i = 0;
    while ((i = lower.indexOf(word, i)) !== -1) { n += 1; i += word.length; if (n >= 5) { break; } }
    return n;
  }
  // The snippet is cut and marked on the raw text, and each piece is escaped as it is
  // joined, so a query can never match inside an entity or inside a mark it made.
  function snippet(text, word, words) {
    var lower = text.toLowerCase();
    var at = lower.indexOf(word);
    if (at === -1) { return escapeHtml(text.slice(0, 160)); }
    var start = Math.max(0, at - 60);
    var end = Math.min(text.length, at + 100);
    var piece = text.slice(start, end), low = piece.toLowerCase();
    var spans = [];
    words.forEach(function (w) {
      var i = 0;
      while ((i = low.indexOf(w, i)) !== -1) { spans.push([i, i + w.length]); i += w.length; }
    });
    spans.sort(function (a, b) { return a[0] - b[0] || b[1] - a[1]; });
    var out = start > 0 ? "…" : "", pos = 0;
    spans.forEach(function (s) {
      if (s[0] < pos) { return; }
      out += escapeHtml(piece.slice(pos, s[0])) + "<mark>" + escapeHtml(piece.slice(s[0], s[1])) + "</mark>";
      pos = s[1];
    });
    return out + escapeHtml(piece.slice(pos)) + (end < text.length ? "…" : "");
  }

  // Ranking: documents whose title (the heading or the manifest title) matches more of
  // the query words come first, whatever their body score; then the exact phrase; then
  // the body score (heading hits 3, body hits 1 each, capped at 5 per word per section).
  function score(query) {
    var words = query.toLowerCase().split(/\s+/).filter(Boolean);
    var phrase = query.toLowerCase();
    var scored = [];
    index.docs.forEach(function (doc) {
      var titleText = (doc.title + " " + (doc.alt || "")).toLowerCase();
      var titleHits = 0, total = 0, best = null, bestScore = -1, bestWord = words[0], phraseHit = 0;
      words.forEach(function (w) { if (titleText.indexOf(w) !== -1) { titleHits += 1; } });
      var titleFull = titleHits === words.length ? 1 : 0;
      if (titleText.indexOf(phrase) !== -1) { phraseHit = 3; }
      doc.sections.forEach(function (sec) {
        var s = 0, body = (sec.t || "").toLowerCase(), head = (sec.h || "").toLowerCase();
        words.forEach(function (w) {
          if (head.indexOf(w) !== -1) { s += 3; }
          s += countIn(body, w);
        });
        if (words.length > 1) {
          if (head.indexOf(phrase) !== -1) { s += 12; phraseHit = Math.max(phraseHit, 2); }
          if (body.indexOf(phrase) !== -1) { s += 8; phraseHit = Math.max(phraseHit, 1); }
        }
        if (s > bestScore) {
          bestScore = s; best = sec;
          bestWord = words.filter(function (w) { return body.indexOf(w) !== -1; })[0] || words[0];
        }
        total += s;
      });
      if (titleHits > 0 || total > 0) {
        scored.push({ doc: doc, titleFull: titleFull, titleHits: titleHits, phraseHit: phraseHit, score: total, section: best, word: bestWord });
      }
    });
    scored.sort(function (a, b) {
      return b.titleFull - a.titleFull || b.phraseHit - a.phraseHit || b.titleHits - a.titleHits || b.score - a.score || a.doc.title.localeCompare(b.doc.title);
    });
    return { list: scored, words: words };
  }

  function renderList(list, title, words) {
    if (!list.length) { return ""; }
    var html = "<h2>" + title + " <span class=\"muted small\">" + list.length + "</span></h2>";
    list.forEach(function (r) {
      var href = r.doc.href + (r.section && r.section.a ? "#" + encodeURIComponent(r.section.a) : "");
      html += "<div class=\"result\"><a href=\"" + escapeHtml(href) + "\">" + escapeHtml(r.doc.title) + "</a>";
      html += "<div class=\"where\">" + escapeHtml(r.doc.group) + (r.section && r.section.h ? " · " + escapeHtml(r.section.h) : "") + "</div>";
      html += "<div class=\"snippet\">" + (r.section ? snippet(r.section.t || "", r.word, words) : "") + "</div></div>";
    });
    return html;
  }

  var lastGroups = "";
  function run(query, keepGroup) {
    if (heading) { heading.textContent = query ? 'Results for "' + query + '"' : "Search"; }
    if (!query) {
      results.innerHTML = "<p class=\"muted\">Type a word or phrase in the search box.</p>";
      if (tools) { tools.hidden = true; }
      return;
    }
    if (!index || !index.docs) {
      results.innerHTML = "<p class=\"muted\">The search index did not load. Rebuild the site.</p>";
      return;
    }
    var found = score(query);
    var groups = [];
    found.list.forEach(function (r) { if (groups.indexOf(r.doc.group) === -1) { groups.push(r.doc.group); } });
    groups.sort();
    if (groupSelect && groups.join("|") !== lastGroups) {
      var chosen = keepGroup ? groupSelect.value : "";
      groupSelect.innerHTML = "<option value=\"\">all groups</option>" + groups.map(function (g) {
        return "<option value=\"" + escapeHtml(g) + "\">" + escapeHtml(g) + "</option>";
      }).join("");
      groupSelect.value = groups.indexOf(chosen) !== -1 ? chosen : "";
      lastGroups = groups.join("|");
    }
    var only = groupSelect ? groupSelect.value : "";
    var list = only ? found.list.filter(function (r) { return r.doc.group === only; }) : found.list;
    if (tools) { tools.hidden = found.list.length === 0; }
    if (countEl) { countEl.textContent = list.length + (list.length === 1 ? " document" : " documents"); }
    var aims = list.filter(function (r) { return r.doc.kind === "aims"; });
    var legal = list.filter(function (r) { return r.doc.kind === "legal"; });
    var out = renderList(aims, "Documents", found.words) + renderList(legal, "Legal texts", found.words);
    results.innerHTML = out || "<p class=\"muted\">Nothing matched. Try fewer or shorter words.</p>";
  }

  var params = new URLSearchParams(window.location.search);
  var query = (params.get("q") || "").trim();
  if (box) {
    box.value = query;
    var timer = null;
    box.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        var q = box.value.trim();
        if (window.history && window.history.replaceState) {
          try { window.history.replaceState(null, "", q ? "?q=" + encodeURIComponent(q) : window.location.pathname); } catch (e) {}
        }
        run(q, true);
      }, 150);
    });
  }
  if (groupSelect) { groupSelect.addEventListener("change", function () { run(box ? box.value.trim() : query, true); }); }
  run(query, false);
})();
