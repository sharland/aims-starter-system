/* Editing: the Edit and Ask an AI buttons on a document's page, and the edit page itself.
   The buttons are built hidden. They are shown only when the page came from the site's own
   server (the serve command) and that server says editing is on. Opened from disk, from a
   plain web server or from another computer, the page stays exactly as built. The edit page
   asks the same server for a document, shows it for changing and saves it through the server. */
(function () {
  "use strict";

  if (!/^https?:$/.test(window.location.protocol) || !window.fetch) { return; }
  var editLink = document.querySelector("[data-edit]");
  var askButton = document.querySelector("[data-ask-ai]");
  var editorRoot = document.querySelector("[data-editor]");
  if (!editLink && !askButton && !editorRoot) { return; }

  // The site root is the part of this script's own address that comes before assets/edit.js.
  var me = document.currentScript || document.querySelector('script[src*="assets/edit.js"]');
  var src = me ? me.getAttribute("src") || "" : "";
  var marker = src.indexOf("assets/edit.js");
  if (marker === -1) { return; }
  var root = src.slice(0, marker);

  var MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
                "September", "October", "November", "December"];
  var today = function () {
    var d = new Date();
    return d.getDate() + " " + MONTHS[d.getMonth()] + " " + d.getFullYear();
  };

  // One value from this page's address, or an empty string.
  var param = function (name) {
    var pairs = window.location.search.replace(/^\?/, "").split("&");
    for (var i = 0; i < pairs.length; i++) {
      var at = pairs[i].indexOf("=");
      var key = at === -1 ? pairs[i] : pairs[i].slice(0, at);
      try {
        if (decodeURIComponent(key) === name) {
          return at === -1 ? "" : decodeURIComponent(pairs[i].slice(at + 1).replace(/\+/g, " "));
        }
      } catch (e) { /* a malformed address part is skipped */ }
    }
    return "";
  };
  var dropParam = function (name) {
    if (!window.history || !window.history.replaceState) { return; }
    var keep = [];
    var pairs = window.location.search.replace(/^\?/, "").split("&");
    for (var i = 0; i < pairs.length; i++) {
      if (!pairs[i]) { continue; }
      var at = pairs[i].indexOf("=");
      var key = at === -1 ? pairs[i] : pairs[i].slice(0, at);
      var same = false;
      try { same = decodeURIComponent(key) === name; } catch (e) { same = false; }
      if (!same) { keep.push(pairs[i]); }
    }
    window.history.replaceState(null, "", window.location.pathname + (keep.length ? "?" + keep.join("&") : "") + window.location.hash);
  };

  /* ---- A document's page: the buttons and the saved line ---- */

  var panel = document.querySelector("[data-ai-panel]");
  var box = panel ? panel.querySelector("[data-ai-change]") : null;
  var shown = panel ? panel.querySelector("[data-ai-prompt]") : null;
  var copy = panel ? panel.querySelector("[data-ai-copy]") : null;
  var note = panel ? panel.querySelector("[data-ai-status]") : null;
  var template = shown ? shown.textContent : "";
  var changeSlot = panel ? panel.getAttribute("data-slot") || "" : "";
  var dateSlot = panel ? panel.getAttribute("data-date-slot") || "" : "";

  // The instruction as it reads now: the day's date and what the editor has typed.
  var instruction = function () {
    var text = template;
    if (dateSlot) { text = text.split(dateSlot).join(today()); }
    var change = box ? box.value.trim() : "";
    if (changeSlot && change) {
      text = text.replace(changeSlot, function () { return change; });
    }
    return text;
  };
  var refresh = function () {
    if (shown) { shown.textContent = instruction(); }
    if (note) { note.textContent = ""; }
  };

  var selectInstruction = function () {
    var range = document.createRange();
    range.selectNodeContents(shown);
    var sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  };
  var say = function (text) { if (note) { note.textContent = text; } };

  var wire = function () {
    if (askButton && panel) {
      askButton.addEventListener("click", function () {
        panel.hidden = !panel.hidden;
        askButton.setAttribute("aria-expanded", panel.hidden ? "false" : "true");
        if (!panel.hidden) { refresh(); if (box) { box.focus(); } }
      });
    }
    if (box) { box.addEventListener("input", refresh); }
    if (copy && shown) {
      copy.addEventListener("click", function () {
        var text = instruction();
        var fallback = function () { selectInstruction(); say("Press Ctrl+C to copy"); };
        var pending = null;
        try {
          if (navigator.clipboard && navigator.clipboard.writeText) { pending = navigator.clipboard.writeText(text); }
        } catch (e) { pending = null; }
        if (pending && pending.then) {
          pending.then(function () { say("Copied"); }, fallback);
        } else {
          fallback();
        }
      });
    }
  };

  // After a save the editor lands here with ?saved=<where the old copy went>.
  var showSaved = function () {
    var backup = param("saved");
    if (!backup) { return; }
    var actions = document.querySelector(".actions");
    if (actions && actions.parentNode) {
      var line = document.createElement("p");
      line.className = "editor-note";
      line.setAttribute("role", "status");
      line.textContent = "Saved. A copy of the old version is in " + backup + ".";
      actions.parentNode.insertBefore(line, actions);
    }
    dropParam("saved");
  };

  // The buttons appear only once their listeners are in place.
  var reveal = function () {
    wire();
    if (editLink) { editLink.hidden = false; }
    if (askButton) { askButton.hidden = false; }
    showSaved();
  };

  /* ---- The edit page ---- */

  var WHOLE = "\u0001whole";       // the value of the "As written" choice; never a real review kind
  var OUT_OF_DATE = "This page is out of date. Reload it and try again.";
  var NO_ANSWER = "The site's server did not answer. Check that it is still running, then try again.";
  var NOT_UNDERSTOOD = "The site's server gave an answer this page does not understand.";

  var openEditor = function (siteName, token) {
    var doc = param("doc");
    var q = function (sel) { return editorRoot.querySelector(sel); };
    var startLine = q("[data-editor-start]");
    if (!doc) {
      // Opened through the server with editing on, but with no document named.
      if (startLine) {
        startLine.textContent = "Open a document and press Edit. ";
        var list = document.createElement("a");
        list.href = root + "documents.html";
        list.textContent = "Go to the documents";
        startLine.appendChild(list);
      }
      return;
    }

    var bodyBox = q("[data-editor-body]");
    var titleOut = q("[data-editor-title]");
    var pathOut = q("[data-editor-path]");
    var message = q("[data-editor-message]");
    var form = q("[data-editor-form]");
    var field = function (name) { return form.querySelector('[data-field="' + name + '"]'); };
    var fTitle = field("title");
    var fStatus = field("status");
    var fOwner = field("owner");
    var fNext = field("next-review");
    var fKind = field("review-kind");
    var fDate = field("review-date");
    var fNote = field("review-note");
    var fWhole = field("review-whole");
    var extraBox = q("[data-extra-rows]");
    var lastNote = q("[data-last-edited-note]");
    var wholeButton = q("[data-whole-file]");
    var text = q("[data-editor-text]");
    var preview = q("[data-editor-preview]");
    var warnings = q("[data-editor-warnings]");
    var choice = q("[data-approved-choice]");
    var saveButton = q("[data-save]");
    var cancelButton = q("[data-cancel]");
    var statusOut = q("[data-editor-status]");
    var clashBox = q("[data-editor-clash]");
    var clashCopy = q("[data-clash-copy]");
    var clashLoad = q("[data-clash-load]");
    var oldBox = q("[data-editor-old]");
    var oldText = q("[data-editor-old-text]");
    var oldDrop = q("[data-editor-old-drop]");
    var mixedNote = q("[data-editor-mixed]");

    // E holds what the page knows about the document it has open. holdWarnings: the list shows
    // a save's warnings, which a preview does not replace until the editor changes something.
    // asideNew: text was set aside during this visit (text restored from storage does not count).
    var E = { src: null, base: "", mode: "form", rows: [], extras: [], nextAdded: false,
              initialSnap: "", dirty: false, saving: false, leaving: false, keep: "", wired: false,
              dead: false, deadMessage: "", holdWarnings: false, asideNew: false };
    var seq = 0;
    var timer = null;

    var post = function (name, body) {
      var failed = { ok: false, message: NOT_UNDERSTOOD };
      return fetch(root + "_actions/edit/" + name, {
        method: "POST", cache: "no-store", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-Site-Token": token },
        body: JSON.stringify(body)
      }).then(function (r) {
        if (r.status === 404) { return { ok: false, message: OUT_OF_DATE }; }
        return r.json().then(function (a) { return a && typeof a === "object" ? a : failed; }, function () { return failed; });
      }, function () { return { ok: false, message: NO_ANSWER }; });
    };

    // A message under the title. keep: "" goes at the next good preview, "edit" at the next
    // change by the editor, "clash" only when the new version is loaded.
    var tell = function (words, problem, keep) {
      E.keep = words ? keep || "" : "";
      message.textContent = words;
      message.hidden = !words;
      if (problem) { message.classList.add("problem"); } else { message.classList.remove("problem"); }
    };

    var draftKey = function () { return "aims-edit:" + siteName + ":" + doc; };
    var stored = function () {
      try {
        var raw = window.localStorage.getItem(draftKey());
        return raw ? JSON.parse(raw) : null;
      } catch (e) { return null; }
    };
    var dropDraft = function () {
      try { window.localStorage.removeItem(draftKey()); } catch (e) { /* no storage: nothing to clear */ }
    };

    // Text the editor set aside (a stale draft, or what was typed before loading a new version)
    // lives under its own key until it is discarded. The current draft never touches it.
    var asideKey = function () { return "aims-edit-old:" + siteName + ":" + doc; };
    var asideStored = function () {
      try { return window.localStorage.getItem(asideKey()) || ""; } catch (e) { return ""; }
    };
    var showAside = function (words) {
      oldText.value = words;
      oldBox.hidden = !words.trim();
    };
    // fromStore: the text comes from what was stored before this visit, so it does not by
    // itself make the leave and Cancel prompts fire.
    var setAside = function (words, fromStore) {
      if (!words || !words.trim()) { return; }
      var have = oldText.value || asideStored();
      if (have.indexOf(words) === -1) {
        have = have ? have + "\n\n----\n\n" + words : words;
        if (!fromStore) { E.asideNew = true; }
      }
      try { window.localStorage.setItem(asideKey(), have); } catch (e) { /* storage off: the box still shows it */ }
      showAside(have);
    };
    var dropAside = function () {
      try { window.localStorage.removeItem(asideKey()); } catch (e) { /* nothing stored */ }
      E.asideNew = false;
      showAside("");
    };
    // Text set aside during this visit, still on show: the one kind the prompts warn about.
    var asideActive = function () { return E.asideNew && !oldBox.hidden && oldText.value.trim() !== ""; };

    // While a request that uses the text is on its way, nothing can be typed that it would not carry.
    var lock = function (on) {
      text.readOnly = on;
      var all = editorRoot.querySelectorAll("[data-editor-form] input, [data-editor-form] select, [data-editor-form] button, [data-approved-choice] input, [data-editor-clash] button, [data-save], [data-cancel]");
      for (var i = 0; i < all.length; i++) { all[i].disabled = on; }
    };
    var STALE = "This document changed on disk after you opened it, so a save will be refused. Copy your text, then load the new version.";

    var clear = function (node) { while (node.firstChild) { node.removeChild(node.firstChild); } };
    var option = function (select, value, label) {
      var o = document.createElement("option");
      o.value = value;
      o.textContent = label;
      select.appendChild(o);
    };
    var visible = function (ctl, on) { ctl.parentNode.hidden = !on; };
    var remember = function (ctl) { ctl.aimsInitial = ctl.value; };
    var isApproved = function (kind) { return kind.indexOf("Approved by") === 0; };

    // What a box sends: the original row text when the editor left it alone, else what is in it.
    var plain = function (ctl, orig) {
      return function () { return ctl.value === ctl.aimsInitial ? orig : ctl.value.trim(); };
    };

    var composeKind = function (kind) {
      var v = kind;
      if (isApproved(kind) && fDate.value.trim()) { v += ", " + fDate.value.trim(); }
      if (fNote.value.trim()) { v += "; " + fNote.value.trim(); }
      return v;
    };
    var reviewValue = function (orig) {
      if (fKind.value === fKind.aimsInitial && fDate.value === fDate.aimsInitial &&
          fNote.value === fNote.aimsInitial && fWhole.value === fWhole.aimsInitial) { return orig; }
      if (fKind.value === WHOLE) { return fWhole.value.trim(); }
      return composeKind(fKind.value);
    };
    var showReview = function () {
      var whole = fKind.value === WHOLE;
      visible(fDate, isApproved(fKind.value));
      visible(fNote, !whole);
      visible(fWhole, whole);
    };

    /* ---- Putting a document on the page ---- */

    var fillForm = function (s) {
      E.rows = [];
      E.extras = [];
      E.nextAdded = false;
      clear(fStatus); clear(fKind); clear(extraBox);
      var boxes = [fStatus, fOwner, fNext, fKind, fDate, fNote, fWhole];
      for (var b = 0; b < boxes.length; b++) { visible(boxes[b], false); }
      fOwner.value = ""; fNext.value = ""; fDate.value = ""; fNote.value = ""; fWhole.value = "";
      lastNote.textContent = "";
      fTitle.value = s.head_title;
      remember(fTitle);

      // Rows are found by label whatever its case, as the build finds them; each is sent back
      // under the label exactly as the server gave it.
      var used = {};
      for (var i = 0; i < s.rows.length; i++) {
        var label = s.rows[i][0];
        var key = String(label).toLowerCase();
        var orig = s.rows[i][1];
        var def = { label: label, orig: orig, get: function () { return this.orig; } };
        if (key === "status" && !used.status) {
          used.status = true;
          for (var k = 0; k < s.statuses.length; k++) { option(fStatus, s.statuses[k], s.statuses[k]); }
          if (s.statuses.indexOf(orig) === -1) { option(fStatus, orig, orig); }
          fStatus.value = orig;
          remember(fStatus);
          visible(fStatus, true);
          def.get = plain(fStatus, orig);
        } else if (key === "owner" && !used.owner) {
          used.owner = true;
          fOwner.value = orig; remember(fOwner); visible(fOwner, true);
          def.get = plain(fOwner, orig);
        } else if (key === "next review" && !used.next) {
          used.next = true;
          fNext.value = orig; remember(fNext); visible(fNext, true);
          def.get = plain(fNext, orig);
        } else if (key === "last edited" && !used.last) {
          used.last = true;
          lastNote.textContent = "Last edited: " + orig + ". It is set to today when the text changes.";
        } else if (key === "review" && !used.review) {
          used.review = true;
          var rv = s.review || {};
          var kinds = ["Author-reviewed", "Independently reviewed"];
          if (s.approver) { kinds.push("Approved by " + s.approver); }
          if (rv.exact && kinds.indexOf(rv.kind) === -1) { kinds.push(rv.kind); }
          for (var n = 0; n < kinds.length; n++) { option(fKind, kinds[n], kinds[n]); }
          option(fKind, WHOLE, "As written");
          fKind.value = rv.exact ? rv.kind : WHOLE;
          fDate.value = rv.exact ? rv.date : "";
          fNote.value = rv.exact ? rv.note : "";
          fWhole.value = orig;
          remember(fKind); remember(fDate); remember(fNote); remember(fWhole);
          E.prevKind = fKind.value;
          visible(fKind, true);
          showReview();
          def.get = (function (o) { return function () { return reviewValue(o); }; })(orig);
        } else {
          var wrap = document.createElement("label");
          wrap.appendChild(document.createTextNode(label));
          var input = document.createElement("input");
          input.type = "text";
          input.value = orig;
          remember(input);
          wrap.appendChild(input);
          extraBox.appendChild(wrap);
          E.extras.push(input);
          def.get = plain(input, orig);
        }
        E.rows.push(def);
      }
      if (!used.next) {
        E.nextAdded = true;
        remember(fNext);
        visible(fNext, true);
      }
    };

    var rowsOut = function () {
      var out = [];
      for (var i = 0; i < E.rows.length; i++) { out.push([E.rows[i].label, E.rows[i].get()]); }
      if (E.nextAdded && fNext.value.trim()) { out.push(["Next review", fNext.value.trim()]); }
      return out;
    };

    var approvedValue = function () {
      if (choice.hidden) { return null; }
      var radios = choice.querySelectorAll('input[name="approved"]');
      for (var i = 0; i < radios.length; i++) { if (radios[i].checked) { return radios[i].value; } }
      return null;
    };

    var buildChange = function (withApproved) {
      var c;
      if (E.mode === "whole") {
        c = { mode: "whole", text: text.value };
      } else {
        c = { mode: "form", title: fTitle.value === fTitle.aimsInitial ? E.src.head_title : fTitle.value.trim(),
              rows: rowsOut(), body: text.value };
      }
      if (withApproved) { c.approved = approvedValue(); }
      return c;
    };

    // The header boxes whose value the editor changed, as label and value, for a plain copy.
    var touched = function () {
      var out = [];
      if (E.mode !== "form") { return out; }
      var c = buildChange(false);
      if (c.title !== E.src.head_title) { out.push(["Title", c.title]); }
      for (var i = 0; i < c.rows.length; i++) {
        if (i >= E.src.rows.length || c.rows[i][1] !== E.src.rows[i][1]) { out.push([c.rows[i][0], c.rows[i][1]]); }
      }
      return out;
    };
    var plainText = function () {
      var lines = touched();
      var head = "";
      for (var i = 0; i < lines.length; i++) { head += lines[i][0] + ": " + lines[i][1] + "\n"; }
      return (head ? head + "\n" : "") + text.value;
    };

    var updateStatus = function () {
      statusOut.textContent = E.saving ? "Saving" : (E.dirty ? "Unsaved changes" : "");
    };

    var controlState = function () {
      var extra = [];
      for (var i = 0; i < E.extras.length; i++) { extra.push(E.extras[i].value); }
      return { title: fTitle.value, status: fStatus.value, owner: fOwner.value, next: fNext.value,
               kind: fKind.value, date: fDate.value, note: fNote.value, whole: fWhole.value, extra: extra };
    };
    var writeDraft = function () {
      try {
        if (!E.dirty) { dropDraft(); return; }
        window.localStorage.setItem(draftKey(), JSON.stringify({
          base: E.base, mode: E.mode, text: text.value, ctl: E.mode === "form" ? controlState() : null, plain: plainText()
        }));
      } catch (e) { /* storage full or off: the draft is simply not kept */ }
    };

    var snapshot = function () { return JSON.stringify(buildChange(false)); };

    var fill = function (s) {
      E.src = s;
      E.base = s.base;
      E.mode = s.mode;
      titleOut.textContent = s.title;
      pathOut.textContent = s.rel;
      if (mixedNote) { mixedNote.hidden = s.mixed_endings !== true; }
      form.hidden = s.mode !== "form";
      if (s.mode === "form") {
        fillForm(s);
        text.value = s.body;
      } else {
        text.value = s.text;
        tell("This document's header cannot be read by the build, so it is edited as text and saved exactly as typed.", false, "edit");
      }
      E.initialSnap = snapshot();
      E.dirty = false;
      updateStatus();
    };

    /* ---- Preview ---- */

    var showClash = function (words) {
      tell(words, true, "clash");
      clashBox.hidden = false;
    };

    var applyPreview = function (a) {
      if (!a.ok) { tell(a.message || NOT_UNDERSTOOD, true, ""); return; }
      if (typeof a.html === "string") { preview.innerHTML = a.html; }    // the one place the page takes server markup
      if (!E.holdWarnings) {                         // a save's list stays until the editor changes something
        clear(warnings);
        var list = a.warnings || [];
        for (var i = 0; i < list.length; i++) {
          var li = document.createElement("li");
          li.textContent = String(list[i]);
          warnings.appendChild(li);
        }
      }
      choice.hidden = !a.approved_choice;
      if (choice.hidden) {
        var radios = choice.querySelectorAll('input[name="approved"]');
        for (var r = 0; r < radios.length; r++) { radios[r].checked = false; }
      }
      if (a.stale) {
        showClash(STALE);
      } else if (!E.keep) {
        tell("", false, "");
      }
    };

    var sendPreview = function () {
      window.clearTimeout(timer);
      var mine = ++seq;
      post("preview", { doc: doc, base: E.base, change: buildChange(true) }).then(function (a) {
        if (mine !== seq) { return; }                  // a newer request was sent: this answer is old
        applyPreview(a);
      });
    };

    var changed = function () {
      if (E.keep === "edit") { tell("", false, ""); }
      E.holdWarnings = false;                        // the next preview's list replaces the save's
      E.dirty = snapshot() !== E.initialSnap;
      updateStatus();
      writeDraft();
      window.clearTimeout(timer);
      timer = window.setTimeout(sendPreview, 500);
    };

    /* ---- Whole file mode ---- */

    var toWhole = function (full) {
      E.mode = "whole";
      form.hidden = true;
      text.value = full;
      E.initialSnap = JSON.stringify({ mode: "whole", text: E.src.text });
    };
    var goWhole = function () {
      if (E.mode !== "form" || E.saving || E.switching || E.dead) { return; }
      // The server composes the whole file from the form as it stands, so header edits come along.
      E.switching = true;
      window.clearTimeout(timer);
      var mine = ++seq;
      lock(true);
      post("preview", { doc: doc, base: E.base, change: buildChange(true) }).then(function (a) {
        E.switching = false;
        lock(false);
        if (mine !== seq) { return; }                  // no longer the current request: ignore it
        if (a.ok && a.stale) {                         // the file on disk is not the one this page opened
          showClash(STALE);
          return;
        }
        if (!a.ok || typeof a.text !== "string") {
          tell(a.ok ? NOT_UNDERSTOOD : (a.message || NOT_UNDERSTOOD), true, "edit");
          sendPreview();
          return;
        }
        toWhole(a.text);
        tell("You are editing the whole file, header table included. Last edited and the approval choice still apply. Only Cancel takes you back.", false, "edit");
        changed();
      });
    };

    /* ---- Drafts ---- */

    var restore = function (d) {
      if (d.mode === "whole") {
        if (E.mode === "form") { toWhole(String(d.text)); } else { text.value = String(d.text); }
        return true;
      }
      if (E.mode !== "form" || !d.ctl) { return false; }
      var c = d.ctl;
      var put = function (ctl, v) {
        if (typeof v !== "string") { return; }
        if (ctl.tagName === "SELECT") {
          for (var i = 0; i < ctl.options.length; i++) { if (ctl.options[i].value === v) { ctl.value = v; return; } }
          return;
        }
        ctl.value = v;
      };
      put(fTitle, c.title); put(fStatus, c.status); put(fOwner, c.owner); put(fNext, c.next);
      put(fKind, c.kind); put(fDate, c.date); put(fNote, c.note); put(fWhole, c.whole);
      for (var i = 0; i < E.extras.length && c.extra && i < c.extra.length; i++) { put(E.extras[i], c.extra[i]); }
      if (!fKind.parentNode.hidden) { E.prevKind = fKind.value; showReview(); }
      text.value = String(d.text);
      return true;
    };
    var offerDraft = function () {
      var d = stored();
      if (!d || typeof d !== "object") { return; }
      if (d.base === E.base) {
        if (restore(d)) {
          E.dirty = snapshot() !== E.initialSnap;
          updateStatus();
          tell("Restored what you had typed here before. Save it or cancel to clear it.", false, "edit");
        }
      } else {
        // A draft of another version is not restored; it is set aside and kept until discarded.
        setAside(typeof d.plain === "string" ? d.plain : "", true);
        dropDraft();
      }
    };

    /* ---- Save, cancel, clash ---- */

    var copyOut = function (words) {
      var pending = null;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) { pending = navigator.clipboard.writeText(words); }
      } catch (e) { pending = null; }
      var fallback = function () {
        setAside(words);
        oldText.focus();
        oldText.select();
        statusOut.textContent = "Press Ctrl+C to copy";
      };
      if (pending && pending.then) {
        pending.then(function () { statusOut.textContent = "Copied"; }, fallback);
      } else {
        fallback();
      }
    };

    var load = function (keepOld) {
      var old = plainText();
      return post("source", { doc: doc }).then(function (a) {
        if (!a.ok) { showClash(a.message || NOT_UNDERSTOOD); return false; }
        window.clearTimeout(timer);
        seq++;
        if (keepOld && E.dirty) { setAside(old); }
        clashBox.hidden = true;
        tell("", false, "");
        E.holdWarnings = false;
        if (E.dead) {                                  // the document is back, so it can be saved again
          E.dead = false;
          E.deadMessage = "";
          if (!E.saving) { saveButton.disabled = false; }
        }
        fill(a);
        dropDraft();
        sendPreview();
        return true;
      });
    };

    var leave = function (href) {
      E.leaving = true;
      E.dirty = false;
      window.location.href = href;
    };

    var save = function () {
      if (E.saving) { return; }
      if (E.dead) {                                    // the saved document could not be loaded again
        tell(E.deadMessage, true, "clash");
        return;
      }
      if (!choice.hidden && approvedValue() === null) {
        tell("This document is approved. Choose one of the two options above before saving.", true, "edit");
        return;
      }
      if (E.switching) { return; }
      E.saving = true;
      window.clearTimeout(timer);
      seq++;                                           // any preview still on its way is now old
      var sent = buildChange(true);
      lock(true);                                      // nothing can be typed that this save would not carry
      updateStatus();
      post("save", { doc: doc, base: E.base, change: sent }).then(function (a) {
        var release = function () { E.saving = false; lock(false); updateStatus(); };
        if (!a.ok || !a.changed) { release(); }
        if (!a.ok) {
          if (a.clash) {
            showClash(a.message);
          } else {
            tell(a.message || NOT_UNDERSTOOD, true, "edit");
            sendPreview();                             // brings back the approval choice, among other things
          }
          return;
        }
        if (!a.changed) {
          E.base = a.base || E.base;
          E.initialSnap = snapshot();
          E.dirty = false;
          dropDraft();
          updateStatus();
          tell("Nothing changed, so nothing was saved.", false, "edit");
          sendPreview();
          return;
        }
        var notBuilt = a.built === false;
        var listed = a.warnings && a.warnings.length ? a.warnings : [];
        if (!notBuilt && !listed.length) {
          dropDraft();
          leave(root + (a.href || "index.html") + "?saved=" + encodeURIComponent(a.backup));
          return;                                      // stays locked while the page changes
        }
        // Saved, but there is something to read first: stay, with a clean form from the saved file.
        // The lock holds until the saved file is back, so nothing typed meanwhile is overwritten.
        load(false).then(function (loaded) {
          if (!loaded) {
            // Save stays pressable here only to say this again; it sends nothing until a load succeeds.
            E.dead = true;
            E.deadMessage = "Saved. A copy of the old version is in " + a.backup + ". The saved document could not be loaded again, so reload this page before editing further. Your text is still on screen.";
            clashBox.hidden = true;
            release();
            tell(E.deadMessage, true, "clash");
            return;
          }
          release();
          var lead = notBuilt ? "Saved, but the site was not rebuilt. " + (listed.length ? listed[0] + " " : "")
                              : "Saved. ";
          tell(lead + "A copy of the old version is in " + a.backup + "." + (notBuilt || !listed.length ? "" : " Things to fix are listed below."),
               notBuilt, "edit");
          var back = document.createElement("a");
          back.href = root + (a.href || "index.html");
          back.textContent = "Back to the document";
          message.appendChild(document.createTextNode(" "));
          message.appendChild(back);
          if (!notBuilt) {
            // The save's list holds the build's own warnings, which a preview does not give,
            // so the preview already on its way does not replace it.
            clear(warnings);
            for (var i = 0; i < listed.length; i++) {
              var li = document.createElement("li");
              li.textContent = String(listed[i]);
              warnings.appendChild(li);
            }
            E.holdWarnings = true;
          }
        });
      });
    };

    var cancel = function () {
      if (E.dirty) {
        if (!window.confirm("Throw away your changes to this document?")) { return; }
      } else if (asideActive()) {
        if (!window.confirm("Leave the editor? The text you set aside will still be here next time you edit this document.")) { return; }
      }
      dropDraft();
      leave(root + "docs/" + encodeURIComponent(doc) + ".html");
    };

    var wireEditor = function () {
      form.addEventListener("submit", function (e) { e.preventDefault(); });
      form.addEventListener("input", changed);
      form.addEventListener("change", changed);
      fKind.addEventListener("change", function () {
        if (fKind.value === WHOLE && E.prevKind !== WHOLE) { fWhole.value = composeKind(E.prevKind); }
        if (isApproved(fKind.value) && !fDate.value.trim()) { fDate.value = today(); }
        E.prevKind = fKind.value;
        showReview();
      });
      text.addEventListener("input", changed);
      wholeButton.addEventListener("click", goWhole);
      saveButton.addEventListener("click", save);
      cancelButton.addEventListener("click", cancel);
      clashCopy.addEventListener("click", function () { copyOut(plainText()); });
      clashLoad.addEventListener("click", function () { load(true); });
      oldDrop.addEventListener("click", dropAside);
      document.addEventListener("keydown", function (e) {
        if ((e.ctrlKey || e.metaKey) && (e.key === "s" || e.key === "S")) { e.preventDefault(); save(); }
      });
      window.addEventListener("beforeunload", function (e) {
        if ((E.dirty || asideActive()) && !E.leaving) { e.preventDefault(); e.returnValue = ""; return ""; }
        return undefined;
      });
    };

    post("source", { doc: doc }).then(function (a) {
      if (!a.ok) {
        startLine.textContent = (a.message || NOT_UNDERSTOOD) + " ";
        var back = document.createElement("a");
        back.href = root + "index.html";
        back.textContent = "Back to the site";
        startLine.appendChild(back);
        return;
      }
      wireEditor();
      fill(a);
      showAside(asideStored());
      offerDraft();
      startLine.hidden = true;
      bodyBox.hidden = false;
      sendPreview();
    });
  };

  /* ---- Start: one status check serves both kinds of page ---- */

  fetch(root + "_actions/status", { cache: "no-store", credentials: "same-origin" }).then(function (r) {
    return r.ok ? r.json() : null;
  }).then(null, function () {
    return null;                       // no server, or one that does not answer: the page stays as built
  }).then(function (data) {
    if (!(data && data.actions && data.actions.edit === true && data.token)) { return; }
    if (editorRoot) { openEditor(String(data.site_name || ""), data.token); } else { reveal(); }
  });
})();
