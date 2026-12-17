(function () {
  var COPY_LABEL = "Copy to OP TCG SIM";
  var THEME_COOKIE = "opdl-theme";
  var THEME_MAX_AGE = 60 * 60 * 24 * 365;

  function readCookie(name) {
    var parts = ("; " + document.cookie).split("; " + name + "=");
    if (parts.length < 2) return "";
    return decodeURIComponent(parts.pop().split(";").shift() || "");
  }

  function writeCookie(name, value) {
    document.cookie =
      name + "=" + encodeURIComponent(value) +
      "; Max-Age=" + THEME_MAX_AGE + "; Path=/; SameSite=Lax";
  }

  function currentTheme() {
    var attr = document.documentElement.getAttribute("data-theme");
    if (attr === "dark" || attr === "light") return attr;
    var cookie = readCookie(THEME_COOKIE);
    if (cookie === "dark" || cookie === "light") return cookie;
    return "light";
  }

  function applyTheme(theme, persist) {
    theme = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", theme);
    if (persist) writeCookie(THEME_COOKIE, theme);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme === "dark" ? "#121018" : "#8a1548");
    document.querySelectorAll("[data-theme-set]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-theme-set") === theme ? "true" : "false");
    });
  }

  function ensureToggle() {
    if (document.querySelector("[data-theme-set]")) return;
    var header = document.querySelector("header");
    if (!header) return;
    var wrap = document.createElement("div");
    wrap.className = "theme-toggle";
    wrap.setAttribute("role", "group");
    wrap.setAttribute("aria-label", "Color theme");
    wrap.innerHTML =
      '<button type="button" class="theme-toggle-btn" data-theme-set="light">Light</button>' +
      '<button type="button" class="theme-toggle-btn" data-theme-set="dark">Dark</button>';
    var nav = header.querySelector('nav[aria-label="Primary"]');
    header.insertBefore(wrap, nav || null);
  }

  function initTheme() {
    ensureToggle();
    applyTheme(currentTheme(), Boolean(readCookie(THEME_COOKIE)));
    document.querySelectorAll("[data-theme-set]").forEach(function (btn) {
      if (btn.dataset.bound) return;
      btn.dataset.bound = "1";
      btn.addEventListener("click", function () {
        applyTheme(btn.getAttribute("data-theme-set"), true);
      });
    });
  }

  function textList(root) {
    return Array.prototype.map.call(root.querySelectorAll(".text-line"), function (line) {
      var qty = (line.querySelector(".qty") || {}).textContent || "";
      var id = (line.querySelector(".card-id") || {}).textContent || "";
      qty = qty.replace(/\s+/g, "");
      id = id.trim();
      if (!qty || !id) return "";
      if (qty.slice(-1) !== "x") qty += "x";
      return qty + id;
    }).filter(Boolean).join("\n");
  }

  function simText(btn) {
    var raw = btn.getAttribute("data-sim");
    if (raw && raw.trim()) return raw.trim().split(/\s+/).join("\n");
    var root = btn.closest(".text-deck") || document;
    return textList(root);
  }

  function initCopy() {
    document.querySelectorAll("[data-copy-sim]").forEach(function (btn) {
      if (btn.dataset.bound) return;
      btn.dataset.bound = "1";
      if (btn.textContent.replace(/\s+/g, " ").trim() === "Copy for sim") {
        btn.textContent = COPY_LABEL;
      }
      btn.addEventListener("click", function (e) {
        e.preventDefault();
        e.stopPropagation();
        var text = simText(btn);
        if (!text) return;
        var done = function () {
          var prev = btn.textContent;
          btn.textContent = "Copied";
          setTimeout(function () { btn.textContent = prev; }, 1400);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done).catch(function () {
            window.prompt("Copy this list for OP TCG SIM", text);
          });
        } else {
          window.prompt("Copy this list for OP TCG SIM", text);
        }
      });
    });
  }

  function ensureCopyButtons() {
    document.querySelectorAll(".text-deck .section-title").forEach(function (title) {
      var existing = title.querySelector("[data-copy-sim]");
      if (existing) {
        if (existing.textContent.replace(/\s+/g, " ").trim() === "Copy for sim") {
          existing.textContent = COPY_LABEL;
        }
        return;
      }
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "copy-sim";
      btn.setAttribute("data-copy-sim", "");
      btn.textContent = COPY_LABEL;
      title.appendChild(btn);
    });
  }

  function initFilters() {
    document.querySelectorAll("[data-hub-filters]").forEach(function (bar) {
      if (bar.dataset.bound) return;
      bar.dataset.bound = "1";
      var section = bar.closest(".deck-index");
      if (!section) return;
      var items = section.querySelectorAll("li.list-row");
      var countEl = section.querySelector(".section-title .muted");
      var total = items.length;
      function apply() {
        var q = ((bar.querySelector("[data-filter=q]") || {}).value || "").toLowerCase();
        var when = (bar.querySelector("[data-filter=when]") || {}).value || "";
        var place = (bar.querySelector("[data-filter=place]") || {}).value || "";
        var event = (bar.querySelector("[data-filter=event]") || {}).value || "";
        var filtering = Boolean(q || when || place || event);
        var shown = 0;
        items.forEach(function (li) {
          var hay = (li.textContent || "").toLowerCase();
          var date = li.getAttribute("data-date") || "";
          var placing = parseInt(li.getAttribute("data-placing") || "9999", 10);
          var bucket = li.getAttribute("data-event") || "other";
          var ok = true;
          if (q && hay.indexOf(q) < 0) ok = false;
          if (when === "jul" && date < "2026-07-01") ok = false;
          if (when === "aug" && date < "2026-08-01") ok = false;
          if (place === "top8" && placing > 8) ok = false;
          if (place === "win" && placing !== 1) ok = false;
          if (event && bucket !== event) ok = false;
          li.hidden = !ok;
          if (ok) shown += 1;
        });
        if (filtering) {
          var olderBtn = section.querySelector(".older-lists-btn[aria-expanded='false']");
          if (olderBtn) olderBtn.click();
        }
        if (countEl) countEl.textContent = shown === total ? total + " lists" : shown + " of " + total;
      }
      bar.addEventListener("input", apply);
      bar.addEventListener("change", apply);
    });
  }

  function initSiteSearch() {
    var params = new URLSearchParams(window.location.search);
    var q = (params.get("q") || "").trim();
    document.querySelectorAll('form.site-search input[name="q"]').forEach(function (input) {
      if (!input.value) input.value = q;
    });
    if (!document.querySelector("[data-search-group]")) return;
    var needle = q.toLowerCase();
    var status = document.getElementById("search-status");
    var shown = 0;
    document.querySelectorAll("[data-search-group]").forEach(function (group) {
      var any = 0;
      group.querySelectorAll("li[data-q]").forEach(function (li) {
        var hay = ((li.getAttribute("data-q") || "") + " " + (li.textContent || "")).toLowerCase();
        var ok = !needle || hay.indexOf(needle) >= 0;
        li.hidden = !ok;
        if (ok) {
          any += 1;
          shown += 1;
        }
      });
      group.hidden = !any;
    });
    var extraWrap = document.querySelector("[data-search-extra]");
    var extraList = document.querySelector("[data-extra-results]");
    var extraCount = document.querySelector("[data-extra-count]");
    var extraShown = 0;
    if (extraWrap && extraList && needle) {
      extraList.innerHTML = "";
      var blob = document.getElementById("search-lists");
      var rows = [];
      try { rows = blob ? JSON.parse(blob.textContent || "[]") : []; } catch (e) { rows = []; }
      var seen = {};
      document.querySelectorAll("[data-search-group] a.item").forEach(function (a) {
        seen[a.getAttribute("href")] = 1;
      });
      rows.forEach(function (row) {
        if (extraShown >= 40) return;
        var hay = ((row.q || "") + " " + (row.t || "") + " " + (row.n || "")).toLowerCase();
        if (hay.indexOf(needle) < 0) return;
        if (seen[row.h]) return;
        seen[row.h] = 1;
        extraShown += 1;
        var li = document.createElement("li");
        var a = document.createElement("a");
        a.className = "item";
        a.href = row.h;
        var copy = document.createElement("div");
        var title = document.createElement("div");
        title.style.fontWeight = "700";
        title.textContent = row.t || "List";
        var note = document.createElement("div");
        note.className = "muted";
        note.style.fontSize = "13px";
        note.textContent = row.n || "";
        copy.appendChild(title);
        copy.appendChild(note);
        var link = document.createElement("div");
        link.className = "link";
        link.textContent = "Open →";
        a.appendChild(copy);
        a.appendChild(link);
        li.appendChild(a);
        extraList.appendChild(li);
      });
      extraWrap.hidden = extraShown === 0;
      if (extraCount) extraCount.textContent = extraShown ? extraShown + " lists" : "";
    } else if (extraWrap) {
      extraWrap.hidden = true;
    }
    if (status) {
      if (!needle) {
        status.hidden = true;
      } else {
        status.hidden = false;
        status.textContent = "Showing " + (shown + extraShown) + " matches for “" + q + "”.";
      }
    }
  }

  var OLDER_DAYS = 30;
  var OLDER_FALLBACK = 10;
  var DATE_RE = /(\d{4}-\d{2}-\d{2})/;
  var olderListId = 0;

  function parseItemDate(el) {
    var raw = el.getAttribute("data-date") || "";
    var match = DATE_RE.exec(raw);
    if (!match) {
      var when = el.querySelector(".when");
      match = DATE_RE.exec((when && when.textContent) || "");
    }
    if (!match) match = DATE_RE.exec(el.textContent || "");
    if (!match) return null;
    var parts = match[1].split("-");
    return new Date(+parts[0], +parts[1] - 1, +parts[2]);
  }

  function olderCutoff(now) {
    now = now || new Date();
    var cut = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    cut.setDate(cut.getDate() - OLDER_DAYS);
    return cut;
  }

  function listDeckItems(list) {
    return Array.prototype.filter.call(list.children, function (el) {
      return el.tagName === "LI" && !el.classList.contains("older-lists-block");
    });
  }

  function bindOlderList(list) {
    if (list.dataset.olderBound) return;
    list.dataset.olderBound = "1";
    list.querySelectorAll("li.recent-more").forEach(function (li) {
      li.hidden = false;
      li.classList.remove("recent-more");
    });
    var items = listDeckItems(list);
    if (!items.length) return;
    var cut = olderCutoff();
    var freshDated = 0;
    items.forEach(function (li) {
      var d = parseItemDate(li);
      if (d && d >= cut) freshDated += 1;
    });
    var older;
    if (freshDated) {
      older = items.filter(function (li) {
        var d = parseItemDate(li);
        return d && d < cut;
      });
    } else {
      older = items.length > OLDER_FALLBACK ? items.slice(OLDER_FALLBACK) : [];
    }
    if (!older.length) return;
    var id = "older-lists-" + (++olderListId);
    var wrap = document.createElement("li");
    wrap.className = "older-lists-block";
    wrap.innerHTML =
      '<button type="button" class="older-lists-btn" aria-expanded="false" aria-controls="' + id + '">' +
        '<svg class="older-lists-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' +
          '<path fill="currentColor" d="M7.41 8.59 12 13.17l4.59-4.58L18 10l-6 6-6-6z"/>' +
        "</svg>" +
        '<span class="older-lists-label">Older lists (' + older.length + ")</span>" +
      "</button>" +
      '<ul class="older-lists-group" id="' + id + '" hidden></ul>';
    var group = wrap.querySelector(".older-lists-group");
    var btn = wrap.querySelector(".older-lists-btn");
    var label = wrap.querySelector(".older-lists-label");
    older.forEach(function (li) {
      group.appendChild(li);
    });
    list.appendChild(wrap);
    function setOpen(open) {
      wrap.classList.toggle("is-open", open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      group.hidden = !open;
      label.textContent = open ? "Hide older lists" : "Older lists (" + older.length + ")";
    }
    btn.addEventListener("click", function () {
      setOpen(!wrap.classList.contains("is-open"));
    });
  }

  function initOlderLists() {
    document.querySelectorAll("ul.recent-list, .deck-index ul.list").forEach(function (list) {
      if (list.hasAttribute("data-leader-lists") || list.hasAttribute("data-leader-all-lists")) return;
      if (list.closest("[data-leader-lists]") || list.closest(".leader-all")) return;
      if (list.hasAttribute("data-recent-collapse")) return;
      bindOlderList(list);
    });
  }

  var RECENT_MORE_STEP = 10;

  function initRecentMore() {
    document.querySelectorAll("[data-recent-more]").forEach(function (btn) {
      if (btn.dataset.bound) return;
      btn.dataset.bound = "1";
      var sel = btn.getAttribute("data-recent-more") || "#recent .recent-list";
      var list = document.querySelector(sel);
      if (!list) {
        btn.hidden = true;
        return;
      }
      function hiddenItems() {
        return Array.prototype.filter.call(list.children, function (el) {
          return el.tagName === "LI" && el.classList.contains("recent-more") && el.hidden;
        });
      }
      function update() {
        var left = hiddenItems();
        if (!left.length) {
          btn.hidden = true;
          return;
        }
        btn.hidden = false;
        btn.textContent = "Show more lists (" + left.length + ")";
      }
      btn.addEventListener("click", function () {
        hiddenItems().slice(0, RECENT_MORE_STEP).forEach(function (li) {
          li.hidden = false;
          li.classList.remove("recent-more");
        });
        update();
      });
      update();
    });
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function leaderRowHtml(row) {
    var source = row.source === "tournament" ? "tournament" : "web";
    var tag = source === "tournament" ? "Tournament" : "Web";
    var tagCls = source === "tournament" ? "list-tag-tournament" : "list-tag-web";
    var subtitle = row.subtitle || "";
    var origin = row.origin || "";
    if (origin && subtitle.toLowerCase().indexOf(origin.toLowerCase()) < 0) {
      subtitle = subtitle ? subtitle + " · " + origin : origin;
    }
    var copy = "";
    if (row.sim) {
      copy = '<button type="button" class="copy-sim" data-copy-sim data-sim="' +
        escapeHtml(row.sim) + '">Copy to OP TCG SIM</button>';
    }
    var star = row.star ? '<span class="new-list-mark" title="New" aria-label="New">*</span>' : "";
    return (
      '<li class="list-row" data-date="' + escapeHtml(row.date || "") +
      '" data-placing="' + escapeHtml(row.placing == null ? "" : String(row.placing)) +
      '" data-source="' + source + '">' +
        '<a class="item" href="' + escapeHtml(row.href || "") + '">' +
          "<div>" +
            '<div class="list-row-title"><span class="list-tag ' + tagCls + '">' + tag +
            "</span> " + escapeHtml(row.title || "") + star + "</div>" +
            '<div class="muted" style="font-size:13px">' + escapeHtml(subtitle) + "</div>" +
          "</div>" +
          '<div class="link">' + escapeHtml(row.right || "View") + " →</div>" +
        "</a>" +
        copy +
      "</li>"
    );
  }

  function initLeaderMore() {
    document.querySelectorAll("[data-show-more-lists]").forEach(function (btn) {
      if (btn.dataset.bound) return;
      btn.dataset.bound = "1";
      btn.addEventListener("click", function () {
        var hold = document.getElementById("leader-lists-more");
        var list = document.querySelector("ul[data-leader-lists]");
        if (!hold || !list) {
          btn.hidden = true;
          return;
        }
        var remaining = [];
        try { remaining = JSON.parse(hold.textContent || "[]"); } catch (e) { remaining = []; }
        if (!remaining.length) {
          btn.hidden = true;
          return;
        }
        var take = remaining.splice(0, 30);
        var html = take.map(leaderRowHtml).join("");
        list.insertAdjacentHTML("beforeend", html);
        hold.textContent = JSON.stringify(remaining);
        if (!remaining.length) btn.hidden = true;
        initCopy();
        markVignetteLinks(list);
      });
    });
  }

  function initCardPictures() {
    document.querySelectorAll("[data-show-card-pictures]").forEach(function (btn) {
      if (btn.dataset.bound) return;
      btn.dataset.bound = "1";
      var id = btn.getAttribute("aria-controls");
      var panel = id ? document.getElementById(id) : document.querySelector(".leader-card-pictures");
      if (!panel) {
        btn.hidden = true;
        return;
      }
      function setOpen(open) {
        btn.setAttribute("aria-expanded", open ? "true" : "false");
        btn.classList.toggle("is-open", open);
        panel.hidden = !open;
        var label = btn.querySelector(".leader-action-label") || btn;
        if (open) {
          label.textContent = "Hide card pictures and descriptions";
          panel.querySelectorAll("img[data-src]").forEach(function (img) {
            if (!img.getAttribute("src")) img.setAttribute("src", img.getAttribute("data-src"));
            img.removeAttribute("data-src");
          });
          bindCardImageFallback();
        } else {
          label.textContent = "Show card pictures and descriptions";
        }
      }
      btn.addEventListener("click", function () {
        setOpen(btn.getAttribute("aria-expanded") !== "true");
      });
    });
  }

  function initAllListFilters() {
    document.querySelectorAll("[data-all-filters]").forEach(function (bar) {
      if (bar.dataset.bound) return;
      bar.dataset.bound = "1";
      var section = bar.closest(".deck-index");
      if (!section) return;
      var items = section.querySelectorAll("li.list-row");
      var countEl = section.querySelector(".section-title .muted");
      var total = items.length;
      function apply() {
        var q = ((bar.querySelector("[data-filter=q]") || {}).value || "").toLowerCase();
        var from = (bar.querySelector("[data-filter=from]") || {}).value || "";
        var to = (bar.querySelector("[data-filter=to]") || {}).value || "";
        var source = (bar.querySelector("[data-filter=source]") || {}).value || "";
        var place = (bar.querySelector("[data-filter=place]") || {}).value || "";
        var shown = 0;
        items.forEach(function (li) {
          var hay = (li.textContent || "").toLowerCase();
          var date = li.getAttribute("data-date") || "";
          var placing = parseInt(li.getAttribute("data-placing") || "9999", 10);
          var src = li.getAttribute("data-source") || "";
          var ok = true;
          if (q && hay.indexOf(q) < 0) ok = false;
          if (from && date && date < from) ok = false;
          if (from && !date) ok = false;
          if (to && date && date > to) ok = false;
          if (to && !date) ok = false;
          if (source && src !== source) ok = false;
          if (place === "top8" && placing > 8) ok = false;
          if (place === "win" && placing !== 1) ok = false;
          li.hidden = !ok;
          if (ok) shown += 1;
        });
        if (countEl) countEl.textContent = shown === total ? total + " lists" : shown + " of " + total;
      }
      bar.addEventListener("input", apply);
      bar.addEventListener("change", apply);
      var clear = bar.querySelector("[data-filter-clear]");
      if (clear) {
        clear.addEventListener("click", function () {
          bar.querySelectorAll("input, select").forEach(function (el) { el.value = ""; });
          apply();
        });
      }
    });
  }

  function initHomeSplash() {
    var root = document.getElementById("home-splash");
    if (!root || root.dataset.bound) return;
    root.dataset.bound = "1";
    var count = root.querySelectorAll(".home-splash-bg").length;
    if (!count) return;
    var index = parseInt(root.getAttribute("data-splash-i") || "0", 10);
    if (isNaN(index)) index = 0;
    var timer = null;
    var faces = [
      {name:"Saint Gunko",href:"/decklists/saint-gunko.html",img:"/img/cards/OP18/OP18-060.webp"},
      {name:"Saint Gunko",href:"/decklists/saint-gunko/gunko.html",img:"/img/cards/OP18/OP18-060.webp"},
      {name:"OP18 Luffy",href:"/decklists/op18-luffy.html",img:"/img/cards/OP18/OP18-022.webp"},
      {name:"Rocks D. Xebec",href:"/decklists/op17/rocks-d-xebec.html",img:"/img/cards/OP17/OP17-039.webp"},
      {name:"Enel",href:"/decklists/enel.html",img:"/img/cards/OP15/OP15-058.webp"},
      {name:"Franky",href:"/decklists/franky-op18.html",img:"/img/cards/OP18/OP18-021.webp"},
      {name:"Spandam",href:"/decklists/spandam.html",img:"/img/cards/OP18/OP18-079.webp"}
    ];

    function setCard(i) {
      var f = faces[((i % faces.length) + faces.length) % faces.length];
      var a = root.querySelector("[data-splash-card]");
      var img = a && a.querySelector("img");
      var lab = root.querySelector("[data-splash-card-label]");
      if (a) {
        a.href = f.href;
        a.setAttribute("aria-label", f.name + " lists");
      }
      if (img) {
        img.src = f.img;
        img.alt = f.name + " leader card";
      }
      if (lab) lab.textContent = f.name + " lists";
    }

    function setIndex(next) {
      index = ((next % count) + count) % count;
      root.style.setProperty("--splash-i", String(index));
      root.setAttribute("data-splash-i", String(index));
      root.querySelectorAll("[data-splash-dot]").forEach(function (dot, k) {
        dot.setAttribute("aria-current", k === index ? "true" : "false");
      });
      setCard(index);
    }

    function play() {
      stop();
      timer = setInterval(function () { setIndex(index + 1); }, 7000);
    }

    function stop() {
      if (timer) clearInterval(timer);
      timer = null;
    }

    var prev = root.querySelector("[data-splash-prev]");
    var next = root.querySelector("[data-splash-next]");
    if (prev) prev.addEventListener("click", function () { setIndex(index - 1); play(); });
    if (next) next.addEventListener("click", function () { setIndex(index + 1); play(); });
    root.querySelectorAll("[data-splash-dot]").forEach(function (dot) {
      dot.addEventListener("click", function () {
        setIndex(parseInt(dot.getAttribute("data-splash-dot") || "0", 10));
        play();
      });
    });
    root.addEventListener("mouseenter", stop);
    root.addEventListener("mouseleave", play);
    root.addEventListener("focusin", stop);
    root.addEventListener("focusout", play);
    setCard(index);
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    play();
  }

  function initCardHover() {
    var fine = window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
    if (!fine) return;
    var pop = document.getElementById("opdl-card-pop");
    if (!pop) {
      pop = document.createElement("img");
      pop.id = "opdl-card-pop";
      pop.alt = "";
      pop.setAttribute("aria-hidden", "true");
      document.body.appendChild(pop);
    }
    var current = null;
    var pad = 12;
    var gap = 18;
    function move(e) {
      var w = pop.naturalWidth ? Math.min(240, pop.naturalWidth) : (pop.offsetWidth || 240);
      var h = pop.offsetHeight || 336;
      if (pop.naturalWidth && pop.naturalHeight) {
        w = Math.min(240, window.innerWidth * 0.72);
        h = w * (pop.naturalHeight / pop.naturalWidth);
        if (h > window.innerHeight * 0.72) {
          h = window.innerHeight * 0.72;
          w = h * (pop.naturalWidth / pop.naturalHeight);
        }
      }
      var x = e.clientX + gap;
      var y = e.clientY + gap;
      if (x + w > window.innerWidth - pad) x = e.clientX - w - gap;
      if (y + h > window.innerHeight - pad) y = e.clientY - h - gap;
      if (x < pad) x = pad;
      if (y < pad) y = pad;
      pop.style.width = Math.round(w) + "px";
      pop.style.left = Math.round(x) + "px";
      pop.style.top = Math.round(y) + "px";
    }
    function show(line, e) {
      var src = line.querySelector(".card-pop");
      if (!src) return;
      var url = src.currentSrc || src.getAttribute("src") || "";
      if (!url) return;
      if (pop.getAttribute("src") !== url) pop.src = url;
      pop.alt = src.getAttribute("alt") || "";
      current = line;
      pop.classList.add("is-on");
      move(e);
    }
    function hide() {
      current = null;
      pop.classList.remove("is-on");
    }
    document.addEventListener("pointerover", function (e) {
      var line = e.target && e.target.closest && e.target.closest(".text-line");
      if (!line) return;
      show(line, e);
    });
    document.addEventListener("pointermove", function (e) {
      if (!current) return;
      var line = e.target && e.target.closest && e.target.closest(".text-line");
      if (line !== current) return;
      move(e);
    });
    document.addEventListener("pointerout", function (e) {
      if (!current) return;
      var next = e.relatedTarget;
      if (next && current.contains(next)) return;
      hide();
    });
  }

  var VIGNETTE_ANCHOR = [
    "header a",
    "footer a",
    "nav a",
    ".crumb a",
    ".related-links a",
    ".section-title a",
    "a.events-banner",
    "a.home-big",
    "a.home-splash-card",
    "a.shop-buy",
    "a.shop-photo-link",
    "a.buy-tcg",
    "a.buy-tcg-inline",
    "a.recent-all-link",
    "a.leader-action-link",
    "a.leader-back a",
    "a.brand",
    "a.discord",
    "a.skip-link"
  ].join(",");

  function markVignetteLinks(root) {
    var scope = root && root.querySelectorAll ? root : document;
    var nodes = [];
    if (scope.matches && scope.matches(VIGNETTE_ANCHOR)) nodes.push(scope);
    if (scope.querySelectorAll) {
      scope.querySelectorAll(VIGNETTE_ANCHOR).forEach(function (a) { nodes.push(a); });
    }
    nodes.forEach(function (a) {
      if (a.getAttribute("data-google-vignette") !== "false") {
        a.setAttribute("data-google-vignette", "false");
      }
    });
  }

  function watchVignetteLinks() {
    if (!window.MutationObserver || document.documentElement.dataset.vignetteWatch) return;
    document.documentElement.dataset.vignetteWatch = "1";
    var obs = new MutationObserver(function (records) {
      records.forEach(function (rec) {
        Array.prototype.forEach.call(rec.addedNodes || [], function (node) {
          if (!node || node.nodeType !== 1) return;
          markVignetteLinks(node);
        });
      });
    });
    obs.observe(document.documentElement, { childList: true, subtree: true });
  }

  function ensureSkipLink() {
    if (document.querySelector(".skip-link")) return;
    var main = document.querySelector("main");
    if (main && !main.id) main.id = "main-content";
    var target = (main && main.id) || "main-content";
    var a = document.createElement("a");
    a.className = "skip-link";
    a.href = "#" + target;
    a.setAttribute("data-google-vignette", "false");
    a.textContent = "Skip to content";
    document.body.insertBefore(a, document.body.firstChild);
  }

  function initMobileNav() {
    var header = document.querySelector("header");
    var nav = header && header.querySelector('nav[aria-label="Primary"]');
    if (!header || !nav || nav.dataset.boundNav) return;
    nav.dataset.boundNav = "1";
    if (!nav.id) nav.id = "site-nav";
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "nav-toggle";
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-controls", nav.id);
    btn.setAttribute("aria-label", "Open menu");
    btn.innerHTML = "<span></span><span></span><span></span>";
    header.insertBefore(btn, nav);
    function setOpen(open) {
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      btn.setAttribute("aria-label", open ? "Close menu" : "Open menu");
      header.classList.toggle("nav-open", open);
    }
    btn.addEventListener("click", function () {
      setOpen(btn.getAttribute("aria-expanded") !== "true");
    });
    nav.addEventListener("click", function (e) {
      if (e.target && e.target.closest("a")) setOpen(false);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") setOpen(false);
    });
  }

  function initHeaderScroll() {
    var header = document.querySelector("header");
    if (!header || header.dataset.boundScroll) return;
    header.dataset.boundScroll = "1";
    var ticking = false;
    function apply() {
      ticking = false;
      header.classList.toggle("is-compact", (window.scrollY || 0) > 18);
    }
    window.addEventListener("scroll", function () {
      if (ticking) return;
      ticking = true;
      window.requestAnimationFrame(apply);
    }, { passive: true });
    apply();
  }

  function lazyImages() {
    document.querySelectorAll("img").forEach(function (img) {
      if (img.hasAttribute("fetchpriority")) return;
      if (img.closest(".home-splash, header, .meta-pie-disk")) return;
      if (!img.getAttribute("loading")) img.setAttribute("loading", "lazy");
      if (!img.getAttribute("decoding")) img.setAttribute("decoding", "async");
    });
  }

  function bindCardImageFallback() {
    var placeholder = "/img/cards/placeholder.svg";
    document.querySelectorAll("img").forEach(function (img) {
      if (img.dataset.fallbackBound) return;
      img.dataset.fallbackBound = "1";
      img.addEventListener("error", function onErr() {
        var src = img.getAttribute("src") || "";
        if (src.indexOf("placeholder.svg") !== -1) {
          img.removeEventListener("error", onErr);
          return;
        }
        var op18 = src.match(/OP18-\d{3}/i);
        if (op18 && src.indexOf("onepiece-cardgame.com") === -1) {
          img.src = "https://en.onepiece-cardgame.com/images/cardlist/card/" + op18[0].toUpperCase() + ".png";
          return;
        }
        img.removeEventListener("error", onErr);
        img.src = placeholder;
      });
    });
  }

  function prefetchOnHover() {
    if (document.documentElement.dataset.prefetchBound) return;
    document.documentElement.dataset.prefetchBound = "1";
    var seen = {};
    document.addEventListener("pointerenter", function (e) {
      var a = e.target && e.target.closest ? e.target.closest('a[href^="/"]') : null;
      if (!a) return;
      var href = a.getAttribute("href") || "";
      if (!href || href.charAt(0) === "#" || seen[href]) return;
      if (href.indexOf("/shop/") === 0) return;
      seen[href] = 1;
      var link = document.createElement("link");
      link.rel = "prefetch";
      link.href = href;
      document.head.appendChild(link);
    }, true);
  }

  function initNavGroups() {
    var groups = document.querySelectorAll(".nav-group");
    if (!groups.length) return;
    groups.forEach(function (group) {
      group.addEventListener("toggle", function () {
        if (!group.open) return;
        groups.forEach(function (other) {
          if (other !== group) other.removeAttribute("open");
        });
      });
    });
    document.querySelectorAll(".nav-menu a").forEach(function (link) {
      link.addEventListener("click", function () {
        var group = link.closest(".nav-group");
        if (group) group.removeAttribute("open");
      });
    });
  }

  function ensureAffiliateBanner() {
    if (document.querySelector(".affiliate-banner")) return;
    var header = document.querySelector("header");
    if (!header || !header.parentNode) return;
    var note = document.createElement("p");
    note.className = "affiliate-banner";
    note.setAttribute("role", "note");
    note.innerHTML =
      "Some links on this page are <strong>affiliate links</strong>. " +
      "If you buy through them, we may earn a commission, and that does not change the price you pay. " +
      'Shop <a href="https://partner.tcgplayer.com/c/7670706/1780961/21018?u=https%3A%2F%2Fwww.tcgplayer.com%2Fsearch%2Fone-piece-card-game%2Fproduct%3FproductLineName%3Done-piece-card-game" target="_blank" rel="sponsored noopener">One Piece Card Game singles on TCGplayer</a>, ' +
      'or read the <a href="/disclosure.html">affiliate disclosure</a>.';
    var footer = document.querySelector("footer");
    if (footer && footer.parentNode) {
      footer.parentNode.insertBefore(note, footer);
      return;
    }
    header.parentNode.insertBefore(note, header.nextSibling);
  }

  function ensureLegalFooter() {
    var footer = document.querySelector("footer");
    if (!footer || footer.querySelector('a[href="/about.html"]')) return;
    var extra = document.createElement("span");
    extra.className = "legal-footer";
    extra.innerHTML =
      '<a href="/about.html" data-google-vignette="false">About</a>' +
      ' · <a href="/contact.html" data-google-vignette="false">Contact</a>' +
      ' · <a href="/disclosure.html" data-google-vignette="false">Affiliate disclosure</a>' +
      ' · <a href="/partnerships.html" data-google-vignette="false">Partnerships</a>' +
      ' · <a href="/terms.html" data-google-vignette="false">Terms</a> · ';
    var privacy = footer.querySelector('a[href="/privacy.html"]');
    if (privacy && privacy.parentNode === footer) {
      footer.insertBefore(extra, privacy);
    } else {
      footer.appendChild(extra);
    }
  }

  function ensureAboutNav() {
    document.querySelectorAll(".nav-menu").forEach(function (menu) {
      var shop = menu.querySelector('a[href="/shop/"]');
      if (!shop) return;
      if (!menu.querySelector('a[href="/about.html"]')) {
        var a = document.createElement("a");
        a.href = "/about.html";
        a.setAttribute("data-google-vignette", "false");
        a.textContent = "About";
        shop.parentNode.insertBefore(a, shop.nextSibling);
      }
      if (!menu.querySelector('a[href="/partnerships.html"]')) {
        var about = menu.querySelector('a[href="/about.html"]') || shop;
        var p = document.createElement("a");
        p.href = "/partnerships.html";
        p.setAttribute("data-google-vignette", "false");
        p.textContent = "Partnerships";
        about.parentNode.insertBefore(p, about.nextSibling);
      }
    });
  }

  function ready() {
    watchVignetteLinks();
    ensureSkipLink();
    markVignetteLinks(document);
    initTheme();
    initMobileNav();
    initNavGroups();
    initHeaderScroll();
    lazyImages();
    prefetchOnHover();
    ensureCopyButtons();
    initCopy();
    initOlderLists();
    initRecentMore();
    initLeaderMore();
    initCardPictures();
    initFilters();
    initAllListFilters();
    initSiteSearch();
    initHomeSplash();
    initCardHover();
    bindCardImageFallback();
    ensureAffiliateBanner();
    ensureLegalFooter();
    ensureAboutNav();
    markVignetteLinks(document);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ready);
  else ready();
})();
