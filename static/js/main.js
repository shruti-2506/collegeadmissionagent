/**
 * College Admission Agent — Main Frontend JS
 * Handles: chat, panels, dark mode, deadlines, course explorer, FAQ, checklist
 */

"use strict";

/* ── State ─────────────────────────────────────────────────────────────── */
const State = {
  darkMode: localStorage.getItem("darkMode") === "true",
  lang: localStorage.getItem("lang") || "en",
  isBotTyping: false,
  courses: [],
  deadlines: [],
  faqs: [],
  usage: { used_pct: 0, tokens_used: 0, queries: 0, budget: 50000 },
};

/* ── DOM refs ──────────────────────────────────────────────────────────── */
const $  = (sel, ctx = document) => ctx.querySelector(sel);
const $$ = (sel, ctx = document) => [...ctx.querySelectorAll(sel)];

/* ── Init ──────────────────────────────────────────────────────────────── */
document.addEventListener("DOMContentLoaded", () => {
  applyTheme();
  bindPanelTabs();
  bindChatInput();
  bindLangButtons();
  loadCourses();
  loadDeadlines();
  loadFAQs();
  loadUsage();
  bindDarkToggle();
  bindChecklist();
  bindClearChat();
});

/* ── Theme ─────────────────────────────────────────────────────────────── */
function applyTheme() {
  document.documentElement.dataset.theme = State.darkMode ? "dark" : "light";
  const icon = $("#dark-toggle i");
  if (icon) icon.className = State.darkMode ? "fas fa-sun" : "fas fa-moon";
}

function bindDarkToggle() {
  const btn = $("#dark-toggle");
  if (!btn) return;
  btn.addEventListener("click", () => {
    State.darkMode = !State.darkMode;
    localStorage.setItem("darkMode", State.darkMode);
    applyTheme();
  });
}

/* ── Panel Tabs ────────────────────────────────────────────────────────── */
function bindPanelTabs() {
  $$(".panel-tab").forEach(tab => {
    tab.addEventListener("click", () => {
      $$(".panel-tab").forEach(t => t.classList.remove("active"));
      $$(".panel-section").forEach(s => s.classList.remove("active"));
      tab.classList.add("active");
      const target = tab.dataset.panel;
      const section = $(`#panel-${target}`);
      if (section) section.classList.add("active");
    });
  });
}

/* ── Language ──────────────────────────────────────────────────────────── */
function bindLangButtons() {
  $$(".lang-btn").forEach(btn => {
    if (btn.dataset.lang === State.lang) btn.classList.add("active");
    btn.addEventListener("click", () => {
      State.lang = btn.dataset.lang;
      localStorage.setItem("lang", State.lang);
      $$(".lang-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      updatePlaceholder();
    });
  });
  updatePlaceholder();
}

function updatePlaceholder() {
  const placeholders = {
    en: "Ask me anything about admissions…",
    hi: "प्रवेश के बारे में कुछ भी पूछें…",
    mr: "प्रवेशाबद्दल काहीही विचारा…",
  };
  const inp = $("#chat-input");
  if (inp) inp.placeholder = placeholders[State.lang] || placeholders.en;
}

/* ── Chat ──────────────────────────────────────────────────────────────── */
function bindChatInput() {
  const input   = $("#chat-input");
  const sendBtn = $("#send-btn");
  if (!input || !sendBtn) return;

  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 120) + "px";
    sendBtn.disabled = !input.value.trim();
  });

  input.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  });
  sendBtn.addEventListener("click", sendMessage);

  // quick prompts
  $$(".quick-prompt").forEach(btn => {
    btn.addEventListener("click", () => {
      input.value = btn.textContent.trim();
      input.dispatchEvent(new Event("input"));
      sendMessage();
    });
  });
}

function bindClearChat() {
  const btn = $("#clear-chat");
  if (!btn) return;
  btn.addEventListener("click", () => {
    const msgs = $("#chat-messages");
    if (!msgs) return;
    msgs.innerHTML = "";
    appendWelcomeMessage();
  });
}

