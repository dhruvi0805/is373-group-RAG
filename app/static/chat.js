/* Cheetsheet chat: Enter sends, follow-ups stay in the thread, and replies
   and their sources come from /ask. */
(function () {
  var thread = document.querySelector("[data-thread]");
  var form = document.querySelector("[data-composer]");
  var box = form.querySelector("textarea");
  var modeInput = form.querySelector("[data-mode-input]");
  var conversation = document.querySelector("[data-conversation]");
  var jumpLatest = document.querySelector("[data-jump-latest]");
  var composerArea = form.parentElement;
  var title = document.querySelector("[data-title]");
  var panel = document.querySelector("[data-panel-body]");
  var recent = document.querySelector("[data-recent]");
  var drawer = document.querySelector("[data-drawer]");
  var KEY = "cheetsheet-thread", RECENT = "cheetsheet-recent";

  function scrollToTurn(turn) {
    var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    turn.scrollIntoView({ block: "start", behavior: reducedMotion ? "instant" : "smooth" });
  }

  function updateJumpButton() {
    var latest = thread.lastElementChild;
    jumpLatest.hidden = conversation.hidden || !latest ||
      latest.getBoundingClientRect().bottom <= composerArea.getBoundingClientRect().top + 48;
  }

  jumpLatest.addEventListener("click", function () {
    var latest = thread.lastElementChild;
    if (!latest) return;
    var message = latest.getBoundingClientRect();
    var composerTop = composerArea.getBoundingClientRect().top;
    var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({
      top: window.scrollY + Math.max(message.top - 80, message.bottom - composerTop + 12),
      behavior: reducedMotion ? "instant" : "smooth"
    });
  });
  window.addEventListener("scroll", updateJumpButton, { passive: true });
  window.addEventListener("resize", updateJumpButton);
  var chatResize = new ResizeObserver(updateJumpButton);
  chatResize.observe(thread);
  chatResize.observe(composerArea);

  function startNewChat() {
    try { sessionStorage.removeItem(KEY); } catch (err) {}
    thread.replaceChildren();
    panel.replaceChildren();
    conversation.hidden = true;
    updateJumpButton();
    document.body.classList.remove("panel-open");
    if (drawer.open) drawer.close();
    if (location.search || location.hash) history.replaceState(null, "", "/");
    box.value = "";
    title.textContent = "/ the IS373 cheat sheet, checked by students";
    window.scrollTo(0, 0);
    box.focus({ preventScroll: true });
  }

  function save() {
    var turns = thread.querySelectorAll("[data-turn]:not([data-transient])");
    var html = Array.prototype.map.call(turns, function (t) { return t.outerHTML; }).join("");
    try { sessionStorage.setItem(KEY, html); } catch (e) {}
  }

  function remember(q) {
    var list = [];
    try { list = JSON.parse(localStorage.getItem(RECENT) || "[]"); } catch (e) {}
    list = [q].concat(list.filter(function (x) { return x !== q; })).slice(0, 6);
    try { localStorage.setItem(RECENT, JSON.stringify(list)); } catch (e) {}
    drawRecent(list);
  }

  function drawRecent(list) {
    if (!recent || !list.length) return;
    var ul = recent.querySelector("ul");
    ul.innerHTML = "";
    list.forEach(function (q) {
      var li = document.createElement("li");
      var b = document.createElement("button");
      b.type = "button"; b.textContent = q; b.setAttribute("data-ask", q);
      li.appendChild(b); ul.appendChild(li);
    });
    recent.hidden = false;
  }

  function show(card) {
    var tpl = card.querySelector("template[data-source]");
    if (!tpl) return;
    thread.querySelectorAll("[data-entry].is-on").forEach(function (c) { c.classList.remove("is-on"); });
    card.classList.add("is-on");
    panel.innerHTML = "";
    panel.appendChild(tpl.content.cloneNode(true));
    var pass = panel.querySelector("[data-mark]");
    if (pass) mark(pass, pass.getAttribute("data-mark"));
    document.body.classList.add("panel-open");
  }

  function mark(node, text) {
    // Highlight where the entry's command or term appears in the passage.
    var needle = (text || "").split('"')[0].trim().toLowerCase();
    if (needle.length < 3) return;
    var walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      var t = walker.currentNode, i = t.data.toLowerCase().indexOf(needle);
      if (i < 0) continue;
      var m = document.createElement("mark");
      var hit = t.splitText(i); hit.splitText(needle.length);
      hit.parentNode.replaceChild(m, hit); m.appendChild(hit);
      return;
    }
  }

  function ask(q) {
    q = (q || "").trim();
    if (!q) return;
    if (!thread.querySelector("[data-turn]")) title.textContent = "/ " + q;
    var pending = document.createElement("div");
    pending.className = "turn"; pending.setAttribute("data-turn", "");
    pending.dataset.transient = "";
    var p = document.createElement("p"); p.className = "q"; p.textContent = q;
    var w = document.createElement("p"); w.className = "found"; w.textContent = "Reading the class material…";
    pending.appendChild(p); pending.appendChild(w);
    thread.appendChild(pending);
    conversation.hidden = false;
    scrollToTurn(pending);
    var url = "/ask?q=" + encodeURIComponent(q) + "&mode=" + encodeURIComponent(modeInput.value);
    function loadReply() {
      pending.dataset.pending = "";
      w.textContent = "Looking through the reviewed entries…";
      fetch(url).then(function (response) {
        if (!response.ok && response.status !== 400) throw new Error("Request failed");
        return response.text();
      }).then(function (html) {
        if (!pending.isConnected) return;
        var fragment = document.createElement("template");
        fragment.innerHTML = html;
        var reply = fragment.content.querySelector("[data-turn]");
        if (!reply) throw new Error("Reply missing");
        pending.replaceWith(reply);
        var first = reply.querySelector("[data-entry]");
        if (first && reply === thread.lastElementChild) show(first);
        save(); remember(q);
      }).catch(function () {
        delete pending.dataset.pending;
        w.textContent = "Cheetsheet couldn’t load this reply. ";
        var retry = document.createElement("button");
        retry.type = "button";
        retry.className = "retry";
        retry.textContent = "Try again";
        retry.addEventListener("click", loadReply);
        w.appendChild(retry);
      });
    }
    loadReply();
  }

  form.addEventListener("submit", function (e) { e.preventDefault(); var q = box.value; box.value = ""; ask(q); });
  box.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
  });

  document.addEventListener("click", function (e) {
    var chip = e.target.closest("[data-cite]");
    if (chip) {
      var card = chip.closest("[data-turn]").querySelector('[data-src="' + chip.getAttribute("data-cite") + '"]');
      if (card) show(card);
      return;
    }
    var starter = e.target.closest("[data-ask]");
    if (starter) {
      e.preventDefault();
      if (drawer.open) drawer.close();
      ask(starter.getAttribute("data-ask"));
      return;
    }
    var mode = e.target.closest("[data-mode]");
    if (mode) {
      e.preventDefault();
      modeInput.value = mode.getAttribute("data-mode");
      document.querySelectorAll("[data-mode]").forEach(function (m) { m.setAttribute("aria-pressed", m === mode ? "true" : "false"); });
      return;
    }
    if (e.target.closest("[data-new]") && location.pathname === "/") {
      e.preventDefault();
      startNewChat();
      return;
    }
    var card = e.target.closest("[data-entry]");
    if (card && !e.target.closest("a, button")) show(card);
  });
  thread.addEventListener("keydown", function (e) {
    var card = e.target.closest && e.target.closest("[data-entry]");
    if (card && (e.key === "Enter" || e.key === " ") && e.target === card) { e.preventDefault(); show(card); }
  });

  // Keep the conversation when the page reloads (same tab).
  if (location.hash === "#new-chat") startNewChat();
  var saved = null;
  try { saved = sessionStorage.getItem(KEY); } catch (e) {}
  if (saved && !thread.querySelector("[data-turn]")) {
    thread.insertAdjacentHTML("beforeend", saved);
    conversation.hidden = false;
    var firstQ = thread.querySelector("[data-turn] .q");
    if (firstQ) title.textContent = "/ " + firstQ.textContent;
  }
  var firstCard = thread.querySelector("[data-entry]");
  if (firstCard) show(firstCard);
  try { drawRecent(JSON.parse(localStorage.getItem(RECENT) || "[]")); } catch (e) {}
  if (!conversation.hidden) conversation.scrollIntoView({ block: "start", behavior: "instant" });
  updateJumpButton();
  box.focus({ preventScroll: true });
})();
