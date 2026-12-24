(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  let mode = "login";
  let elapsedBase = 0, elapsedAt = 0, finished = false;
  const history = []; let histPos = 0;

  // ---------- helpers ----------
  async function api(path, body) {
    const opt = body === undefined ? {} :
      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    const res = await fetch(path, { credentials: "same-origin", ...opt });
    let data = {};
    try { data = await res.json(); } catch (_) { /* no body */ }
    if (!res.ok) { const e = new Error(data.error || "Request failed"); e.status = res.status; throw e; }
    return data;
  }
  const fmt = (s) => String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");

  // ---------- terminal output (textContent only: never HTML) ----------
  function print(text, cls) {
    const d = document.createElement("div");
    if (cls) d.className = cls;
    d.textContent = text;
    $("term").appendChild(d);
    $("term").scrollTop = $("term").scrollHeight;
  }

  function updatePanel(st) {
    $("p-level").textContent = st.level + "/" + st.level_count + " " + st.level_name;
    $("p-stage").textContent = st.stage + "/" + st.stage_count + (st.stages_done ? " (done)" : "");
    $("p-hints").textContent = st.hints_used;
    $("p-mission").textContent = st.mission;
    elapsedBase = st.elapsed; elapsedAt = Date.now();
    $("p-time").textContent = fmt(st.elapsed);
    finished = st.finished;
    $("cmd").disabled = finished;
  }
  setInterval(() => {
    if (!finished && !$("game").hidden) $("p-time").textContent = fmt(elapsedBase + Math.floor((Date.now() - elapsedAt) / 1000));
  }, 1000);

  // ---------- screens ----------
  function showAuth() {
    $("game").hidden = true; $("auth").hidden = false;
    $("password").value = ""; $("auth-msg").textContent = "";
  }

  async function startGame() {
    const d = await api("/api/start", {});
    $("auth").hidden = true; $("game").hidden = false;
    $("term").textContent = "";
    $("who").textContent = d.username;
    if (d.resumed) print("Welcome back, " + d.username + ". Your progress was restored.", "sys");
    print(d.intro, "sys");
    $("prompt").textContent = d.prompt;
    updatePanel(d.state);
    $("cmd").focus();
  }

  async function send(line) {
    if (finished) return;
    print($("prompt").textContent + " " + line, "echo");
    try {
      const d = await api("/api/command", { line });
      if (d.output) print(d.output);
      $("prompt").textContent = d.prompt;
      updatePanel(d.state);
      if (d.events && d.events.level_changed) {
        document.querySelector(".term-wrap").classList.remove("flash");
        void document.querySelector(".term-wrap").offsetWidth;     // restart the animation
        document.querySelector(".term-wrap").classList.add("flash");
      }
      if (d.state.finished) print("*** You escaped! Press Logout, or log in again to play a new game. ***", "sys");
    } catch (e) {
      if (e.status === 401) { showAuth(); return; }
      if (e.status === 409) { await startGame(); return; }
      print(e.message, "bad");
    }
  }

  // ---------- events ----------
  function setMode(m) {
    mode = m;
    $("tab-login").classList.toggle("active", m === "login");
    $("tab-register").classList.toggle("active", m === "register");
    $("auth-submit").textContent = m === "login" ? "Login" : "Create account";
    $("password").autocomplete = m === "login" ? "current-password" : "new-password";
    $("auth-msg").textContent = "";
  }
  $("tab-login").onclick = () => setMode("login");
  $("tab-register").onclick = () => setMode("register");

  $("auth-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    $("auth-msg").textContent = "";
    try {
      await api("/api/" + mode, { username: $("username").value.trim(), password: $("password").value });
      await startGame();
    } catch (e) { $("auth-msg").textContent = e.message; }
  });

  $("logout").onclick = async () => {
    try { await api("/api/logout", {}); } catch (_) { /* ignore */ }
    showAuth();
  };

  $("cmd").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") {
      const line = $("cmd").value;
      $("cmd").value = "";
      if (line.trim()) { history.push(line); histPos = history.length; }
      send(line);
    } else if (ev.key === "ArrowUp" && history.length) {
      histPos = Math.max(0, histPos - 1); $("cmd").value = history[histPos]; ev.preventDefault();
    } else if (ev.key === "ArrowDown" && history.length) {
      histPos = Math.min(history.length, histPos + 1); $("cmd").value = history[histPos] || ""; ev.preventDefault();
    }
  });
  document.querySelectorAll("[data-cmd]").forEach((b) => {
    b.onclick = () => {
      const c = b.dataset.cmd;
      if (c === "reset" && !confirm("Restore this level's files? Your stage progress is kept.")) return;
      send(c); $("cmd").focus();
    };
  });
  $("term").addEventListener("click", () => { if (!window.getSelection().toString()) $("cmd").focus(); });

  // ---------- starfield (light: ~150 dots, pauses when the tab is hidden) ----------
  const cv = $("stars"), cx = cv.getContext("2d");
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let stars = [];
  function resize() {
    cv.width = innerWidth; cv.height = innerHeight;
    stars = Array.from({ length: 150 }, () => ({
      x: Math.random() * cv.width, y: Math.random() * cv.height,
      r: Math.random() * 1.4 + 0.2, v: Math.random() * 0.25 + 0.03 }));
    draw(false);
  }
  function draw(move) {
    cx.clearRect(0, 0, cv.width, cv.height);
    cx.fillStyle = "#ffffff";
    for (const s of stars) {
      if (move) { s.y += s.v; if (s.y > cv.height) { s.y = 0; s.x = Math.random() * cv.width; } }
      cx.globalAlpha = 0.35 + s.r / 2.2;
      cx.beginPath(); cx.arc(s.x, s.y, s.r, 0, 6.2832); cx.fill();
    }
  }
  function loop() { if (!document.hidden) draw(true); requestAnimationFrame(loop); }
  addEventListener("resize", resize);
  resize();
  if (!reduce) loop();

  // ---------- start ----------
  (async () => {
    try {
      const me = await api("/api/me");
      if (me.logged_in) { await startGame(); return; }
    } catch (_) { /* show login */ }
    $("auth").hidden = false;
  })();
})();