async function sendMessage() {
  if (State.isBotTyping) return;
  const input   = $("#chat-input");
  const sendBtn = $("#send-btn");
  const question = (input.value || "").trim();
  if (!question) return;

  input.value = "";
  input.style.height = "auto";
  sendBtn.disabled = true;

  appendUserMessage(question);
  showTypingIndicator();

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    const data = await res.json();
    hideTypingIndicator();
    appendBotMessage(data.answer || "Sorry, I couldn't process that.", data.sources || []);
    if (data.usage) updateUsageBar(data.usage);
    if (data.usage?.warning) showToast("⚠️ IBM Lite plan: approaching monthly usage limit.", "warning");
  } catch {
    hideTypingIndicator();
    appendBotMessage("Network error. Please check your connection and try again.", []);
  }
}

function appendUserMessage(text) {
  const msgs = $("#chat-messages");
  if (!msgs) return;

  // remove welcome splash if present
  const splash = $(".welcome-msg", msgs);
  if (splash) splash.parentElement?.remove();

  const el = document.createElement("div");
  el.className = "message user";
  el.innerHTML = `
    <div>
      <div class="msg-bubble">${escHtml(text)}</div>
      <div class="msg-time">${now()}</div>
    </div>
    <div class="msg-avatar user"><i class="fas fa-user"></i></div>
  `;
  msgs.appendChild(el);
  scrollToBottom(msgs);
}

function appendBotMessage(text, sources) {
  const msgs = $("#chat-messages");
  if (!msgs) return;

  const formatted = formatBotText(text);
  const sourcesHtml = sources.length
    ? `<div class="msg-sources">
        <span style="font-size:10px;color:var(--text-light);margin-right:4px">Sources:</span>
        ${sources.map(s => `<span class="source-tag" title="Score: ${s.score}">📄 ${escHtml(s.source)}</span>`).join("")}
       </div>`
    : "";

  const el = document.createElement("div");
  el.className = "message bot";
  el.innerHTML = `
    <div class="msg-avatar bot">🎓</div>
    <div>
      <div class="msg-bubble">${formatted}${sourcesHtml}</div>
      <div class="msg-time">${now()}</div>
    </div>
  `;
  msgs.appendChild(el);
  scrollToBottom(msgs);
}

function appendWelcomeMessage() {
  const msgs = $("#chat-messages");
  if (!msgs) return;
  const greetings = window.GREETING_TEXTS || {};
  const text = greetings[State.lang] || greetings.en || "Hello! I'm AdmitBot.";
  const el = document.createElement("div");
  el.className = "message bot";
  el.innerHTML = `
    <div class="msg-avatar bot">🎓</div>
    <div>
      <div class="msg-bubble">
        <div class="welcome-msg">
          <div class="wm-icon">🎓</div>
          <div class="wm-title">Welcome to ${window.INSTITUTION_SHORT || "GITS"} Admissions!</div>
          <div class="wm-sub">${escHtml(text)}</div>
        </div>
      </div>
    </div>
  `;
  msgs.appendChild(el);
}

function showTypingIndicator() {
  State.isBotTyping = true;
  const msgs = $("#chat-messages");
  if (!msgs) return;
  const el = document.createElement("div");
  el.className = "message bot"; el.id = "typing-indicator";
  el.innerHTML = `
    <div class="msg-avatar bot">🎓</div>
    <div class="msg-bubble" style="padding:0">
      <div class="typing-indicator">
        <div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div>
      </div>
    </div>
  `;
  msgs.appendChild(el);
  scrollToBottom(msgs);
}

function hideTypingIndicator() {
  State.isBotTyping = false;
  const el = $("#typing-indicator");
  if (el) el.remove();
}

/* ── Course Explorer ───────────────────────────────────────────────────── */
async function loadCourses(stream = "all") {
  const container = $("#courses-container");
  if (!container) return;
  container.innerHTML = `<div class="empty-state"><i class="fas fa-spinner fa-spin"></i> Loading courses…</div>`;

  try {
    const res  = await fetch(`/api/courses?stream=${encodeURIComponent(stream)}`);
    State.courses = await res.json();
    renderCourses(State.courses);
  } catch {
    container.innerHTML = `<div class="empty-state">Failed to load courses.</div>`;
  }
}

function renderCourses(courses) {
  const container = $("#courses-container");
  if (!container) return;
  if (!courses.length) { container.innerHTML = `<div class="empty-state">No courses found.</div>`; return; }

  const streamBadge = { "Engineering": "eng", "Postgraduate": "pg",
    "Science & Technology": "sci", "Management & Commerce": "mgmt", "Diploma": "dip" };

  container.innerHTML = courses.map(c => {
    const badge = streamBadge[c.stream] || "sci";
    const specs  = c.specialisations?.length
      ? `<div style="margin-top:5px;font-size:11px;color:var(--text-muted)">
           <b>Specialisations:</b> ${c.specialisations.join(", ")}</div>`
      : "";
    return `
      <div class="course-card">
        <div class="course-card-title">
          <span>${escHtml(c.name)}</span>
          <span class="badge-stream badge-${badge}">${escHtml(c.stream)}</span>
        </div>
        <div class="course-meta">
          <span class="meta-chip">⏱ ${escHtml(c.duration)}</span>
          <span class="meta-chip">💺 ${c.seats} seats</span>
          <span class="meta-chip">📋 ${escHtml(c.eligibility)}</span>
          <span class="meta-chip">📝 ${escHtml(c.entrance)}</span>
        </div>
        ${specs}
      </div>`;
  }).join("");
}

/* ── Deadlines ─────────────────────────────────────────────────────────── */
async function loadDeadlines() {
  const container = $("#deadlines-container");
  if (!container) return;
  try {
    const res = await fetch("/api/deadlines");
    State.deadlines = await res.json();
    renderDeadlines(State.deadlines);
  } catch {
    container.innerHTML = `<div class="empty-state">Failed to load deadlines.</div>`;
  }
}

function renderDeadlines(events) {
  const container = $("#deadlines-container");
  if (!container) return;

  const now  = new Date();
  const sorted = [...events].sort((a, b) => new Date(a.date) - new Date(b.date));

  container.innerHTML = sorted.map(ev => {
    const d       = new Date(ev.date);
    const diff    = Math.ceil((d - now) / 86400000);
    let countdownHtml = "";
    if (diff < 0) {
      countdownHtml = `<span class="countdown-badge past">Past</span>`;
    } else if (diff <= 7) {
      countdownHtml = `<span class="countdown-badge urgent">⚡ ${diff}d left</span>`;
    } else {
      countdownHtml = `<span class="countdown-badge">${diff} days</span>`;
    }
    const monthNames = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
    return `
      <div class="deadline-item">
        <div class="deadline-date">
          <div class="dd">${d.getDate()}</div>
          <div class="mon">${monthNames[d.getMonth()]} ${d.getFullYear()}</div>
        </div>
        <div class="deadline-info">
          <div class="event-name">${escHtml(ev.event)}</div>
          <div class="event-meta">
            <span>${escHtml(ev.category)}</span>
            <span>• ${escHtml(ev.programme)}</span>
          </div>
        </div>
        ${countdownHtml}
      </div>`;
  }).join("");
}

/* ── FAQs ───────────────────────────────────────────────────────────────── */
async function loadFAQs() {
  const container = $("#faq-container");
  if (!container) return;
  try {
    const res = await fetch("/api/faqs");
    State.faqs = await res.json();
    renderFAQs(State.faqs);
  } catch {
    container.innerHTML = `<div class="empty-state">Failed to load FAQs.</div>`;
  }
}

function renderFAQs(faqs) {
  const container = $("#faq-container");
  if (!container) return;

  container.innerHTML = faqs.map((faq, i) => `
    <div class="faq-item" id="faq-${i}">
      <div class="faq-question" onclick="toggleFaq(${i})">
        <span>${escHtml(faq.q)}</span>
        <span class="faq-icon"><i class="fas fa-chevron-down"></i></span>
      </div>
      <div class="faq-answer">
        ${escHtml(faq.a)}
        <div class="faq-source">📚 ${escHtml(faq.source)}</div>
      </div>
    </div>`).join("");
}

function toggleFaq(i) {
  const item = $(`#faq-${i}`);
  if (!item) return;
  item.classList.toggle("open");
}

/* ── Document Checklist ────────────────────────────────────────────────── */
function bindChecklist() {
  const progSel = $("#prog-select");
  const catSel  = $("#cat-select");
  const genBtn  = $("#gen-checklist-btn");
  if (!genBtn) return;
  genBtn.addEventListener("click", () => generateChecklist(
    progSel?.value || "b.tech", catSel?.value || "general"
  ));
}

async function generateChecklist(programme, category) {
  const container = $("#checklist-container");
  if (!container) return;
  container.innerHTML = `<div class="empty-state"><i class="fas fa-spinner fa-spin"></i> Generating…</div>`;

  try {
    const res  = await fetch("/api/document-checklist", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ programme, category }),
    });
    const data = await res.json();
    renderChecklist(data);
  } catch {
    container.innerHTML = `<div class="empty-state">Failed to generate checklist.</div>`;
  }
}

function renderChecklist(data) {
  const container = $("#checklist-container");
  if (!container) return;
  const { checklist, note } = data;

  const sections = [
    { key: "base_documents",        label: "📋 Base Documents" },
    { key: "programme_documents",   label: "🎓 Programme-Specific Documents" },
    { key: "category_documents",    label: "🏷️ Category / Reservation Documents" },
    { key: "scholarship_documents", label: "💰 Scholarship / Fee Support Documents" },
  ];

  let html = "";
  sections.forEach(({ key, label }) => {
    const docs = checklist[key] || [];
    if (!docs.length) return;
    html += `<div class="checklist-section">
      <div class="checklist-section-title">${label}</div>
      ${docs.map((doc, i) => `
        <div class="checklist-item" id="ci-${key}-${i}">
          <input type="checkbox" id="chk-${key}-${i}" onchange="toggleCheckItem('${key}-${i}')">
          <label for="chk-${key}-${i}">${escHtml(doc)}</label>
        </div>`).join("")}
    </div>`;
  });

  html += `<div style="background:var(--surface-alt);border:1px solid var(--border);border-radius:8px;padding:10px;font-size:11.5px;color:var(--text-muted);margin-top:6px">
    ℹ️ ${escHtml(note)}
  </div>`;

  container.innerHTML = html;
}

function toggleCheckItem(id) {
  const item = $(`#ci-${id}`);
  if (!item) return;
  item.classList.toggle("checked", $(`#chk-${id}`)?.checked);
}

/* ── Usage bar ─────────────────────────────────────────────────────────── */
async function loadUsage() {
  try {
    const res  = await fetch("/api/usage");
    const data = await res.json();
    updateUsageBar(data);
  } catch { /* silent */ }
}

function updateUsageBar(usage) {
  State.usage = { ...State.usage, ...usage };
  const fill  = $("#usage-fill");
  const label = $("#usage-label");
  if (!fill || !label) return;
  const pct = Math.min(usage.used_pct || 0, 100);
  fill.style.width = pct + "%";
  fill.className   = "usage-bar-fill" + (pct >= 85 ? " danger" : pct >= 60 ? " warning" : "");
  label.textContent = `${pct}% RU`;
}

/* ── Toast ─────────────────────────────────────────────────────────────── */
function showToast(msg, type = "info") {
  const container = $("#toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 5000);
}

/* ── Helpers ────────────────────────────────────────────────────────────── */
function escHtml(s = "") {
  return String(s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function formatBotText(text) {
  // Very light markdown-like formatting
  return escHtml(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`(.+?)`/g, "<code>$1</code>")
    .replace(/\n- /g, "\n• ")
    .replace(/^- /gm, "• ")
    .replace(/\n/g, "<br>")
    .replace(/(•[^\n<]+)/g, m => `<span style="display:block;padding-left:8px">${m}</span>`);
}

function now() {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function scrollToBottom(el) {
  requestAnimationFrame(() => { el.scrollTop = el.scrollHeight; });
}

/* ── Course filter buttons ──────────────────────────────────────────────── */
function filterCourses(stream, btn) {
  $$(".filter-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  loadCourses(stream);
}

// Expose globals needed by inline HTML
window.toggleFaq      = toggleFaq;
window.filterCourses  = filterCourses;
window.toggleCheckItem = toggleCheckItem;
