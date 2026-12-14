/* ==========================================================================
   Nexus CCRM — single-page application
   Vanilla ES2020, no build step, no external runtime dependencies.
   ========================================================================== */
(() => {
  "use strict";

  /* ------------------------------------------------------------------ */
  /* Constants                                                          */
  /* ------------------------------------------------------------------ */
  const ROLE_RANK = { VIEWER: 1, OFFICER: 2, MANAGER: 3, ADMIN: 4 };
  const TIERS = ["STRATEGIC", "PREFERRED", "ACTIVE", "PROSPECT"];
  const COMPANY_STATUSES = ["ACTIVE", "PAUSED", "BLACKLISTED"];
  const MOU_STATUSES = ["DRAFT", "ACTIVE", "EXPIRED", "TERMINATED"];
  const COLLEGE_TYPES = ["GOVERNMENT", "PRIVATE", "AUTONOMOUS", "DEEMED"];
  const EVENT_TYPES = ["WORKSHOP", "WEBINAR", "SEMINAR", "HACKATHON", "CAMPUS_DRIVE", "MEETUP"];
  const EVENT_MODES = ["ONLINE", "OFFLINE", "HYBRID"];
  const EVENT_STATUSES = ["PLANNED", "ONGOING", "COMPLETED", "CANCELLED"];
  const ENGAGEMENT_TYPES = ["INTERNSHIP", "PLACEMENT", "PROJECT", "GUEST_LECTURE", "RESEARCH", "TRAINING"];
  const ENGAGEMENT_STATUSES = ["PROPOSED", "ACTIVE", "COMPLETED", "DROPPED"];
  const ENQUIRY_SOURCES = ["EMAIL", "PHONE", "WEBSITE", "EVENT", "REFERRAL", "LINKEDIN"];
  const PRIORITIES = ["LOW", "MEDIUM", "HIGH", "URGENT"];
  const ENQUIRY_STATUSES = ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"];
  const FOLLOWUP_TYPES = ["CALL", "MEETING", "EMAIL", "VISIT", "DEMO"];
  const FOLLOWUP_STATUSES = ["PENDING", "DONE", "CANCELLED"];
  const USER_ROLES = ["ADMIN", "MANAGER", "OFFICER", "VIEWER"];

  const NAV = [
    { group: "Workspace", items: [
      { key: "dashboard", label: "Dashboard", icon: "grid" },
      { key: "companies", label: "Companies", icon: "building" },
      { key: "colleges", label: "Colleges", icon: "cap" },
      { key: "mous", label: "MoUs", icon: "file" },
      { key: "events", label: "Events", icon: "calendar" },
      { key: "engagements", label: "Engagements", icon: "briefcase" },
    ]},
    { group: "Relationships", items: [
      { key: "enquiries", label: "Enquiries", icon: "inbox" },
      { key: "followups", label: "Follow-ups", icon: "clock" },
    ]},
    { group: "Intelligence", items: [
      { key: "analytics", label: "Analytics", icon: "chart" },
      { key: "strategy", label: "Strategy lab", icon: "flask" },
      { key: "insights", label: "Insights", icon: "sparkles" },
    ]},
    { group: "Governance", items: [
      { key: "audit", label: "Audit trail", icon: "shield", minRole: "MANAGER" },
      { key: "team", label: "Team", icon: "users", minRole: "ADMIN" },
    ]},
  ];

  const KIND_ICON = {
    company: "building", college: "cap", mou: "file", event: "calendar",
    engagement: "briefcase", enquiry: "inbox", followup: "clock", contact: "users", health: "sparkles",
  };
  const KIND_LABEL = {
    company: "Company", college: "College", mou: "MoU", event: "Event",
    engagement: "Engagement", enquiry: "Enquiry", followup: "Follow-up", contact: "Contact", user: "User",
  };

  /* ------------------------------------------------------------------ */
  /* DOM + utility helpers                                              */
  /* ------------------------------------------------------------------ */
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, (ch) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]
    ));
  }

  function safeHttpUrl(value) {
    if (!value) return null;
    let raw = String(value).trim();
    if (!/^[a-z][a-z0-9+.-]*:/i.test(raw)) raw = `https://${raw}`;
    try {
      const parsed = new URL(raw);
      return parsed.protocol === "http:" || parsed.protocol === "https:" ? parsed.href : null;
    } catch (_) {
      return null;
    }
  }

  function websiteLink(value) {
    if (!value) return '<span class="muted">—</span>';
    const url = safeHttpUrl(value);
    if (!url) return `<span class="muted">${esc(value)}</span>`;
    return `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(String(value).replace(/^https?:\/\//, ""))}</a>`;
  }

  function downloadText(filename, content, mime = "text/markdown;charset=utf-8") {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  }

  function titleCase(value) {
    return String(value ?? "").toLowerCase().replace(/(^|[_\s-])([a-z])/g, (_, p, c) => `${p ? " " : ""}${c.toUpperCase()}`);
  }

  function initials(name) {
    return String(name || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
  }

  function parseDate(value) {
    if (!value) return null;
    if (value instanceof Date) return value;
    if (typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
      const [y, m, d] = value.split("-").map(Number);
      return new Date(y, m - 1, d);
    }
    if (typeof value === "string" && value.includes("T") && !/[Zz]|[+-]\d{2}:?\d{2}$/.test(value)) {
      return new Date(`${value}Z`);
    }
    return new Date(value);
  }

  function fmtDate(value, opts = {}) {
    const d = parseDate(value);
    if (!d || Number.isNaN(d.getTime())) return "—";
    return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric", ...opts });
  }

  function fmtDay(value) {
    const d = parseDate(value);
    if (!d || Number.isNaN(d.getTime())) return "—";
    return d.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
  }

  function fmtDateTime(value) {
    const d = parseDate(value);
    if (!d || Number.isNaN(d.getTime())) return "—";
    return d.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  }

  function timeAgo(value) {
    const d = parseDate(value);
    if (!d || Number.isNaN(d.getTime())) return "—";
    const seconds = Math.round((Date.now() - d.getTime()) / 1000);
    if (seconds < 60) return "just now";
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
    const days = Math.floor(seconds / 86400);
    if (days === 1) return "yesterday";
    if (days < 30) return `${days}d ago`;
    if (days < 365) return `${Math.floor(days / 30)}mo ago`;
    return `${Math.floor(days / 365)}y ago`;
  }

  function daysFromToday(value) {
    const d = parseDate(value);
    if (!d) return null;
    const start = new Date(); start.setHours(0, 0, 0, 0);
    const target = new Date(d); target.setHours(0, 0, 0, 0);
    return Math.round((target - start) / 86400000);
  }

  function dueLabel(value) {
    const days = daysFromToday(value);
    if (days === null) return "No due date";
    if (days === 0) return "Today";
    if (days === 1) return "Tomorrow";
    if (days === -1) return "Yesterday";
    if (days < 0) return `${Math.abs(days)}d overdue`;
    return `in ${days}d`;
  }

  function dateInput(value) {
    const d = parseDate(value);
    if (!d || Number.isNaN(d.getTime())) return "";
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function dateTimeInput(value) {
    if (typeof value === "string" && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return value;
    const d = parseDate(value);
    if (!d || Number.isNaN(d.getTime())) return "";
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}T${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  }

  function futureDateTime(days, hour = 10) {
    const d = new Date();
    d.setDate(d.getDate() + days);
    d.setHours(hour, 0, 0, 0);
    return dateTimeInput(d);
  }

  function toUtcTimestamp(localValue) {
    if (!localValue) return null;
    const d = new Date(localValue);
    if (Number.isNaN(d.getTime())) return null;
    return d.toISOString().slice(0, 19);
  }

  function plusDays(days, withTime = false) {
    const d = new Date();
    d.setDate(d.getDate() + days);
    return withTime ? dateTimeInput(d) : dateInput(d);
  }

  function plural(count, singular, pluralForm) {
    return `${count} ${count === 1 ? singular : (pluralForm || `${singular}s`)}`;
  }

  function qs(params) {
    const search = new URLSearchParams();
    Object.entries(params || {}).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") search.set(key, value);
    });
    const out = search.toString();
    return out ? `?${out}` : "";
  }

  function badge(text, tone = "slate") {
    return `<span class="badge b-${tone}">${esc(text)}</span>`;
  }

  function statusTone(status) {
    const map = {
      ACTIVE: "green", STRATEGIC: "violet", PREFERRED: "indigo", PROSPECT: "slate",
      PAUSED: "amber", BLACKLISTED: "rose", DRAFT: "slate", EXPIRED: "rose", TERMINATED: "amber",
      PLANNED: "indigo", ONGOING: "teal", COMPLETED: "green", CANCELLED: "rose",
      PROPOSED: "indigo", DROPPED: "rose", OPEN: "amber", IN_PROGRESS: "indigo",
      RESOLVED: "green", CLOSED: "slate", PENDING: "amber", DONE: "green",
      URGENT: "rose", HIGH: "amber", MEDIUM: "indigo", LOW: "slate",
      REGISTERED: "indigo", ATTENDED: "green", WAITLISTED: "amber",
      ADMIN: "violet", MANAGER: "indigo", OFFICER: "teal", VIEWER: "slate",
      LOGIN: "teal", LOGOUT: "slate", CREATE: "indigo", UPDATE: "amber", DELETE: "rose",
      COMPLETE: "green", RENEW: "teal", MAINTENANCE: "slate", DEACTIVATE: "rose",
    };
    return map[status] || "slate";
  }

  function statusBadge(status) {
    if (!status) return "—";
    return badge(String(status).replace(/_/g, " "), statusTone(status));
  }

  function healthTone(grade) {
    return grade === "STRONG" ? "green" : grade === "WARM" ? "amber" : "rose";
  }

  function healthTag(score, grade, showScore = true) {
    if (score === null || score === undefined) return `<span class="muted">—</span>`;
    return `<span class="health health-${esc(grade || "WARM")}"><i></i>${esc(grade || "")}${showScore ? ` <span class="muted">${score}</span>` : ""}</span>`;
  }

  function healthRing(score, grade, size = "") {
    const pct = Math.max(0, Math.min(100, Number(score) || 0));
    return `<span class="health-ring ${size}" style="--pct:${pct};--ring:${grade === "STRONG" ? "var(--green)" : grade === "WARM" ? "var(--amber)" : "var(--rose)"}"><span>${pct}</span></span>`;
  }

  function trendTag(value) {
    const number = Number(value) || 0;
    return `<span class="trend ${number >= 0 ? "up" : "down"}"><svg class="icon" style="transform:rotate(${number >= 0 ? 0 : 180}deg)"><use href="#i-trend"/></svg>${Math.abs(number)}%</span>`;
  }

  function emptyState(title, detail = "") {
    return `<div class="empty-state"><div class="empty-icon"><svg class="icon"><use href="#i-search"/></svg></div><h3>${esc(title)}</h3><p>${esc(detail)}</p></div>`;
  }

  function icon(name, cls = "icon") {
    return `<svg class="${cls}"><use href="#i-${name}"/></svg>`;
  }

  function can(minRole) {
    return (ROLE_RANK[state.user?.role] || 0) >= ROLE_RANK[minRole];
  }
  const canWrite = () => can("OFFICER");
  const canManage = () => can("MANAGER");

  function debounce(fn, wait = 200) {
    let timer;
    return (...args) => {
      clearTimeout(timer);
      timer = setTimeout(() => fn(...args), wait);
    };
  }

  /* ------------------------------------------------------------------ */
  /* State + API                                                        */
  /* ------------------------------------------------------------------ */
  const state = {
    token: localStorage.getItem("ccrm_token") || null,
    user: JSON.parse(localStorage.getItem("ccrm_user") || "null"),
    route: "dashboard",
    pendingHook: null,
    listReload: null,
    drawer: null,
    dragEnquiry: null,
    palette: { items: [], selected: 0 },
    refs: {},
    notifications: [],
    notifTimer: null,
  };

  async function api(path, options = {}) {
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    if (state.token) headers.Authorization = `Bearer ${state.token}`;
    let body;
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(options.body);
    }
    let response;
    try {
      response = await fetch(path, { method: options.method || "GET", headers, body });
    } catch (error) {
      throw new Error("Network unreachable. Check your connection and retry.");
    }
    if (response.status === 401 && !options.silent) {
      signOutLocal();
      throw new Error("Your session expired. Please sign in again.");
    }
    let data = null;
    if (response.status !== 204) {
      data = await response.json().catch(() => null);
    }
    if (!response.ok) {
      let message = data?.detail;
      if (Array.isArray(data?.errors) && data.errors.length) {
        message = `${data.errors[0].field ? `${data.errors[0].field}: ` : ""}${data.errors[0].message}`;
      }
      if (typeof message !== "string") message = `Request failed (${response.status})`;
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return data;
  }

  function toast(message, type = "info") {
    const host = $("#toasts");
    const node = document.createElement("div");
    node.className = `toast ${type}`;
    node.innerHTML = `${icon(type === "success" ? "check" : type === "error" ? "alert" : "sparkles")}<span>${esc(message)}</span>`;
    host.appendChild(node);
    setTimeout(() => {
      node.style.opacity = "0";
      node.style.transform = "translateY(6px)";
      setTimeout(() => node.remove(), 220);
    }, 4200);
  }

  /* ------------------------------------------------------------------ */
  /* Auth                                                               */
  /* ------------------------------------------------------------------ */
  function signOutLocal() {
    state.token = null;
    state.user = null;
    localStorage.removeItem("ccrm_token");
    localStorage.removeItem("ccrm_user");
    if (state.notifTimer) { clearInterval(state.notifTimer); state.notifTimer = null; }
    state.notifications = [];
    const badge = $("#notify-badge");
    if (badge) badge.hidden = true;
    const panel = $("#notif-panel");
    if (panel) panel.hidden = true;
    closeDrawer();
    closeModal();
    closePalette();
    $("#app-shell").hidden = true;
    $("#login-screen").hidden = false;
    $("#login-password").value = "";
  }

  async function boot() {
    loadDemoAccounts();
    if (state.token && state.user) {
      try {
        const user = await api("/api/auth/me", { silent: true });
        state.user = user;
        localStorage.setItem("ccrm_user", JSON.stringify(user));
        startApp();
        return;
      } catch (_) {
        state.token = null;
        localStorage.removeItem("ccrm_token");
      }
    }
    $("#app-shell").hidden = true;
    $("#login-screen").hidden = false;
  }

  async function loadDemoAccounts() {
    try {
      const data = await api("/api/auth/demo-accounts", { silent: true });
      const host = $("#demo-accounts");
      host.innerHTML = data.accounts.map((account) => `
        <button type="button" class="demo-account" data-demo-email="${esc(account.email)}" data-demo-password="${esc(account.password)}">
          <span class="avatar">${esc(initials(account.name))}</span>
          <span class="da-role">${esc(account.role)}</span>
          <span class="da-email">${esc(account.email)}</span>
        </button>
      `).join("");
      $$("#demo-accounts .demo-account").forEach((button) => {
        button.addEventListener("click", () => {
          $("#login-email").value = button.dataset.demoEmail;
          $("#login-password").value = button.dataset.demoPassword;
          $("#login-form").requestSubmit();
        });
      });
    } catch (_) { /* demo accounts are optional */ }
  }

  $("#login-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = $("#login-submit");
    const errorBox = $("#login-error");
    errorBox.hidden = true;
    button.disabled = true;
    button.textContent = "Signing in…";
    try {
      const data = await api("/api/auth/login", {
        method: "POST",
        body: { email: $("#login-email").value.trim(), password: $("#login-password").value },
        silent: true,
      });
      state.token = data.access_token;
      state.user = data.user;
      localStorage.setItem("ccrm_token", data.access_token);
      localStorage.setItem("ccrm_user", JSON.stringify(data.user));
      startApp();
    } catch (error) {
      errorBox.textContent = error.message;
      errorBox.hidden = false;
    } finally {
      button.disabled = false;
      button.innerHTML = `Sign in ${icon("chevron")}`;
    }
  });

  const THEME_KEY = "ccrm_theme";
  const SIDEBAR_KEY = "ccrm_sidebar_collapsed";

  function applyTheme(theme, persist = true) {
    const value = theme === "light" ? "light" : "dark";
    document.documentElement.dataset.theme = value;
    if (persist) {
      try { localStorage.setItem(THEME_KEY, value); } catch (_) { /* ignore */ }
    }
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", value === "light" ? "#f3f6fc" : "#060a13");
    $$(".theme-toggle").forEach((button) => {
      const label = value === "dark" ? "Switch to light theme" : "Switch to dark theme";
      button.innerHTML = `<svg class="icon"><use href="#i-${value === "dark" ? "sun" : "moon"}"/></svg>`;
      button.title = label;
      button.setAttribute("aria-label", label);
    });
  }

  function toggleTheme() {
    applyTheme(document.documentElement.dataset.theme === "light" ? "dark" : "light");
  }

  function applySidebar(collapsed, persist = true) {
    const shell = $("#app-shell");
    if (!shell) return;
    shell.classList.toggle("sidebar-collapsed", collapsed);
    if (persist) {
      try { localStorage.setItem(SIDEBAR_KEY, collapsed ? "1" : "0"); } catch (_) { /* ignore */ }
    }
    const button = $("#collapse-btn");
    if (button) {
      const label = collapsed ? "Expand sidebar" : "Collapse sidebar";
      button.title = label;
      button.setAttribute("aria-label", label);
    }
  }

  function renderNotifications() {
    const host = $("#notif-list");
    if (!host) return;
    const insights = state.notifications || [];
    const actionable = insights.filter((item) => item.severity === "critical" || item.severity === "warning");
    const badge = $("#notify-badge");
    if (badge) {
      badge.hidden = actionable.length === 0;
      badge.textContent = actionable.length > 9 ? "9+" : String(actionable.length);
    }
    if (!insights.length) {
      host.innerHTML = `<div class="notif-empty">${icon("check")}<span>No live signals. The relationship graph is calm.</span></div>`;
      return;
    }
    host.innerHTML = insights.slice(0, 7).map((item) => {
      const iconName = item.severity === "critical" ? "alert" : item.severity === "success" ? "check" : item.severity === "warning" ? "clock" : "sparkles";
      return `<button type="button" class="notif-item ${esc(item.severity)}" data-action="open-insight" data-entity="${esc(item.entity || "")}" data-id="${item.entity_id || ""}">
        <span class="notif-icon">${icon(iconName)}</span>
        <span class="notif-copy"><strong>${esc(item.title)}</strong><small>${esc(item.category)} · ${esc(item.detail)}</small></span>
      </button>`;
    }).join("");
  }

  async function refreshNotifications(showFeedback = false) {
    if (!state.token) return;
    try {
      const insights = await api("/api/insights");
      state.notifications = insights;
      renderNotifications();
      if (showFeedback) toast("Signals refreshed.", "info");
    } catch (_) {
      if (showFeedback) toast("Could not refresh signals.", "error");
    }
  }

  function setupNotifications() {
    const panel = $("#notif-panel");
    const button = $("#notify-btn");
    if (!panel || !button) return;
    button.addEventListener("click", () => {
      const willOpen = panel.hidden;
      panel.hidden = !willOpen;
      if (willOpen) {
        renderNotifications();
        refreshNotifications();
      }
    });
    $("#notif-refresh")?.addEventListener("click", (event) => {
      event.stopPropagation();
      refreshNotifications(true);
    });
    $("#notif-list")?.addEventListener("click", () => { panel.hidden = true; });
    $(".notif-foot", panel)?.addEventListener("click", () => { panel.hidden = true; });
    document.addEventListener("click", (event) => {
      if (panel.hidden) return;
      if (event.target.closest("#notif-panel") || event.target.closest("#notify-btn")) return;
      panel.hidden = true;
    });
  }

  function startNotificationPolling() {
    if (state.notifTimer) clearInterval(state.notifTimer);
    refreshNotifications();
    state.notifTimer = setInterval(() => refreshNotifications(), 120000);
  }

  function startApp() {
    $("#login-screen").hidden = true;
    $("#app-shell").hidden = false;
    $("#user-name").textContent = state.user.name;
    $("#user-role").textContent = state.user.title || state.user.role;
    $("#user-avatar").textContent = initials(state.user.name);
    $("#user-chip").title = `${state.user.email} · Click to sign out`;
    buildNav();
    state.route = null;
    if (!location.hash) location.hash = "#/dashboard";
    else renderRoute();
    loadMeta();
    loadDeploymentInfo();
    startNotificationPolling();
  }

  function buildNav() {
    const host = $("#side-nav");
    host.innerHTML = NAV.map((group) => {
      const items = group.items.filter((item) => !item.minRole || can(item.minRole));
      if (!items.length) return "";
      return `
        <div class="nav-group">
          <div class="nav-label">${esc(group.group)}</div>
          ${items.map((item) => `
            <a class="nav-item" href="#/${item.key}" data-nav="${item.key}" title="${esc(item.label)}" aria-label="${esc(item.label)}">
              ${icon(item.icon)}<span>${esc(item.label)}</span>
            </a>`).join("")}
        </div>`;
    }).join("");
  }

  async function loadMeta() {
    try {
      state.meta = await api("/api/meta/options");
    } catch (_) { /* optional */ }
  }

  async function loadDeploymentInfo() {
    try {
      const info = await api("/api/deployment", { silent: true });
      state.deployment = info;
      const label = document.querySelector("#side-deploy");
      if (label) {
        label.textContent = info.deployed
          ? `v${info.version} · ${info.commit_short || "deployed"}`
          : `v${info.version} · local`;
        label.title = [
          info.provider ? `Provider: ${info.provider}` : null,
          info.environment ? `Environment: ${info.environment}` : null,
          info.database ? `Database: ${info.database}` : null,
          info.commit ? `Commit: ${info.commit}` : null,
        ].filter(Boolean).join(" · ");
      }
    } catch (_) { /* optional */ }
  }

  $("#user-chip").addEventListener("click", async () => {
    if (!window.confirm("Sign out of Nexus CCRM?")) return;
    try { await api("/api/auth/logout", { method: "POST" }); } catch (_) { /* ignore */ }
    signOutLocal();
  });

  /* ------------------------------------------------------------------ */
  /* Routing                                                            */
  /* ------------------------------------------------------------------ */
  const ROUTE_META = {
    dashboard: ["Workspace", "Command centre"],
    companies: ["Relationship graph", "Corporate partners"],
    colleges: ["Relationship graph", "Campus network"],
    mous: ["Partnerships", "Memorandums of Understanding"],
    events: ["Campus activity", "Events & workshops"],
    engagements: ["Student outcomes", "Engagements"],
    enquiries: ["Pipeline", "Enquiries"],
    followups: ["Pipeline", "Follow-ups"],
    analytics: ["Intelligence", "Growth analytics"],
    strategy: ["Intelligence", "Strategy lab"],
    insights: ["Intelligence", "Relationship insights"],
    audit: ["Governance", "Audit trail"],
    team: ["Governance", "Team"],
  };

  const RENDERERS = {
    dashboard: renderDashboard,
    companies: () => renderListPage(LIST_PAGES.companies),
    colleges: () => renderListPage(LIST_PAGES.colleges),
    mous: () => renderListPage(LIST_PAGES.mous),
    events: () => renderListPage(LIST_PAGES.events),
    engagements: () => renderListPage(LIST_PAGES.engagements),
    enquiries: renderEnquiries,
    followups: renderFollowups,
    analytics: renderAnalytics,
    strategy: renderStrategy,
    insights: renderInsights,
    audit: renderAudit,
    team: renderTeam,
  };

  function currentRoute() {
    const raw = location.hash.replace(/^#\/?/, "").split("?")[0];
    return RENDERERS[raw] ? raw : "dashboard";
  }

  async function renderRoute() {
    const route = currentRoute();
    state.route = route;
    state.listReload = null;
    const meta = ROUTE_META[route] || ["Workspace", "Dashboard"];
    $("#page-eyebrow").textContent = meta[0];
    $("#page-title").textContent = meta[1];
    $$("#side-nav .nav-item").forEach((item) => item.classList.toggle("active", item.dataset.nav === route));
    $("#sidebar").classList.remove("open");
    const view = $("#view");
    view.innerHTML = loadingView();
    try {
      await RENDERERS[route]();
    } catch (error) {
      view.innerHTML = `<div class="card pad">${emptyState("Could not load this view", error.message)}</div>`;
    }
    const hook = state.pendingHook;
    state.pendingHook = null;
    if (hook) { try { await hook(); } catch (error) { toast(error.message, "error"); } }
  }

  window.addEventListener("hashchange", renderRoute);

  function navigateTo(route, hook) {
    state.pendingHook = hook || null;
    if (currentRoute() === route) renderRoute();
    else location.hash = `#/${route}`;
  }

  function loadingView() {
    return `<div class="kpi-grid">${[0, 1, 2, 3].map(() => `<div class="kpi"><div class="skeleton" style="width:45%"></div><div class="skeleton" style="width:60%;height:28px;margin:14px 0 6px"></div><div class="skeleton" style="width:70%"></div></div>`).join("")}</div>
      <div class="card"><div class="loading-rows">${[0, 1, 2, 3, 4, 5].map(() => `<div class="skeleton" style="width:${70 + Math.random() * 25}%"></div>`).join("")}</div></div>`;
  }

  /* ------------------------------------------------------------------ */
  /* Global click delegation                                            */
  /* ------------------------------------------------------------------ */
  document.addEventListener("click", async (event) => {
    const nav = event.target.closest("[data-nav]");
    if (nav) { event.preventDefault(); navigateTo(nav.dataset.nav); return; }

    const actionEl = event.target.closest("[data-action]");
    if (!actionEl) return;
    const action = actionEl.dataset.action;
    const id = Number(actionEl.dataset.id);
    const kind = actionEl.dataset.kind;

    try {
      switch (action) {
        case "palette": openPalette(); break;
        case "refresh": renderRoute(); break;
        case "menu": $("#sidebar").classList.toggle("open"); break;
        case "close-menu": $("#sidebar").classList.remove("open"); break;
        case "open-company": openCompany(id); break;
        case "open-college": openCollege(id); break;
        case "open-event": openEvent(id); break;
        case "new": openCreate(kind); break;
        case "edit": event.stopPropagation(); await openEdit(kind, id); break;
        case "delete": event.stopPropagation(); await deleteEntity(kind, id); break;
        case "complete-followup": await completeFollowup(id); break;
        case "renew-mou": await renewMou(id); break;
        case "add-contact": await openContactForm(actionEl.dataset.companyId); break;
        case "add-registration": await openRegistrationForm(id); break;
        case "delete-registration": await deleteRegistration(Number(actionEl.dataset.eventId), id); break;
        case "renewal-brief": await openRenewalBrief(id); break;
        case "download-brief": await downloadRenewalBrief(id); break;
        case "download-plan": downloadActionPlan(); break;
        case "edit-contact": await openEdit("contact", id); break;
        case "delete-contact": await deleteEntity("contact", id); break;
        case "open-insight": await openInsight(actionEl.dataset.entity, Number(actionEl.dataset.id)); break;
        case "toggle-user": await toggleUser(id); break;
        case "export": await exportEntity(actionEl.dataset.kind); break;
        case "logout": signOutLocal(); break;
        default: break;
      }
    } catch (error) {
      toast(error.message, "error");
    }
  });

  /* ------------------------------------------------------------------ */
  /* Shared UI: page heading, pagination, list page                     */
  /* ------------------------------------------------------------------ */
  function pageHeading(title, subtitle, actions = "") {
    return `<div class="split-title">
      <div><h2>${esc(title)}</h2><p>${esc(subtitle)}</p></div>
      <div class="spacer"></div>${actions}
    </div>`;
  }

  function paginationBar(result, onPage) {
    return `<div class="pager">
      <span>${result.total ? `Showing ${(result.page - 1) * result.page_size + 1}–${Math.min(result.page * result.page_size, result.total)} of ${result.total}` : "No records"}</span>
      <span class="spacer"></span>
      <button type="button" data-page="${result.page - 1}" ${result.page <= 1 ? "disabled" : ""} aria-label="Previous">←</button>
      <span>Page ${result.page} / ${result.pages}</span>
      <button type="button" data-page="${result.page + 1}" ${result.page >= result.pages ? "disabled" : ""} aria-label="Next">→</button>
    </div>`;
  }

  function actionButtons(kind, id, extra = "") {
    return `<div class="row-actions" data-row-action>
      ${extra}
      ${canWrite() ? `<button class="icon-btn sm" data-action="edit" data-kind="${kind}" data-id="${id}" title="Edit">${icon("file")}</button>` : ""}
      ${canManage() ? `<button class="icon-btn sm" data-action="delete" data-kind="${kind}" data-id="${id}" title="Delete">${icon("x")}</button>` : ""}
    </div>`;
  }

  async function renderListPage(config) {
    const view = $("#view");
    const filterHtml = (config.filters || []).map((filter) => `
      <select class="select" data-filter="${filter.param || filter.name}">
        <option value="">${esc(filter.label)}</option>
        ${filter.options.map((option) => `<option value="${esc(option)}">${esc(titleCase(option))}</option>`).join("")}
      </select>`).join("");

    view.innerHTML = `
      ${pageHeading(config.title, config.subtitle, canWrite() && config.canCreate !== false ? `<button class="btn btn-primary" data-action="new" data-kind="${config.kind}">${icon("plus")} New ${esc(config.singular)}</button>` : "")}
      <div class="toolbar">
        <div class="search-box">${icon("search")}<input id="list-search" placeholder="${esc(config.searchPlaceholder)}" autocomplete="off"></div>
        ${filterHtml}
        <span class="spacer"></span>
        ${config.exportable ? `<button class="btn sm" data-action="export" data-kind="${config.kind}">${icon("download")} Export CSV</button>` : ""}
        <button class="icon-btn" data-action="refresh" title="Refresh">${icon("refresh")}</button>
      </div>
      <div class="card">
        <div id="list-table" class="table-wrap"><div class="loading-rows">${[0,1,2,3,4].map(() => `<div class="skeleton" style="width:${75 + Math.random() * 20}%"></div>`).join("")}</div></div>
        <div id="list-pager"></div>
      </div>`;

    const showActions = () => canWrite() || config.showActionsForAll;

    const listState = { page: 1, q: "", filters: {} };
    const search = $("#list-search");
    search.addEventListener("input", debounce(() => { listState.q = search.value.trim(); listState.page = 1; load(); }, 260));
    $$("[data-filter]", view).forEach((select) => {
      select.addEventListener("change", () => {
        listState.filters[select.dataset.filter] = select.value;
        listState.page = 1;
        load();
      });
    });

    async function load() {
      const table = $("#list-table");
      table.innerHTML = `<div class="loading-rows">${[0,1,2,3,4].map(() => `<div class="skeleton" style="width:${75 + Math.random() * 20}%"></div>`).join("")}</div>`;
      try {
        const sort = config.defaultSort || {};
        const data = await api(`${config.endpoint}${qs({ page: listState.page, page_size: 12, q: listState.q, sort: sort.sort, order: sort.order, ...listState.filters })}`);
        if (!data.items.length) {
          table.innerHTML = emptyState(`No ${config.singular.toLowerCase()}s found`, listState.q ? "Try a different search or filter." : "Create the first record to get started.");
        } else {
          table.innerHTML = `<table class="data">
            <thead><tr>${config.columns.map((col) => `<th${col.align ? ` style="text-align:${col.align}"` : ""}>${esc(col.label)}</th>`).join("")}${showActions() ? "<th></th>" : ""}</tr></thead>
            <tbody>${data.items.map((row) => `<tr class="${config.onRow ? "clickable" : ""}" ${config.onRow ? `data-open="${config.kind}" data-id="${row.id}"` : ""}>
              ${config.columns.map((col) => `<td${col.align ? ` style="text-align:${col.align}"` : ""}>${col.render(row)}</td>`).join("")}
              ${showActions() ? `<td>${actionButtons(config.kind, row.id, config.extraAction ? config.extraAction(row) : "")}</td>` : ""}
            </tr>`).join("")}</tbody>
          </table>`;
          if (config.onRow) {
            $$("tbody tr[data-open]", table).forEach((tr) => {
              tr.addEventListener("click", (event) => {
                if (event.target.closest("[data-row-action]")) return;
                config.onRow(Number(tr.dataset.id));
              });
            });
          }
        }
        const pager = $("#list-pager");
        pager.innerHTML = paginationBar(data, () => {});
        $$("button[data-page]", pager).forEach((button) => button.addEventListener("click", () => {
          if (button.disabled) return;
          listState.page = Number(button.dataset.page);
          load();
        }));
      } catch (error) {
        table.innerHTML = emptyState("Could not load records", error.message);
      }
    }
    state.listReload = load;
    await load();
  }

  /* ------------------------------------------------------------------ */
  /* List definitions                                                   */
  /* ------------------------------------------------------------------ */
  const LIST_PAGES = {
    companies: {
      kind: "company", singular: "Company", endpoint: "/api/companies",
      defaultSort: { sort: "name", order: "asc" }, exportable: true,
      title: "Corporate partners", subtitle: "Every partner, owner and relationship pulse in one view.",
      searchPlaceholder: "Search companies, industries, cities…",
      filters: [
        { name: "tier", label: "All tiers", options: TIERS },
        { name: "status_filter", label: "All statuses", options: COMPANY_STATUSES },
      ],
      columns: [
        { label: "Company", render: (r) => `<span class="cell-main">${esc(r.name)}</span><span class="cell-sub">${esc(r.industry)}${r.hq_city ? ` · ${esc(r.hq_city)}` : ""}</span>` },
        { label: "Tier", render: (r) => badge(r.tier, statusTone(r.tier)) },
        { label: "Health", render: (r) => healthTag(r.health_score, r.health_grade) },
        { label: "Owner", render: (r) => r.owner ? esc(r.owner.name) : `<span class="muted">Unassigned</span>` },
        { label: "Last touch", render: (r) => r.last_touch ? `<span title="${esc(fmtDateTime(r.last_touch))}">${esc(timeAgo(r.last_touch))}</span>` : `<span class="muted">—</span>` },
        { label: "Open enquiries", align: "right", render: (r) => `<span class="num">${r.open_enquiry_count}</span>` },
      ],
      onRow: (id) => openCompany(id),
    },
    colleges: {
      kind: "college", singular: "College", endpoint: "/api/colleges",
      defaultSort: { sort: "name", order: "asc" }, exportable: true,
      title: "Campus network", subtitle: "Institutional contacts, MoU coverage and student engagement.",
      searchPlaceholder: "Search colleges, codes, cities…",
      filters: [{ name: "type", label: "All types", options: COLLEGE_TYPES }],
      columns: [
        { label: "College", render: (r) => `<span class="cell-main">${esc(r.name)}</span><span class="cell-sub">${esc(r.code)} · ${esc(r.city)}, ${esc(r.state)}</span>` },
        { label: "Type", render: (r) => badge(r.type, "slate") },
        { label: "Active MoUs", align: "right", render: (r) => `<span class="num">${r.active_mou_count}</span> <span class="muted">/ ${r.mou_count}</span>` },
        { label: "Engagements", align: "right", render: (r) => `<span class="num">${r.engagement_count}</span>` },
        { label: "Students", align: "right", render: (r) => `<span class="num">${Number(r.student_count).toLocaleString("en-IN")}</span>` },
        { label: "Placement officer", render: (r) => r.placement_officer ? `<span class="cell-main">${esc(r.placement_officer)}</span><span class="cell-sub">${esc(r.po_email || "")}</span>` : `<span class="muted">—</span>` },
      ],
      onRow: (id) => openCollege(id),
    },
    mous: {
      kind: "mou", singular: "MoU", endpoint: "/api/mous",
      defaultSort: { sort: "valid_until", order: "asc" }, exportable: true, showActionsForAll: true,
      title: "Partnership agreements", subtitle: "Validity windows, renewals and coverage across the network.",
      searchPlaceholder: "Search MoU titles and scope…",
      filters: [{ name: "status_filter", label: "All statuses", options: MOU_STATUSES }],
      columns: [
        { label: "MoU", render: (r) => `<span class="cell-main">${esc(r.title)}</span><span class="cell-sub">#${r.id} · ${esc(r.company?.name || "")} × ${esc(r.college?.code || "")}</span>` },
        { label: "Status", render: (r) => statusBadge(r.status) },
        { label: "Valid from", render: (r) => esc(fmtDate(r.valid_from)) },
        { label: "Valid until", render: (r) => `${esc(fmtDate(r.valid_until))}<span class="cell-sub">${r.days_to_expiry !== null && r.days_to_expiry !== undefined ? (r.days_to_expiry < 0 ? "lapsed" : `${r.days_to_expiry}d left`) : ""}</span>` },
        { label: "Expiry", render: (r) => {
          if (r.status !== "ACTIVE") return `<span class="muted">—</span>`;
          const days = r.days_to_expiry;
          if (days === null || days === undefined) return "—";
          return days <= 30 ? `<span class="chip warn">${days}d</span>` : `<span class="chip good">${days}d</span>`;
        }},
      ],
      extraAction: (r) => [
        `<button class="icon-btn sm" data-action="renewal-brief" data-id="${r.id}" title="Renewal brief">${icon("sparkles")}</button>`,
        canWrite() && r.status === "ACTIVE" ? `<button class="icon-btn sm" data-action="renew-mou" data-id="${r.id}" title="Renew 12 months">${icon("refresh")}</button>` : "",
      ].join(""),
      onRow: (id) => (canWrite() ? openEdit("mou", id) : openRenewalBrief(id)),
    },
    events: {
      kind: "event", singular: "Event", endpoint: "/api/events", exportable: true,
      title: "Events & workshops", subtitle: "Workshops, drives and hackathons across campuses.",
      searchPlaceholder: "Search events and venues…",
      filters: [
        { name: "status_filter", label: "All statuses", options: EVENT_STATUSES },
        { name: "type", label: "All types", options: EVENT_TYPES },
      ],
      columns: [
        { label: "Event", render: (r) => `<span class="cell-main">${esc(r.title)}</span><span class="cell-sub">${esc(titleCase(r.type))} · ${esc(titleCase(r.mode))}</span>` },
        { label: "When", render: (r) => `<span class="cell-strong">${esc(fmtDay(r.starts_at))}</span><span class="cell-sub">${esc(fmtDateTime(r.starts_at).split(", ").slice(-1)[0] || "")}</span>` },
        { label: "Parties", render: (r) => `<span class="cell-sub">${esc(r.company?.name || "—")}</span><span class="cell-sub">${esc(r.college?.code || "—")}</span>` },
        { label: "Seats", align: "right", render: (r) => `<span class="num">${r.registered_count}</span><span class="muted"> / ${r.capacity || "∞"}</span>` },
        { label: "Status", render: (r) => statusBadge(r.status) },
      ],
      onRow: (id) => openEvent(id),
    },
    engagements: {
      kind: "engagement", singular: "Engagement", endpoint: "/api/engagements", exportable: true,
      title: "Student engagements", subtitle: "Internships, placements, projects and everything in between.",
      searchPlaceholder: "Search engagements…",
      filters: [
        { name: "status_filter", label: "All statuses", options: ENGAGEMENT_STATUSES },
        { name: "type", label: "All types", options: ENGAGEMENT_TYPES },
      ],
      columns: [
        { label: "Engagement", render: (r) => `<span class="cell-main">${esc(r.title)}</span><span class="cell-sub">${esc(titleCase(r.type))}</span>` },
        { label: "Company", render: (r) => esc(r.company?.name || "—") },
        { label: "College", render: (r) => esc(r.college?.code || "—") },
        { label: "Students", align: "right", render: (r) => `<span class="num">${r.students_count}</span>` },
        { label: "Window", render: (r) => `<span class="cell-sub">${r.start_date ? esc(fmtDate(r.start_date)) : "—"} → ${r.end_date ? esc(fmtDate(r.end_date)) : "—"}</span>` },
        { label: "Status", render: (r) => statusBadge(r.status) },
      ],
      onRow: (id) => (canWrite() ? openEdit("engagement", id) : toast("Read-only role — engagement details are visible in the table.", "info")),
    },
  };

  /* ------------------------------------------------------------------ */
  /* Forms                                                              */
  /* ------------------------------------------------------------------ */
  const OWNER_FIELD = { name: "owner_id", label: "Relationship owner", type: "select", ref: "user" };

  async function exportEntity(kind) {
    const names = {
      company: "companies", college: "colleges", mou: "mous",
      event: "events", engagement: "engagements", enquiry: "enquiries", followup: "followups",
    };
    const name = names[kind];
    if (!name) return;
    const response = await fetch(`/api/export/${name}.csv`, {
      headers: { Authorization: `Bearer ${state.token}` },
    });
    if (!response.ok) {
      toast("Export failed. Check your permissions and retry.", "error");
      return;
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${name}-${dateInput(new Date())}.csv`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
    toast(`${titleCase(name)} exported.`, "success");
  }

  function companyFields() {
    return [
      { name: "name", label: "Company name", required: true, span: 2, placeholder: "e.g. Infosys" },
      { name: "industry", label: "Industry", required: true, placeholder: "e.g. IT Services" },
      { name: "hq_city", label: "Headquarter city", placeholder: "e.g. Bengaluru" },
      { name: "tier", label: "Relationship tier", type: "select", options: TIERS, default: "PROSPECT" },
      { name: "status", label: "Status", type: "select", options: COMPANY_STATUSES, default: "ACTIVE" },
      { name: "website", label: "Website", placeholder: "https://…" },
      { name: "size_band", label: "Company size", placeholder: "e.g. 5,000 employees" },
      { ...OWNER_FIELD },
      { name: "notes", label: "Relationship notes", type: "textarea", span: 2, placeholder: "Context, hiring focus, history…" },
    ];
  }

  function collegeFields() {
    return [
      { name: "name", label: "College name", required: true, span: 2 },
      { name: "code", label: "Short code", required: true, placeholder: "e.g. COEP" },
      { name: "type", label: "Institution type", type: "select", options: COLLEGE_TYPES, default: "PRIVATE" },
      { name: "city", label: "City", required: true },
      { name: "state", label: "State", required: true },
      { name: "accreditation", label: "Accreditation", placeholder: "e.g. NAAC A+" },
      { name: "student_count", label: "Student count", type: "number", default: 0 },
      { name: "placement_officer", label: "Placement officer" },
      { name: "po_email", label: "Placement email", type: "email" },
      { name: "po_phone", label: "Placement phone" },
      { name: "website", label: "Website", placeholder: "https://…" },
      { name: "notes", label: "Notes", type: "textarea", span: 2 },
    ];
  }

  function mouFields() {
    return [
      { name: "title", label: "MoU title", required: true, span: 2 },
      { name: "college_id", label: "College", type: "select", ref: "college", required: true },
      { name: "company_id", label: "Company", type: "select", ref: "company", required: true },
      { name: "status", label: "Status", type: "select", options: MOU_STATUSES, default: "ACTIVE" },
      { name: "signed_on", label: "Signed on", type: "date", default: plusDays(0) },
      { name: "valid_from", label: "Valid from", type: "date", default: plusDays(0) },
      { name: "valid_until", label: "Valid until", type: "date", default: plusDays(365) },
      { name: "document_url", label: "Document URL", span: 2, placeholder: "https://docs…" },
      { name: "scope", label: "Scope of collaboration", type: "textarea", span: 2, placeholder: "Internships, placements, research, faculty exchange…" },
    ];
  }

  function eventFields() {
    return [
      { name: "title", label: "Event title", required: true, span: 2 },
      { name: "type", label: "Type", type: "select", options: EVENT_TYPES, default: "WORKSHOP" },
      { name: "mode", label: "Mode", type: "select", options: EVENT_MODES, default: "OFFLINE" },
      { name: "college_id", label: "Host college", type: "select", ref: "college" },
      { name: "company_id", label: "Partner company", type: "select", ref: "company" },
      { name: "starts_at", label: "Starts at", type: "datetime", required: true, default: futureDateTime(7, 10) },
      { name: "ends_at", label: "Ends at", type: "datetime", default: futureDateTime(7, 13) },
      { name: "venue", label: "Venue / link" },
      { name: "capacity", label: "Seat capacity", type: "number", default: 100 },
      { name: "status", label: "Status", type: "select", options: EVENT_STATUSES, default: "PLANNED" },
      { name: "description", label: "Description", type: "textarea", span: 2 },
    ];
  }

  function engagementFields() {
    return [
      { name: "title", label: "Engagement title", required: true, span: 2 },
      { name: "college_id", label: "College", type: "select", ref: "college", required: true },
      { name: "company_id", label: "Company", type: "select", ref: "company", required: true },
      { name: "type", label: "Type", type: "select", options: ENGAGEMENT_TYPES, default: "INTERNSHIP" },
      { name: "status", label: "Status", type: "select", options: ENGAGEMENT_STATUSES, default: "ACTIVE" },
      { name: "students_count", label: "Students involved", type: "number", default: 0 },
      { name: "stipend_lpa", label: "Stipend / package (LPA)", type: "number", placeholder: "optional" },
      { name: "start_date", label: "Start date", type: "date", default: plusDays(0) },
      { name: "end_date", label: "End date", type: "date", default: plusDays(90) },
      { ...OWNER_FIELD },
      { name: "notes", label: "Notes", type: "textarea", span: 2 },
    ];
  }

  function enquiryFields() {
    return [
      { name: "subject", label: "Subject", required: true, span: 2 },
      { name: "college_id", label: "College", type: "select", ref: "college" },
      { name: "company_id", label: "Company", type: "select", ref: "company" },
      { name: "priority", label: "Priority", type: "select", options: PRIORITIES, default: "MEDIUM" },
      { name: "status", label: "Status", type: "select", options: ENQUIRY_STATUSES, default: "OPEN" },
      { name: "source", label: "Source", type: "select", options: ENQUIRY_SOURCES, default: "EMAIL" },
      { name: "owner_id", label: "Owner", type: "select", ref: "user" },
      { name: "due_date", label: "Due date", type: "date", default: plusDays(3) },
      { name: "description", label: "Description", type: "textarea", span: 2 },
    ];
  }

  function followupFields() {
    return [
      { name: "type", label: "Channel", type: "select", options: FOLLOWUP_TYPES, default: "CALL" },
      { name: "due_at", label: "Due at", type: "datetime", required: true, default: futureDateTime(1, 10) },
      { name: "company_id", label: "Company", type: "select", ref: "company" },
      { name: "college_id", label: "College", type: "select", ref: "college" },
      { name: "owner_id", label: "Owner", type: "select", ref: "user" },
      { name: "status", label: "Status", type: "select", options: FOLLOWUP_STATUSES, default: "PENDING" },
      { name: "notes", label: "Notes", type: "textarea", span: 2, placeholder: "What needs to happen?" },
    ];
  }

  function contactFields() {
    return [
      { name: "name", label: "Full name", required: true, span: 2 },
      { name: "designation", label: "Designation" },
      { name: "email", label: "Email", type: "email" },
      { name: "phone", label: "Phone" },
      { name: "linkedin", label: "LinkedIn" },
      { name: "is_primary", label: "Primary contact", type: "checkbox" },
    ];
  }

  function userFields(isCreate) {
    return [
      { name: "name", label: "Full name", required: true, span: 2 },
      { name: "email", label: "Work email", type: "email", required: isCreate, disabled: !isCreate },
      ...(isCreate ? [{ name: "password", label: "Temporary password", type: "password", required: true, placeholder: "Min 8 characters" }] : []),
      { name: "role", label: "Role", type: "select", options: USER_ROLES, default: "OFFICER" },
      { name: "title", label: "Job title", placeholder: "e.g. Campus Engagement Officer" },
      { name: "is_active", label: "Account active", type: "checkbox", default: true },
    ];
  }

  const FORM_CONFIG = {
    company: { label: "company", endpoint: "/api/companies", fields: companyFields, singular: "company" },
    college: { label: "college", endpoint: "/api/colleges", fields: collegeFields, singular: "college" },
    mou: { label: "MoU", endpoint: "/api/mous", fields: mouFields, singular: "MoU" },
    event: { label: "event", endpoint: "/api/events", fields: eventFields, singular: "event" },
    engagement: { label: "engagement", endpoint: "/api/engagements", fields: engagementFields, singular: "engagement" },
    enquiry: { label: "enquiry", endpoint: "/api/enquiries", fields: enquiryFields, singular: "enquiry" },
    followup: { label: "follow-up", endpoint: "/api/followups", fields: followupFields, singular: "follow-up" },
    contact: { label: "contact", endpoint: "/api/contacts", fields: contactFields, singular: "contact" },
    user: { label: "user", endpoint: "/api/users", fields: () => userFields(true), singular: "user" },
  };

  async function loadRef(ref) {
    if (state.refs[ref]) return state.refs[ref];
    const endpoint = ref === "company" ? "/api/companies" : ref === "college" ? "/api/colleges" : "/api/users";
    const data = await api(`${endpoint}?page_size=100&sort=name&order=asc`);
    state.refs[ref] = data.items.map((item) => ({
      value: item.id,
      label: ref === "user" ? `${item.name} · ${item.role}` : item.name,
    }));
    return state.refs[ref];
  }

  function optionList(field) {
    if (field.options) {
      return field.options.map((option) => (typeof option === "object" ? option : { value: option, label: titleCase(option) }));
    }
    return [];
  }

  function fieldControl(field, value, isCreate) {
    const name = field.name;
    const required = field.required ? "required" : "";
    const disabled = field.disabled ? "disabled" : "";
    const span = field.span === 2 ? "span-2" : "";
    const label = `<span>${esc(field.label)}${field.required ? ' <b class="req">*</b>' : ""}</span>`;
    const resolved = isCreate ? (value ?? field.default) : value;

    if (field.type === "checkbox") {
      const checked = isCreate ? (value ?? field.default) : value;
      return `<label class="field check ${span}"><input type="checkbox" name="${name}" ${checked ? "checked" : ""} ${disabled}><span>${esc(field.label)}</span></label>`;
    }
    if (field.type === "select") {
      let options = optionList(field);
      if (field.ref) {
        options = state.refs[field.ref] || [];
      }
      const current = resolved ?? "";
      return `<label class="field ${span}">${label}
        <select name="${name}" ${required} ${disabled}>
          <option value="">Select…</option>
          ${options.map((option) => `<option value="${esc(option.value)}" ${String(current) === String(option.value) ? "selected" : ""}>${esc(option.label)}</option>`).join("")}
        </select>
      </label>`;
    }
    if (field.type === "textarea") {
      return `<label class="field ${span}">${label}<textarea name="${name}" placeholder="${esc(field.placeholder || "")}" ${required} ${disabled}>${esc(resolved ?? "")}</textarea></label>`;
    }
    const type = field.type === "datetime" ? "datetime-local" : field.type || "text";
    const raw = field.type === "datetime"
      ? dateTimeInput(resolved)
      : field.type === "date"
        ? dateInput(resolved)
        : (resolved ?? "");
    return `<label class="field ${span}">${label}<input type="${type}" name="${name}" value="${esc(raw)}" placeholder="${esc(field.placeholder || "")}" ${required} ${disabled} ${field.type === "number" ? 'step="any"' : ""}></label>`;
  }

  function collectForm(form, fields) {
    const payload = {};
    fields.forEach((field) => {
      if (field.disabled) return;
      const element = form.elements[field.name];
      if (!element) return;
      if (field.type === "checkbox") { payload[field.name] = element.checked; return; }
      const raw = element.value;
      if (field.type === "number") {
        payload[field.name] = raw === "" ? (field.default !== undefined ? field.default : null) : Number(raw);
      } else if (field.type === "date") {
        payload[field.name] = raw || null;
      } else if (field.type === "datetime") {
        payload[field.name] = raw ? toUtcTimestamp(raw) : null;
      } else if (field.name.endsWith("_id")) {
        payload[field.name] = raw === "" ? null : Number(raw);
      } else {
        payload[field.name] = raw === "" ? null : raw;
      }
    });
    return payload;
  }

  async function openForm({ title, eyebrow = "Record", kind, fields, initial = {}, submitLabel = "Save changes", mode = "create", onSubmit }) {
    const form = $("#modal-form");
    const body = $("#modal-body");
    const errorBox = $("#modal-error");
    $("#modal-title").textContent = title;
    $("#modal-eyebrow").textContent = eyebrow;
    $("#modal-submit").textContent = submitLabel;
    errorBox.hidden = true;

    const refs = [...new Set(fields.filter((f) => f.ref).map((f) => f.ref))];
    body.innerHTML = `<div class="loading-rows"><div class="skeleton" style="width:100%"></div><div class="skeleton" style="width:100%"></div><div class="skeleton" style="width:80%"></div></div>`;
    $("#modal-backdrop").hidden = false;
    document.body.style.overflow = "hidden";
    try {
      await Promise.all(refs.map((ref) => loadRef(ref)));
    } catch (error) {
      body.innerHTML = `<div class="inline-alert">${icon("alert")}<span>${esc(error.message)}</span></div>`;
      return;
    }
    // A field may request a different input name (valid_form -> valid_from)
    const normalized = fields.map((field) => ({ ...field }));
    body.innerHTML = `<div class="form-grid">${normalized.map((field) => fieldControl(field, initial[field.name], mode === "create")).join("")}</div>`;

    const submitHandler = async (event) => {
      event.preventDefault();
      errorBox.hidden = true;
      const button = $("#modal-submit");
      button.disabled = true;
      const original = button.textContent;
      button.textContent = "Saving…";
      try {
        const payload = collectForm(form, normalized);
        if (payload.email && (kind === "user" || kind === "contact")) payload.email = String(payload.email).toLowerCase();
        await onSubmit(payload);
        if (kind === "company") delete state.refs.company;
        if (kind === "college") delete state.refs.college;
        if (kind === "user") delete state.refs.user;
        closeModal();
        toast("Saved successfully.", "success");
        await refreshAfterMutation();
      } catch (error) {
        errorBox.textContent = error.message;
        errorBox.hidden = false;
      } finally {
        button.disabled = false;
        button.textContent = original;
      }
    };
    form.onsubmit = submitHandler;
  }

  async function openCreate(kind) {
    const config = FORM_CONFIG[kind];
    if (!config) return;
    // Entity-specific create flows
    if (kind === "event") {
      await openForm({
        title: "Schedule an event", eyebrow: "New event", kind,
        fields: config.fields(), initial: {},
        submitLabel: "Create event",
        onSubmit: (payload) => api(config.endpoint, { method: "POST", body: payload }),
      });
      return;
    }
    if (kind === "user") {
      await openForm({
        title: "Invite a team member", eyebrow: "New user", kind,
        fields: config.fields(), initial: {},
        submitLabel: "Create user",
        onSubmit: (payload) => api(config.endpoint, { method: "POST", body: payload }),
      });
      return;
    }
    await openForm({
      title: `New ${config.label}`, eyebrow: `New ${config.singular}`, kind,
      fields: config.fields(), initial: {},
      submitLabel: `Create ${config.singular}`,
      onSubmit: (payload) => api(config.endpoint, { method: "POST", body: payload }),
    });
  }

  async function openEdit(kind, id) {
    const config = FORM_CONFIG[kind];
    if (!config) return;
    let record;
    try {
      if (kind === "mou" || kind === "engagement" || kind === "enquiry" || kind === "followup" || kind === "user" || kind === "contact") {
        record = await api(`${config.endpoint}/${id}`);
      } else if (kind === "event") {
        record = (await api(`/api/events/${id}`)).event;
      } else if (kind === "company") {
        record = (await api(`/api/companies/${id}`)).company;
      } else if (kind === "college") {
        record = (await api(`/api/colleges/${id}`)).college;
      }
    } catch (error) {
      toast(error.message, "error");
      return;
    }
    const fields = kind === "user" ? userFields(false) : config.fields();
    await openForm({
      title: `Edit ${config.label}`,
      eyebrow: `#${id} · ${KIND_LABEL[kind] || ""}`,
      kind, fields, initial: record, mode: "edit",
      submitLabel: "Save changes",
      onSubmit: async (payload) => {
        if (kind === "event" && payload.ends_at && payload.starts_at && new Date(payload.ends_at) < new Date(payload.starts_at)) {
          throw new Error("End time must be after start time.");
        }
        await api(`${config.endpoint}/${id}`, { method: "PATCH", body: payload });
      },
    });
  }

  async function deleteEntity(kind, id) {
    const config = FORM_CONFIG[kind];
    if (!config) return;
    if (!window.confirm(`Delete this ${config.label}? The action will be written to the audit trail.`)) return;
    try {
      await api(`${config.endpoint}/${id}`, { method: "DELETE" });
      toast(`${titleCase(config.label)} deleted.`, "success");
      if (state.drawer) closeDrawer();
      await refreshAfterMutation();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  async function refreshAfterMutation() {
    if (state.listReload) {
      try { await state.listReload(); } catch (_) { /* handled in loader */ }
    }
    if (state.drawer) {
      const { kind, id } = state.drawer;
      if (kind === "company") await openCompany(id, true);
      else if (kind === "college") await openCollege(id, true);
      else if (kind === "event") await openEvent(id, true);
      else if (kind === "mou") await openRenewalBrief(id, true);
    } else if (state.route === "dashboard" || state.route === "insights") {
      await renderRoute();
    } else if (state.route === "team") {
      await renderTeam();
    }
    refreshNotifications();
  }

  /* ------------------------------------------------------------------ */
  /* Drawers                                                            */
  /* ------------------------------------------------------------------ */
  function showDrawer(headHtml, bodyHtml) {
    $("#drawer-head").innerHTML = headHtml;
    $("#drawer-body").innerHTML = bodyHtml;
    $("#drawer-backdrop").hidden = false;
    $("#drawer").hidden = false;
    document.body.style.overflow = "hidden";
  }

  function closeDrawer() {
    $("#drawer").hidden = true;
    $("#drawer-backdrop").hidden = true;
    state.drawer = null;
    if ($("#modal-backdrop").hidden) document.body.style.overflow = "";
  }

  $("#drawer-backdrop").addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (!$("#palette-backdrop").hidden) closePalette();
      else if (!$("#modal-backdrop").hidden) closeModal();
      else if (!$("#drawer").hidden) closeDrawer();
      else if (!$("#notif-panel").hidden) $("#notif-panel").hidden = true;
      else $("#sidebar").classList.remove("open");
    }
  });

  async function openCompany(id, silent = false) {
    if (!silent) {
      showDrawer(`<div class="drawer-head"><div class="skeleton" style="width:40%;height:20px"></div></div>`, `<div class="loading-rows"><div class="skeleton" style="width:90%"></div><div class="skeleton" style="width:70%"></div><div class="skeleton" style="width:80%"></div></div>`);
    }
    try {
      const detail = await api(`/api/companies/${id}`);
      state.drawer = { kind: "company", id };
      renderCompanyDrawer(detail, silent ? drawerActiveTab : "overview");
    } catch (error) {
      toast(error.message, "error");
      closeDrawer();
    }
  }

  let drawerActiveTab = "overview";

  function renderCompanyDrawer(detail, tab = "overview") {
    drawerActiveTab = tab;
    const c = detail.company;
    const h = detail.health;
    const head = `
      <div class="drawer-head">
        <button class="icon-btn drawer-close" data-close-drawer aria-label="Close">${icon("x")}</button>
        <div class="drawer-eyebrow">
          ${badge(c.tier, statusTone(c.tier))} ${statusBadge(c.status)}
          ${c.owner ? `<span class="chip">Owner · ${esc(c.owner.name)}</span>` : ""}
        </div>
        <div class="drawer-head-main">
          <div class="avatar" style="width:48px;height:48px;border-radius:14px;font-size:16px">${esc(initials(c.name))}</div>
          <div style="flex:1;min-width:0">
            <h2 class="drawer-title">${esc(c.name)}</h2>
            <p class="drawer-sub">${esc(c.industry)}${c.hq_city ? ` · ${esc(c.hq_city)}` : ""} · ${esc(c.website || "No website")}</p>
          </div>
          ${healthRing(h.score, h.grade, "lg")}
        </div>
        <div class="tabbar">
          ${[["overview", "Overview"], ["contacts", `Contacts (${detail.contacts.length})`], ["mous", `MoUs (${detail.mous.length})`], ["engagements", `Engagements (${detail.engagements.length})`], ["enquiries", `Enquiries (${detail.enquiries.length})`], ["timeline", "Timeline"]].map(([key, label]) => `<button class="tab ${tab === key ? "active" : ""}" data-ctab="${key}">${esc(label)}</button>`).join("")}
        </div>
      </div>`;
    showDrawer(head, companyTabBody(detail, tab));
    $$("[data-ctab]").forEach((button) => button.addEventListener("click", () => renderCompanyDrawer(detail, button.dataset.ctab)));
    bindDrawerClose();
    bindDrawerEdit("company", c.id);
  }

  function companyTabBody(detail, tab) {
    const c = detail.company;
    const h = detail.health;
    if (tab === "overview") {
      return `
        <div class="drawer-section">
          <div class="next-action">${icon("sparkles")}<div><strong>Next best action</strong><p>${esc(h.next_action)}</p></div></div>
        </div>
        <div class="drawer-section">
          <div class="stat-strip">
            <div class="stat-box"><strong>${detail.contacts.length}</strong><small>Contacts</small></div>
            <div class="stat-box"><strong>${h.active_mous}</strong><small>Active MoUs</small></div>
            <div class="stat-box"><strong>${detail.engagements.length}</strong><small>Engagements</small></div>
            <div class="stat-box"><strong>${h.open_enquiries}</strong><small>Open enquiries</small></div>
          </div>
        </div>
        <div class="drawer-section">
          <div class="drawer-section-head"><h3>Relationship</h3><span class="spacer"></span>${healthTag(h.score, h.grade)}</div>
          <div class="kv-grid">
            <div class="kv"><span>Owner</span><strong>${esc(c.owner?.name || "Unassigned")}</strong></div>
            <div class="kv"><span>Headquarters</span><strong>${esc(c.hq_city || "—")}</strong></div>
            <div class="kv"><span>Company size</span><strong>${esc(c.size_band || "—")}</strong></div>
            <div class="kv"><span>Last touch</span><strong>${h.last_touch ? `${esc(timeAgo(h.last_touch))} <span class="muted">(${esc(fmtDate(h.last_touch))})</span>` : "No touchpoint"}</strong></div>
            <div class="kv"><span>Website</span><strong>${websiteLink(c.website)}</strong></div>
            <div class="kv"><span>Created</span><strong>${esc(fmtDate(c.created_at))}</strong></div>
          </div>
        </div>
        <div class="drawer-section">
          <div class="drawer-section-head"><h3>Health signals</h3></div>
          <div class="factor-list">${h.factors.map((f) => `<span class="factor">${esc(f)}</span>`).join("") || '<span class="muted small">No signals yet.</span>'}</div>
        </div>
        <div class="drawer-section">
          <div class="drawer-section-head"><h3>Notes</h3></div>
          <p class="muted" style="font-size:12.4px">${esc(c.notes || "No notes recorded for this partner yet.")}</p>
        </div>
        ${detail.enquiries.length ? `<div class="drawer-section">
          <div class="drawer-section-head"><h3>Latest enquiries</h3><span class="spacer"></span><button class="link" data-action="new" data-kind="enquiry">Raise enquiry</button></div>
          <div class="list">${detail.enquiries.slice(0, 4).map((enquiry) => `
            <div class="list-row">
              <div class="list-icon">${icon("inbox")}</div>
              <div class="list-main"><strong>${esc(enquiry.subject)}</strong><small>${esc(titleCase(enquiry.priority))} · ${esc(titleCase(enquiry.status))}</small></div>
              <div class="list-meta">${enquiry.due_date ? esc(dueLabel(enquiry.due_date)) : ""}</div>
            </div>`).join("")}</div>
        </div>` : ""}`;
    }
    if (tab === "contacts") {
      return `<div class="drawer-section">
        <div class="drawer-section-head"><h3>Corporate contacts</h3><span class="spacer"></span>${canWrite() ? `<button class="btn sm" data-action="add-contact" data-company-id="${c.id}">${icon("plus")} Add contact</button>` : ""}</div>
        ${detail.contacts.length ? detail.contacts.map((contact) => `
          <div class="contact-card">
            <div class="avatar">${esc(initials(contact.name))}</div>
            <div class="cc-main">
              <strong>${esc(contact.name)} ${contact.is_primary ? '<span class="badge b-teal">Primary</span>' : ""}</strong>
              <small>${esc(contact.designation || "Contact")}</small>
              <small>${contact.email ? `<a href="mailto:${esc(contact.email)}" style="color:#aab5ff;text-decoration:none">${esc(contact.email)}</a>` : ""}${contact.phone ? ` · ${esc(contact.phone)}` : ""}</small>
            </div>
            <div class="cc-links">
              ${safeHttpUrl(contact.linkedin) ? `<a href="${esc(safeHttpUrl(contact.linkedin))}" target="_blank" rel="noopener noreferrer" title="LinkedIn">${icon("globe")}</a>` : ""}
              ${canWrite() ? `<button class="icon-btn sm" data-action="edit-contact" data-id="${contact.id}" title="Edit">${icon("file")}</button>` : ""}
              ${canManage() ? `<button class="icon-btn sm" data-action="delete-contact" data-id="${contact.id}" title="Delete">${icon("x")}</button>` : ""}
            </div>
          </div>`).join("") : emptyState("No contacts yet", "Add the first corporate contact for this partner.")}
      </div>`;
    }
    if (tab === "mous") {
      return `<div class="drawer-section">
        <div class="drawer-section-head"><h3>Agreements</h3><span class="spacer"></span><button class="link" data-action="new" data-kind="mou">New MoU</button></div>
        ${detail.mous.length ? `<table class="mini-table"><thead><tr><th>Title</th><th>College</th><th>Validity</th><th>Status</th></tr></thead><tbody>
          ${detail.mous.map((mou) => `<tr><td>${esc(mou.title)}</td><td>${esc(mou.college?.code || "—")}</td><td>${esc(fmtDate(mou.valid_from))} → ${esc(fmtDate(mou.valid_until))}</td><td>${statusBadge(mou.status)}</td></tr>`).join("")}
        </tbody></table>` : emptyState("No MoUs", "Formalise the partnership with an MoU.")}
      </div>`;
    }
    if (tab === "engagements") {
      return `<div class="drawer-section">
        <div class="drawer-section-head"><h3>Student engagements</h3><span class="spacer"></span><button class="link" data-action="new" data-kind="engagement">Log engagement</button></div>
        ${detail.engagements.length ? `<table class="mini-table"><thead><tr><th>Engagement</th><th>College</th><th>Students</th><th>Status</th></tr></thead><tbody>
          ${detail.engagements.map((e) => `<tr><td>${esc(e.title)}<span class="cell-sub">${esc(titleCase(e.type))}</span></td><td>${esc(e.college?.code || "—")}</td><td>${e.students_count}</td><td>${statusBadge(e.status)}</td></tr>`).join("")}
        </tbody></table>` : emptyState("No engagements yet", "Log internships, placements or projects.")}
      </div>`;
    }
    if (tab === "enquiries") {
      return `<div class="drawer-section">
        <div class="drawer-section-head"><h3>Enquiries</h3><span class="spacer"></span><button class="link" data-action="new" data-kind="enquiry">Raise enquiry</button></div>
        ${detail.enquiries.length ? `<div class="list">${detail.enquiries.map((enquiry) => `
          <div class="list-row clickable" data-action="edit" data-kind="enquiry" data-id="${enquiry.id}">
            <div class="list-icon">${icon("inbox")}</div>
            <div class="list-main"><strong>${esc(enquiry.subject)}</strong><small>${esc(titleCase(enquiry.priority))} · ${esc(enquiry.owner?.name || "Unassigned")} · ${plural(enquiry.followup_count, "follow-up")}</small></div>
            <div class="list-meta">${statusBadge(enquiry.status)}</div>
          </div>`).join("")}</div>` : emptyState("No enquiries", "Capture inbound requests here.")}
      </div>`;
    }
    return `<div class="drawer-section">
      <div class="drawer-section-head"><h3>Relationship timeline</h3></div>
      ${detail.timeline.length ? `<div class="timeline">${detail.timeline.map((item) => `
        <div class="timeline-item kind-${esc(item.kind)}">
          <strong>${esc(item.title)}</strong>
          <small>${esc(item.detail || "")}</small>
          <time>${esc(fmtDateTime(item.at))}</time>
        </div>`).join("")}</div>` : emptyState("No activity yet", "Interactions will appear here.")}
    </div>`;
  }

  async function openCollege(id, silent = false) {
    if (!silent) showDrawer(`<div class="drawer-head"><div class="skeleton" style="width:40%;height:20px"></div></div>`, `<div class="loading-rows"><div class="skeleton" style="width:90%"></div><div class="skeleton" style="width:70%"></div></div>`);
    try {
      const detail = await api(`/api/colleges/${id}`);
      state.drawer = { kind: "college", id };
      renderCollegeDrawer(detail, silent ? drawerActiveTab : "overview");
    } catch (error) {
      toast(error.message, "error");
      closeDrawer();
    }
  }

  function renderCollegeDrawer(detail, tab = "overview") {
    drawerActiveTab = tab;
    const c = detail.college;
    const head = `
      <div class="drawer-head">
        <button class="icon-btn drawer-close" data-close-drawer aria-label="Close">${icon("x")}</button>
        <div class="drawer-eyebrow">${badge(c.type, "slate")} ${c.accreditation ? `<span class="chip">${esc(c.accreditation)}</span>` : ""} <span class="chip">${esc(c.code)}</span></div>
        <div class="drawer-head-main">
          <div class="avatar" style="width:48px;height:48px;border-radius:14px;font-size:16px">${esc(initials(c.code))}</div>
          <div style="flex:1;min-width:0">
            <h2 class="drawer-title">${esc(c.name)}</h2>
            <p class="drawer-sub">${esc(c.city)}, ${esc(c.state)} · ${Number(c.student_count).toLocaleString("en-IN")} students</p>
          </div>
          <div style="text-align:right"><strong style="font-size:22px;letter-spacing:-.03em">${c.active_mou_count}</strong><div class="muted small">active MoUs</div></div>
        </div>
        <div class="tabbar">
          ${[["overview", "Overview"], ["mous", `MoUs (${detail.mous.length})`], ["engagements", `Engagements (${detail.engagements.length})`], ["events", `Events (${detail.events.length})`], ["enquiries", `Enquiries (${detail.enquiries.length})`], ["timeline", "Timeline"]].map(([key, label]) => `<button class="tab ${tab === key ? "active" : ""}" data-ctab="${key}">${esc(label)}</button>`).join("")}
        </div>
      </div>`;
    showDrawer(head, collegeTabBody(detail, tab));
    $$("[data-ctab]").forEach((button) => button.addEventListener("click", () => renderCollegeDrawer(detail, button.dataset.ctab)));
    bindDrawerClose();
    bindDrawerEdit("college", c.id);
  }

  function collegeTabBody(detail, tab) {
    const c = detail.college;
    if (tab === "overview") {
      return `
        <div class="drawer-section"><div class="stat-strip">
          <div class="stat-box"><strong>${c.active_mou_count}</strong><small>Active MoUs</small></div>
          <div class="stat-box"><strong>${detail.engagements.length}</strong><small>Engagements</small></div>
          <div class="stat-box"><strong>${detail.events.length}</strong><small>Events</small></div>
          <div class="stat-box"><strong>${c.open_enquiry_count}</strong><small>Open enquiries</small></div>
        </div></div>
        <div class="drawer-section">
          <div class="drawer-section-head"><h3>Institution</h3></div>
          <div class="kv-grid">
            <div class="kv"><span>Institution code</span><strong>${esc(c.code)}</strong></div>
            <div class="kv"><span>Type</span><strong>${esc(titleCase(c.type))}</strong></div>
            <div class="kv"><span>Accreditation</span><strong>${esc(c.accreditation || "—")}</strong></div>
            <div class="kv"><span>Students</span><strong>${Number(c.student_count).toLocaleString("en-IN")}</strong></div>
            <div class="kv"><span>Website</span><strong>${websiteLink(c.website)}</strong></div>
            <div class="kv"><span>Placement officer</span><strong>${esc(c.placement_officer || "—")}</strong></div>
            <div class="kv"><span>Email</span><strong>${c.po_email ? `<a href="mailto:${esc(c.po_email)}">${esc(c.po_email)}</a>` : "—"}</strong></div>
            <div class="kv"><span>Phone</span><strong>${esc(c.po_phone || "—")}</strong></div>
          </div>
        </div>
        <div class="drawer-section">
          <div class="drawer-section-head"><h3>Notes</h3></div>
          <p class="muted" style="font-size:12.4px">${esc(c.notes || "No notes recorded.")}</p>
        </div>`;
    }
    if (tab === "mous") {
      return `<div class="drawer-section"><div class="drawer-section-head"><h3>MoUs</h3><span class="spacer"></span><button class="link" data-action="new" data-kind="mou">New MoU</button></div>
        ${detail.mous.length ? `<table class="mini-table"><thead><tr><th>Partner</th><th>Title</th><th>Validity</th><th>Status</th></tr></thead><tbody>
          ${detail.mous.map((mou) => `<tr><td>${esc(mou.company?.name || "—")}</td><td>${esc(mou.title)}</td><td>${esc(fmtDate(mou.valid_until))}</td><td>${statusBadge(mou.status)}</td></tr>`).join("")}</tbody></table>` : emptyState("No MoUs", "This campus has no formal agreements yet.")}</div>`;
    }
    if (tab === "engagements") {
      return `<div class="drawer-section"><div class="drawer-section-head"><h3>Engagements</h3><span class="spacer"></span><button class="link" data-action="new" data-kind="engagement">Log engagement</button></div>
        ${detail.engagements.length ? `<table class="mini-table"><thead><tr><th>Engagement</th><th>Company</th><th>Students</th><th>Status</th></tr></thead><tbody>
          ${detail.engagements.map((e) => `<tr><td>${esc(e.title)}<span class="cell-sub">${esc(titleCase(e.type))}</span></td><td>${esc(e.company?.name || "—")}</td><td>${e.students_count}</td><td>${statusBadge(e.status)}</td></tr>`).join("")}</tbody></table>` : emptyState("No engagements", "No student engagements recorded yet.")}</div>`;
    }
    if (tab === "events") {
      return `<div class="drawer-section"><div class="drawer-section-head"><h3>Events</h3><span class="spacer"></span><button class="link" data-action="new" data-kind="event">Schedule event</button></div>
        ${detail.events.length ? `<div class="list">${detail.events.map((e) => `<div class="list-row"><div class="list-icon">${icon("calendar")}</div><div class="list-main"><strong>${esc(e.title)}</strong><small>${esc(fmtDay(e.starts_at))} · ${esc(e.company?.name || "—")}</small></div><div class="list-meta">${statusBadge(e.status)}</div></div>`).join("")}</div>` : emptyState("No events", "Schedule a workshop or campus drive.")}</div>`;
    }
    if (tab === "enquiries") {
      return `<div class="drawer-section"><div class="drawer-section-head"><h3>Enquiries</h3><span class="spacer"></span><button class="link" data-action="new" data-kind="enquiry">Raise enquiry</button></div>
        ${detail.enquiries.length ? `<div class="list">${detail.enquiries.map((enquiry) => `<div class="list-row clickable" data-action="edit" data-kind="enquiry" data-id="${enquiry.id}"><div class="list-icon">${icon("inbox")}</div><div class="list-main"><strong>${esc(enquiry.subject)}</strong><small>${esc(titleCase(enquiry.priority))} · ${esc(enquiry.company?.name || "—")}</small></div><div class="list-meta">${statusBadge(enquiry.status)}</div></div>`).join("")}</div>` : emptyState("No enquiries", "No inbound enquiries for this campus.")}</div>`;
    }
    return `<div class="drawer-section"><div class="drawer-section-head"><h3>Timeline</h3></div>
      ${detail.timeline.length ? `<div class="timeline">${detail.timeline.map((item) => `<div class="timeline-item kind-${esc(item.kind)}"><strong>${esc(item.title)}</strong><small>${esc(item.detail || "")}</small><time>${esc(fmtDateTime(item.at))}</time></div>`).join("")}</div>` : emptyState("No activity yet", "Interactions will appear here.")}</div>`;
  }

  function bindDrawerClose() {
    $$("[data-close-drawer]").forEach((button) => button.addEventListener("click", closeDrawer));
  }

  function bindDrawerEdit(kind, id) {
    if (!canWrite()) return;
    const head = $("#drawer-head");
    if (head.querySelector(".drawer-edit")) return;
    const button = document.createElement("button");
    button.className = "btn sm drawer-edit";
    button.style.cssText = "position:absolute;right:64px;top:18px";
    button.innerHTML = `${icon("file")} Edit`;
    button.addEventListener("click", () => openEdit(kind, id));
    head.appendChild(button);
  }

  /* ------------------------------------------------------------------ */
  /* Event drawer + registrations                                       */
  /* ------------------------------------------------------------------ */
  async function openEvent(id, silent = false) {
    if (!silent) {
      showDrawer(`<div class="drawer-head"><div class="skeleton" style="width:45%;height:20px"></div></div>`, `<div class="loading-rows"><div class="skeleton" style="width:90%"></div><div class="skeleton" style="width:70%"></div></div>`);
    }
    try {
      const [detail] = await Promise.all([api(`/api/events/${id}`), loadRef("college")]);
      state.drawer = { kind: "event", id };
      renderEventDrawer(detail);
    } catch (error) {
      toast(error.message, "error");
      closeDrawer();
    }
  }

  function collegeName(collegeId) {
    const match = (state.refs.college || []).find((option) => Number(option.value) === Number(collegeId));
    return match ? match.label : (collegeId ? `College #${collegeId}` : "—");
  }

  function renderEventDrawer(detail) {
    const e = detail.event;
    const fill = e.capacity ? Math.min(100, Math.round((detail.registrations.length / e.capacity) * 100)) : 0;
    const head = `
      <div class="drawer-head">
        <button class="icon-btn drawer-close" data-close-drawer aria-label="Close">${icon("x")}</button>
        <div class="drawer-eyebrow">${badge(titleCase(e.type), "indigo")} ${badge(titleCase(e.mode), "slate")} ${statusBadge(e.status)}</div>
        <div class="drawer-head-main">
          <div class="avatar" style="width:48px;height:48px;border-radius:14px">${icon("calendar", "icon")}</div>
          <div style="flex:1;min-width:0">
            <h2 class="drawer-title">${esc(e.title)}</h2>
            <p class="drawer-sub">${esc(fmtDay(e.starts_at))} · ${esc(fmtDateTime(e.starts_at).split(", ").slice(-1)[0] || "")} · ${esc(e.venue || titleCase(e.mode))}</p>
          </div>
        </div>
      </div>`;
    const body = `
      <div class="drawer-section"><div class="stat-strip">
        <div class="stat-box"><strong>${detail.registrations.length}</strong><small>Registered</small></div>
        <div class="stat-box"><strong>${e.capacity || "∞"}</strong><small>Capacity</small></div>
        <div class="stat-box"><strong>${fill}%</strong><small>Filled</small></div>
        <div class="stat-box"><strong>${detail.registrations.filter((r) => r.status === "ATTENDED").length}</strong><small>Attended</small></div>
      </div>
      ${e.capacity ? `<div class="progress" style="margin-top:12px"><i style="width:${fill}%"></i></div>` : ""}
      </div>
      <div class="drawer-section">
        <div class="drawer-section-head"><h3>Event details</h3></div>
        <div class="kv-grid">
          <div class="kv"><span>Partner company</span><strong>${esc(e.company?.name || "—")}</strong></div>
          <div class="kv"><span>Host college</span><strong>${esc(e.college?.name || "—")}</strong></div>
          <div class="kv"><span>Starts</span><strong>${esc(fmtDateTime(e.starts_at))}</strong></div>
          <div class="kv"><span>Ends</span><strong>${e.ends_at ? esc(fmtDateTime(e.ends_at)) : "—"}</strong></div>
          <div class="kv"><span>Mode</span><strong>${esc(titleCase(e.mode))}</strong></div>
          <div class="kv"><span>Venue</span><strong>${esc(e.venue || "—")}</strong></div>
        </div>
        <p class="muted" style="font-size:12.4px;margin-top:12px">${esc(e.description || "No description.")}</p>
      </div>
      <div class="drawer-section">
        <div class="drawer-section-head"><h3>Registrations</h3><span class="spacer"></span>
          ${canWrite() ? `<button class="btn sm" data-action="add-registration" data-id="${e.id}">${icon("plus")} Register student</button>` : ""}
        </div>
        ${detail.registrations.length ? `<table class="mini-table"><thead><tr><th>Student</th><th>College</th><th>Status</th><th></th></tr></thead><tbody>
          ${detail.registrations.map((registration) => `<tr>
            <td>${esc(registration.student_name)}<span class="cell-sub">${esc(registration.student_email)}</span></td>
            <td>${esc(collegeName(registration.college_id))}</td>
            <td>${statusBadge(registration.status)}</td>
            <td>${canWrite() ? `<button class="icon-btn sm" data-action="delete-registration" data-event-id="${e.id}" data-id="${registration.id}" title="Remove">${icon("x")}</button>` : ""}</td>
          </tr>`).join("")}</tbody></table>` : emptyState("No registrations yet", "Register students as the campaign picks up.")}
      </div>`;
    showDrawer(head, body);
    bindDrawerClose();
    bindDrawerEdit("event", e.id);
  }

  async function openRegistrationForm(eventId) {
    await openForm({
      title: "Register a student", eyebrow: "Event registration", kind: "registration",
      fields: [
        { name: "student_name", label: "Student name", required: true, span: 2 },
        { name: "student_email", label: "Student email", type: "email", required: true },
        { name: "college_id", label: "College", type: "select", ref: "college" },
        { name: "status", label: "Status", type: "select", options: ["REGISTERED", "WAITLISTED", "ATTENDED"], default: "REGISTERED" },
      ],
      submitLabel: "Register student",
      onSubmit: (payload) => api(`/api/events/${eventId}/registrations`, { method: "POST", body: payload }),
    });
  }

  async function deleteRegistration(eventId, registrationId) {
    if (!window.confirm("Remove this registration?")) return;
    try {
      await api(`/api/events/${eventId}/registrations/${registrationId}`, { method: "DELETE" });
      toast("Registration removed.", "success");
      await refreshAfterMutation();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  async function openContactForm(companyId) {
    await openForm({
      title: "Add a contact", eyebrow: "Corporate contact", kind: "contact",
      fields: contactFields(), initial: { is_primary: false },
      submitLabel: "Add contact",
      onSubmit: (payload) => api("/api/contacts", { method: "POST", body: { ...payload, company_id: Number(companyId) } }),
    });
  }

  /* ------------------------------------------------------------------ */
  /* Strategy Studio + renewal brief                                    */
  /* ------------------------------------------------------------------ */
  const DEFAULT_LEVERS = {
    add_mou: false,
    add_engagements: 0,
    host_event: false,
    reconnect: false,
    resolve_enquiries: false,
  };

  function effortTone(effort) {
    return effort === "low" ? "green" : effort === "medium" ? "amber" : "rose";
  }

  function leversMarkup(levers) {
    const rows = [
      ["resolve_enquiries", "Resolve open enquiries", "Removes priority and volume penalties", "inbox", "low"],
      ["reconnect", "Reconnect with the primary contact", "Resets the recency component", "phone", "low"],
      ["host_event", "Host a joint campus event", "Adds the event bonus and a fresh touchpoint", "calendar", "medium"],
      ["add_mou", "Formalise a new MoU", "Adds formal coverage and protects continuity", "file", "high"],
    ];
    return `${rows.map(([key, title, hint, iconName, effort]) => `
      <label class="lever ${levers[key] ? "on" : ""}">
        <input type="checkbox" data-lever="${key}" ${levers[key] ? "checked" : ""}>
        <span class="lever-icon">${icon(iconName)}</span>
        <span class="lever-copy"><strong>${esc(title)}</strong><small>${esc(hint)}</small></span>
        <span class="badge b-${effortTone(effort)}">${esc(effort)}</span>
      </label>`).join("")}
      <div class="lever ${levers.add_engagements ? "on" : ""}">
        <span class="lever-icon">${icon("briefcase")}</span>
        <span class="lever-copy"><strong>Add student engagements</strong><small>Internships, placements or projects inside the 180-day window</small></span>
        <span class="eng-stepper">
          ${[0, 1, 2, 3, 4].map((count) => `<button type="button" class="${levers.add_engagements === count ? "active" : ""}" data-eng-count="${count}">${count}</button>`).join("")}
        </span>
      </div>`;
  }

  function scoreCompare(result) {
    const before = result.baseline;
    const after = result.projected;
    const changed = before.grade !== after.grade;
    return `<div class="score-compare">
      <div class="score-side">
        <span class="score-caption">Today</span>
        ${healthRing(before.score, before.grade)}
        ${badge(before.grade.replace("_", " "), healthTone(before.grade))}
      </div>
      <div class="score-arrow">${icon("chevron")}</div>
      <div class="score-side projected">
        <span class="score-caption">Projected</span>
        ${healthRing(after.score, after.grade, "lg")}
        ${badge(after.grade.replace("_", " "), healthTone(after.grade))}
      </div>
      <div class="score-delta ${result.delta > 0 ? "up" : "flat"}">
        <strong>${result.delta > 0 ? `+${result.delta}` : "0"}</strong>
        <span>points</span>
        ${changed ? `<small>${esc(before.grade.replace("_", " "))} → ${esc(after.grade.replace("_", " "))}</small>` : ""}
      </div>
    </div>`;
  }

  function simulationHtml(result) {
    const steps = result.steps;
    const maxPoints = Math.max(1, ...steps.map((step) => step.points));
    const coverageTone = result.data_coverage === "high" ? "green" : result.data_coverage === "medium" ? "amber" : "rose";
    return `
      <div class="sim-result-head">
        <div><p class="eyebrow">Projection</p><h2>${esc(result.company_name)}</h2></div>
        ${badge(`${result.data_coverage} data coverage`, coverageTone)}
      </div>
      ${scoreCompare(result)}
      <div class="next-action" style="margin:14px 0 18px">${icon("sparkles")}<div><strong>Projected next best action</strong><p>${esc(result.projected.next_action)}</p></div></div>
      <div class="sim-section">
        <div class="sim-section-head"><h3>Marginal impact</h3><span class="muted">${result.steps.length ? "Measured in applied order" : "Select a lever"}</span></div>
        ${steps.length ? `<div class="impact-list">${steps.map((step) => `
          <div class="impact-row">
            <div class="impact-top">
              <strong>${esc(step.label)}</strong>
              <span class="badge b-${effortTone(step.effort)}">${esc(step.effort)} effort</span>
              <span class="impact-points ${step.points > 0 ? "up" : ""}">${step.points > 0 ? `+${step.points}` : "0"}</span>
            </div>
            <div class="impact-track"><i style="width:${Math.max(step.points > 0 ? 4 : 0, (step.points / maxPoints) * 100)}%"></i></div>
            <p>${esc(step.rationale)}</p>
          </div>`).join("")}</div>` : `<div class="empty-state" style="padding:26px 10px"><p>Turn on a lever to see its impact on this relationship.</p></div>`}
      </div>
      <div class="sim-columns">
        <div class="sim-section">
          <div class="sim-section-head"><h3>Recommended sequence</h3></div>
          ${result.recommended_plan.length ? `<ol class="plan-list">${result.recommended_plan.map((step) => `
            <li><span class="plan-points">+${step.points}</span><div><strong>${esc(step.label)}</strong><small>${esc(step.rationale)}</small></div></li>`).join("")}</ol>` : `<p class="muted small">No positive-impact moves remain at this score. Focus on maintaining cadence.</p>`}
        </div>
        <div class="sim-section">
          <div class="sim-section-head"><h3>Risks to manage</h3></div>
          <div class="risk-list">${result.risks.map((risk) => `<span class="risk-chip">${icon("alert")} ${esc(risk)}</span>`).join("")}</div>
          <div class="sim-section-head" style="margin-top:16px"><h3>Score factors</h3></div>
          <div class="factor-list">
            ${result.factors_added.map((factor) => `<span class="factor good">+ ${esc(factor)}</span>`).join("")}
            ${result.factors_removed.map((factor) => `<span class="factor bad">− ${esc(factor)}</span>`).join("")}
            ${!result.factors_added.length && !result.factors_removed.length ? '<span class="muted small">No factor changes at this selection.</span>' : ""}
          </div>
        </div>
      </div>
      <details class="assumptions"><summary>Scoring assumptions & data coverage</summary>
        <ul>${result.assumptions.map((assumption) => `<li>${esc(assumption)}</li>`).join("")}</ul>
      </details>
      <div class="sim-actions">
        <button class="btn btn-primary" data-action="download-plan">${icon("download")} Download action plan</button>
        <button class="btn ghost" data-action="open-company" data-id="${result.company_id}">${icon("building")} Open company</button>
        <span class="spacer"></span>
        <span class="muted small">Headroom: ${100 - result.projected.score} pts</span>
      </div>`;
  }

  async function renderStrategy() {
    const [companiesData, health, playbooks] = await Promise.all([
      api("/api/companies?page_size=100&sort=name&order=asc"),
      api("/api/relationships/health?limit=200&order=asc").catch(() => []),
      api("/api/strategy/playbooks"),
    ]);
    const companies = companiesData.items;
    if (!companies.length) {
      $("#view").innerHTML = `<div class="card pad">${emptyState("No companies yet", "Add a corporate partner before running scenarios.")}</div>`;
      return;
    }
    if (!state.strategy) state.strategy = { companyId: null, levers: { ...DEFAULT_LEVERS }, simulation: null, playbooks, seq: 0 };
    state.strategy.playbooks = playbooks;
    state.strategy.seq = state.strategy.seq || 0;
    if (!state.strategy.levers) state.strategy.levers = { ...DEFAULT_LEVERS };
    if (!companies.some((company) => company.id === state.strategy.companyId)) {
      const activeIds = new Set(companies.filter((company) => company.status === "ACTIVE").map((company) => company.id));
      const candidates = health.filter((card) => activeIds.has(card.company_id));
      const worst = candidates.find((card) => card.grade === "AT_RISK") || candidates[0] || health[0];
      state.strategy.companyId = worst?.company_id || companies[0].id;
    }
    const selectedId = state.strategy.companyId;

    $("#view").innerHTML = `
      ${pageHeading("Strategy lab", "Simulate relationship moves before you commit time. Deterministic, explainable, non-destructive.", `<button class="btn ghost" data-action="refresh">${icon("refresh")} Recompute</button>`)}
      <div class="card pad lab-top">
        <label class="field lab-company"><span>Company</span>
          <select id="sim-company">${companies.map((company) => `<option value="${company.id}" ${company.id === selectedId ? "selected" : ""}>${esc(company.name)} · ${esc(company.tier)}</option>`).join("")}</select>
        </label>
        <div class="playbook-wrap">
          <p class="eyebrow">Playbooks</p>
          <div class="playbooks">${playbooks.map((play) => `
            <button class="playbook" data-playbook="${esc(play.key)}">
              <span class="playbook-icon">${icon(play.icon)}</span>
              <span><strong>${esc(play.title)}</strong><small>${esc(play.description)}</small></span>
            </button>`).join("")}</div>
        </div>
      </div>
      <div class="grid side-main section">
        <div class="card" style="align-self:start">
          <div class="card-head"><h3>Levers</h3><span class="muted">Non-destructive</span></div>
          <div class="card-body" id="sim-levers"></div>
          <div class="card-foot"><span>Score ceiling: 100</span><button class="link" id="sim-reset">Reset</button></div>
        </div>
        <div class="card" id="sim-result"><div class="loading-rows"><div class="skeleton" style="width:80%;height:24px"></div><div class="skeleton" style="width:95%"></div><div class="skeleton" style="width:70%"></div></div></div>
      </div>
      <div class="card pad method-note">
        ${icon("shield")}
        <div><strong>Explainable by design.</strong> The simulator applies the same weights as live relationship health — recency up to 35, active MoU 20, engagement density up to 25, event bonus 8 and enquiry penalties. No records are created or changed.</div>
      </div>`;

    function paintLevers() {
      $("#sim-levers").innerHTML = leversMarkup(state.strategy.levers);
      $$("[data-lever]").forEach((input) => input.addEventListener("change", () => {
        state.strategy.levers[input.dataset.lever] = input.checked;
        paintLevers();
        runSimulation();
      }));
      $$("[data-eng-count]").forEach((button) => button.addEventListener("click", () => {
        state.strategy.levers.add_engagements = Number(button.dataset.engCount);
        paintLevers();
        runSimulation();
      }));
    }

    async function runSimulation() {
      const resultCard = $("#sim-result");
      if (!resultCard) return;
      const seq = ++state.strategy.seq;
      resultCard.innerHTML = `<div class="loading-rows"><div class="skeleton" style="width:55%;height:24px"></div><div class="skeleton" style="width:90%"></div><div class="skeleton" style="width:75%"></div><div class="skeleton" style="width:65%"></div></div>`;
      try {
        const result = await api(`/api/strategy/companies/${state.strategy.companyId}/simulate`, {
          method: "POST",
          body: state.strategy.levers,
        });
        if (seq !== state.strategy.seq) return;
        state.strategy.simulation = result;
        resultCard.innerHTML = simulationHtml(result);
      } catch (error) {
        if (seq !== state.strategy.seq) return;
        resultCard.innerHTML = `<div class="card-body"><div class="inline-alert">${icon("alert")}<span>${esc(error.message)}</span></div></div>`;
      }
    }

    $("#sim-company").addEventListener("change", (event) => {
      state.strategy.companyId = Number(event.target.value);
      runSimulation();
    });
    $$("[data-playbook]").forEach((button) => button.addEventListener("click", () => {
      const play = state.strategy.playbooks.find((item) => item.key === button.dataset.playbook);
      if (!play) return;
      state.strategy.levers = { ...DEFAULT_LEVERS, ...play.levers };
      paintLevers();
      runSimulation();
      toast(`${play.title} playbook applied.`, "info");
    }));
    $("#sim-reset").addEventListener("click", () => {
      state.strategy.levers = { ...DEFAULT_LEVERS };
      paintLevers();
      runSimulation();
    });

    paintLevers();
    await runSimulation();
  }

  function downloadActionPlan() {
    const result = state.strategy?.simulation;
    if (!result) return;
    const plan = result.recommended_plan.length ? result.recommended_plan : result.steps;
    const lines = [
      `# Relationship action plan — ${result.company_name}`,
      "",
      `**Baseline:** ${result.baseline.score}/100 (${result.baseline.grade.replace("_", " ")})`,
      `**Projected:** ${result.projected.score}/100 (${result.projected.grade.replace("_", " ")})`,
      `**Delta:** ${result.delta >= 0 ? "+" : ""}${result.delta} points`,
      "",
      "## Recommended sequence",
      "",
      ...plan.map((step, index) => `${index + 1}. **${step.label}** (+${step.points} pts, ${step.effort} effort) — ${step.rationale}`),
      "",
      "## Risks to manage",
      "",
      ...result.risks.map((risk) => `- ${risk}`),
      "",
      "## Assumptions",
      "",
      ...result.assumptions.map((assumption) => `- ${assumption}`),
      "",
      `_Generated by Nexus CCRM Strategy Studio on ${dateInput(new Date())}._`,
    ];
    downloadText(`action-plan-${result.company_id}.md`, lines.join("\n"));
    toast("Action plan downloaded.", "success");
  }

  function riskTone(level) {
    return level === "high" ? "rose" : level === "medium" ? "amber" : "green";
  }

  async function openRenewalBrief(id, silent = false) {
    if (!silent) {
      showDrawer(`<div class="drawer-head"><div class="skeleton" style="width:45%;height:20px"></div></div>`, `<div class="loading-rows"><div class="skeleton" style="width:90%"></div><div class="skeleton" style="width:65%"></div></div>`);
    }
    try {
      const brief = await api(`/api/strategy/mous/${id}/renewal-brief`);
      state.drawer = { kind: "mou", id };
      renderRenewalBrief(brief);
    } catch (error) {
      toast(error.message, "error");
      if (!silent) closeDrawer();
    }
  }

  function renderRenewalBrief(brief) {
    const mou = brief.mou;
    const head = `
      <div class="drawer-head">
        <button class="icon-btn drawer-close" data-close-drawer aria-label="Close">${icon("x")}</button>
        <div class="drawer-eyebrow">${badge("Renewal brief", "violet")} ${statusBadge(mou.status)} ${badge(`${brief.risk_level} risk`, riskTone(brief.risk_level))}</div>
        <div class="drawer-head-main">
          <div class="avatar" style="width:48px;height:48px;border-radius:14px">${icon("file")}</div>
          <div style="flex:1;min-width:0">
            <h2 class="drawer-title">${esc(mou.title)}</h2>
            <p class="drawer-sub">${esc(mou.company?.name || "—")} × ${esc(mou.college?.code || "—")} · ${esc(fmtDate(mou.valid_until))}</p>
          </div>
          ${healthRing(brief.health.score, brief.health.grade, "lg")}
        </div>
      </div>`;
    const body = `
      <div class="brief-summary">
        <span class="brief-risk-dot ${brief.risk_level}"></span>
        <p>${esc(brief.summary)}</p>
      </div>
      <div class="drawer-section"><div class="stat-strip">
        <div class="stat-box"><strong>${brief.students_impacted}</strong><small>Students</small></div>
        <div class="stat-box"><strong>${brief.engagement_count}</strong><small>Engagements</small></div>
        <div class="stat-box"><strong>${brief.event_count}</strong><small>Events</small></div>
        <div class="stat-box"><strong>${brief.open_enquiries}</strong><small>Open enquiries</small></div>
      </div></div>
      <div class="drawer-section">
        <div class="drawer-section-head"><h3>Relationship snapshot</h3><span class="spacer"></span>${badge(`${brief.momentum} momentum`, brief.momentum === "rising" ? "green" : brief.momentum === "cooling" ? "rose" : "slate")}</div>
        <div class="kv-grid">
          <div class="kv"><span>Health</span><strong>${brief.health.score}/100 · ${esc(brief.health.grade.replace("_", " "))}</strong></div>
          <div class="kv"><span>Relationship age</span><strong>${Math.max(1, Math.floor(brief.relationship_age_days / 30))} months</strong></div>
          <div class="kv"><span>MoU expires</span><strong>${brief.days_to_expiry >= 0 ? `${brief.days_to_expiry} days` : `${Math.abs(brief.days_to_expiry)} days ago`}</strong></div>
          <div class="kv"><span>Risk level</span><strong>${esc(brief.risk_level)}</strong></div>
        </div>
      </div>
      <div class="drawer-section">
        <div class="drawer-section-head"><h3>${mou.status === "ACTIVE" ? "Why renew" : "Why re-engage"}</h3></div>
        <ul class="brief-list">${brief.highlights.map((item) => `<li>${icon("check")}<span>${esc(item)}</span></li>`).join("")}</ul>
      </div>
      <div class="drawer-section">
        <div class="drawer-section-head"><h3>Talking points</h3></div>
        <ul class="brief-list arrow">${brief.talking_points.map((item) => `<li>${icon("chevron")}<span>${esc(item)}</span></li>`).join("")}</ul>
      </div>
      <div class="drawer-section">
        <div class="drawer-section-head"><h3>Recommended scope</h3></div>
        <div class="scope-list">${brief.recommended_scope.map((item) => `<span class="scope-chip">${esc(item)}</span>`).join("")}</div>
      </div>
      <div class="drawer-section">
        <div class="drawer-section-head"><h3>Next steps</h3></div>
        <table class="mini-table"><thead><tr><th>Action</th><th>Owner</th><th>Due</th></tr></thead><tbody>
          ${brief.next_steps.map((step) => `<tr><td>${esc(step.action)}</td><td>${esc(step.owner)}</td><td>${esc(fmtDate(step.due))}</td></tr>`).join("")}
        </tbody></table>
      </div>
      <div class="sim-actions">
        <button class="btn btn-primary" data-action="download-brief" data-id="${mou.id}">${icon("download")} Download brief</button>
        <button class="btn ghost" data-action="open-company" data-id="${mou.company_id}">${icon("building")} View company</button>
        <span class="spacer"></span>
        <span class="muted small">Generated from live graph</span>
      </div>`;
    showDrawer(head, body);
    bindDrawerClose();
    bindDrawerEdit("mou", mou.id);
  }

  async function downloadRenewalBrief(id) {
    const response = await fetch(`/api/strategy/mous/${id}/renewal-brief.md`, {
      headers: { Authorization: `Bearer ${state.token}` },
    });
    if (!response.ok) {
      toast("Could not download the renewal brief.", "error");
      return;
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `renewal-brief-${id}.md`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
    toast("Renewal brief downloaded.", "success");
  }

  /* ------------------------------------------------------------------ */
  /* Growth analytics                                                   */
  /* ------------------------------------------------------------------ */
  const ANALYTICS_SERIES = [
    { key: "engagements", label: "Engagements", color: "var(--indigo)" },
    { key: "events", label: "Events", color: "var(--teal)" },
    { key: "mous", label: "MoUs", color: "var(--violet)" },
    { key: "enquiries", label: "Enquiries", color: "var(--amber)" },
  ];

  function miniSparkline(values, color) {
    const width = 130;
    const height = 30;
    const max = Math.max(1, ...values);
    const step = values.length > 1 ? width / (values.length - 1) : width;
    const points = values.map((value, index) => `${(index * step).toFixed(1)},${(height - 3 - (value / max) * (height - 6)).toFixed(1)}`).join(" ");
    return `<svg class="kpi-spark" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-hidden="true"><polyline points="${points}" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" opacity="0.9"/></svg>`;
  }

  function growthKpi(label, metricKey, data, iconName, tint, foot) {
    const growth = data.growth[metricKey] || { current: 0, previous: 0, change_pct: 0 };
    const direction = growth.change_pct > 0.05 ? "up" : growth.change_pct < -0.05 ? "down" : "flat";
    const changeLabel = `${growth.change_pct > 0 ? "+" : ""}${Math.round(growth.change_pct)}%`;
    const palette = {
      indigo: ["var(--indigo-soft)", "var(--indigo)"],
      teal: ["var(--teal-soft)", "var(--teal)"],
      violet: ["var(--violet-soft)", "var(--violet)"],
      green: ["var(--green-soft)", "var(--green)"],
      amber: ["var(--amber-soft)", "var(--amber)"],
    }[tint] || ["var(--indigo-soft)", "var(--indigo)"];
    const values = data.series.map((point) => point[metricKey] || 0);
    return `<div class="kpi" style="--kpi-tint:${palette[0]};--kpi-color:${palette[1]}">
      <div class="kpi-top"><span class="kpi-icon">${icon(iconName)}</span>${esc(label)}</div>
      <div class="kpi-value">${Number(growth.current).toLocaleString("en-IN")}</div>
      <div class="kpi-foot"><span class="trend ${direction}">${direction === "flat" ? "—" : icon("trend")} ${changeLabel}</span><span>vs previous ${data.months} mo</span></div>
      ${miniSparkline(values, palette[1])}
    </div>`;
  }

  function multiLineChart(data, visible) {
    const active = ANALYTICS_SERIES.filter((series) => visible[series.key]);
    if (!active.length) {
      return `<div class="empty-state" style="padding:48px 10px"><h3>All series hidden</h3><p>Toggle a series in the legend to bring the chart back.</p></div>`;
    }
    const width = 840, height = 310, pad = { l: 36, r: 16, t: 18, b: 34 };
    const max = Math.max(2, ...active.flatMap((series) => data.series.map((point) => point[series.key] || 0)));
    const stepX = (width - pad.l - pad.r) / Math.max(1, data.series.length - 1);
    const y = (value) => pad.t + (height - pad.t - pad.b) * (1 - value / max);
    const labelEvery = Math.max(1, Math.ceil(data.series.length / 8));
    const grid = [0, 0.25, 0.5, 0.75, 1].map((ratio) => {
      const value = Math.round(max * ratio);
      const gy = y(value);
      return `<line class="grid-line" x1="${pad.l}" y1="${gy}" x2="${width - pad.r}" y2="${gy}"/><text class="axis-label" x="${pad.l - 8}" y="${gy + 3}" text-anchor="end">${value}</text>`;
    }).join("");
    const primary = active[0];
    const primaryPoints = data.series.map((point, index) => `${(pad.l + index * stepX).toFixed(1)},${y(point[primary.key] || 0).toFixed(1)}`).join(" ");
    const area = `${pad.l},${height - pad.b} ${primaryPoints} ${(pad.l + (data.series.length - 1) * stepX).toFixed(1)},${height - pad.b}`;
    const lines = active.map((series) => {
      const points = data.series.map((point, index) => `${(pad.l + index * stepX).toFixed(1)},${y(point[series.key] || 0).toFixed(1)}`).join(" ");
      return `<polyline points="${points}" fill="none" stroke="${series.color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" opacity="0.95"/>`;
    }).join("");
    const dots = active.map((series) => data.series.map((point, index) => {
      const x = pad.l + index * stepX;
      const cy = y(point[series.key] || 0);
      return `<circle class="chart-dot" cx="${x}" cy="${cy}" r="4" fill="var(--surface)" stroke="${series.color}" stroke-width="2.4" tabindex="0" data-tip-label="${esc(point.label)}" data-tip-series="${esc(series.label)}" data-tip-value="${point[series.key] || 0}"><title>${esc(point.label)} · ${esc(series.label)}: ${point[series.key] || 0}</title></circle>`;
    }).join("")).join("");
    const labels = data.series.map((point, index) => {
      if (index % labelEvery !== 0 && index !== data.series.length - 1) return "";
      return `<text class="axis-label" x="${(pad.l + index * stepX).toFixed(1)}" y="${height - 9}" text-anchor="middle">${esc(point.label.split(" ")[0])}</text>`;
    }).join("");
    return `<svg class="line-chart growth-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Monthly growth chart">
      <defs><linearGradient id="growthArea" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${primary.color}" stop-opacity="0.24"/><stop offset="1" stop-color="${primary.color}" stop-opacity="0"/></linearGradient></defs>
      ${grid}
      <polygon points="${area}" fill="url(#growthArea)"/>
      ${lines}${dots}${labels}
    </svg>`;
  }

  function bindChartTooltips() {
    const container = $("#analytics-chart");
    const tooltip = $("#chart-tooltip");
    if (!container || !tooltip) return;
    $$(".chart-dot", container).forEach((dot) => {
      const show = (event) => {
        tooltip.innerHTML = `<strong>${esc(dot.dataset.tipLabel)}</strong><span><i style="background:${dot.getAttribute("stroke")}"></i>${esc(dot.dataset.tipSeries)}</span><b>${esc(dot.dataset.tipValue)}</b>`;
        tooltip.hidden = false;
        const rect = container.getBoundingClientRect();
        tooltip.style.left = `${event.clientX - rect.left + 14}px`;
        tooltip.style.top = `${event.clientY - rect.top - 12}px`;
      };
      dot.addEventListener("mouseenter", show);
      dot.addEventListener("mousemove", show);
      dot.addEventListener("mouseleave", () => { tooltip.hidden = true; });
      dot.addEventListener("focus", () => {
        const rect = dot.getBoundingClientRect();
        show({ clientX: rect.left + rect.width / 2, clientY: rect.top });
      });
      dot.addEventListener("blur", () => { tooltip.hidden = true; });
    });
  }

  function rankList(items, kind) {
    if (!items.length) return `<p class="muted small" style="padding:8px 0">No activity in this period.</p>`;
    const max = Math.max(1, ...items.map((item) => item.value));
    return `<div class="rank-list">${items.map((item, index) => `
      <div class="rank-row ${kind ? "clickable" : ""}" ${kind ? `data-action="${kind}" data-id="${item.id}"` : ""}>
        <span class="rank-index">${String(index + 1).padStart(2, "0")}</span>
        <div class="rank-main"><div class="rank-label"><strong>${esc(item.name)}</strong><span>${item.value.toLocaleString("en-IN")}</span></div>
          <div class="rank-track"><i style="width:${(item.value / max) * 100}%"></i></div>
          ${item.secondary ? `<small>${esc(item.secondary)}</small>` : ""}
        </div>
      </div>`).join("")}</div>`;
  }

  function mixDonut(items) {
    const palette = ["#7182ff", "#2dd4bf", "#c084fc", "#f5b544", "#fb7185", "#4ade80"];
    const total = items.reduce((sum, item) => sum + item.value, 0);
    let cursor = 0;
    const stops = items.map((item, index) => {
      const start = cursor;
      cursor += total ? (item.value / total) * 100 : 0;
      return `${palette[index % palette.length]} ${start}% ${cursor}%`;
    }).join(", ");
    return `<div class="donut-wrap">
      <div class="donut" style="background:conic-gradient(${stops || "rgba(148,163,184,.16) 0 100%"})">
        <div class="donut-center"><strong>${total}</strong><small>Engagements</small></div>
      </div>
      <div class="legend">${items.map((item, index) => `<div class="legend-row"><i style="background:${palette[index % palette.length]}"></i>${esc(item.name)}<strong>${item.value}</strong></div>`).join("")}</div>
    </div>`;
  }

  function funnelChart(funnel, conversion) {
    const total = Math.max(1, funnel.reduce((sum, stage) => sum + stage.count, 0));
    const palette = ["var(--amber)", "var(--indigo)", "var(--green)", "var(--faint)"];
    return `<div class="funnel">
      ${funnel.map((stage, index) => `<div class="funnel-row">
        <span class="funnel-label">${esc(stage.label)}</span>
        <div class="funnel-track"><i style="width:${Math.max(stage.count ? 3 : 0, (stage.count / total) * 100)}%;background:${palette[index]}"></i></div>
        <strong>${stage.count}</strong>
      </div>`).join("")}
    </div>
    <div class="funnel-foot"><span>Resolved + closed</span><strong>${conversion}%</strong><span>conversion in period</span></div>`;
  }

  function runwayChart(items) {
    const max = Math.max(1, ...items.map((item) => item.value));
    return `<div class="runway">${items.map((item) => `
      <div class="runway-col" title="${esc(item.name)}: ${item.value} MoUs expiring">
        <div class="runway-track"><i style="height:${Math.max(item.value ? 4 : 0, (item.value / max) * 100)}%"></i></div>
        <strong>${item.value}</strong>
        <small>${esc(item.name.split(" ")[0])}</small>
      </div>`).join("")}</div>`;
  }

  function forecastChart(data) {
    const history = data.series.slice(-3);
    const points = [
      ...history.map((point) => ({ label: point.label.split(" ")[0], value: point.engagements, projected: false })),
      ...data.forecast.map((point) => ({ label: point.label.split(" ")[0], value: point.value, projected: true })),
    ];
    const max = Math.max(1, ...points.map((point) => point.value));
    return `<div class="forecast-bars">${points.map((point) => `
      <div class="forecast-col ${point.projected ? "projected" : ""}" title="${esc(point.label)}: ${point.value} engagements${point.projected ? " (forecast)" : ""}">
        <div class="forecast-track"><i style="height:${Math.max(point.value ? 4 : 0, (point.value / max) * 100)}%"></i></div>
        <strong>${point.value}</strong><small>${esc(point.label)}</small>
      </div>`).join("")}</div>
      <p class="muted small" style="margin-top:10px">${esc(data.forecast_summary)}</p>`;
  }

  function heatmap(data, metric) {
    const { companies, colleges, cells } = data.coverage;
    if (!companies.length || !colleges.length) {
      return emptyState("No coverage yet", "Add engagements to map the corporate–campus matrix.");
    }
    const lookup = new Map(cells.map((cell) => [`${cell.company_id}-${cell.college_id}`, cell]));
    const max = Math.max(1, ...cells.map((cell) => cell[metric] || 0));
    const labels = { students: "Students", engagements: "Engagements", events: "Events" };
    return `
      <div class="heat-toolbar">
        <div class="seg">${["students", "engagements", "events"].map((key) => `<button class="${metric === key ? "active" : ""}" data-heat-metric="${key}">${labels[key]}</button>`).join("")}</div>
        <span class="spacer"></span>
        <div class="heat-legend"><span>0</span><i></i><span>${max}</span></div>
      </div>
      <div class="heatmap-wrap"><table class="heatmap">
        <thead><tr><th class="heat-corner">Company \\ Campus</th>${colleges.map((college) => `<th title="${esc(college.name)}">${esc(college.code)}</th>`).join("")}</tr></thead>
        <tbody>${companies.map((company) => `<tr>
          <th><button class="heat-company" data-action="open-company" data-id="${company.id}">${esc(company.name)}</button><small>${esc(company.tier)}</small></th>
          ${colleges.map((college) => {
            const cell = lookup.get(`${company.id}-${college.id}`) || { students: 0, engagements: 0, events: 0 };
            const value = cell[metric] || 0;
            const ratio = value / max;
            const text = value ? value.toLocaleString("en-IN") : "·";
            return `<td><span class="heat-cell ${value ? "" : "empty"}" style="--heat:${ratio};--heat-alpha:${(0.06 + ratio * 0.74).toFixed(3)}" data-action="open-company" data-id="${company.id}" title="${esc(company.name)} × ${esc(college.name)} · ${cell.students} students · ${cell.engagements} engagements · ${cell.events} events">${text}</span></td>`;
          }).join("")}
        </tr>`).join("")}</tbody>
      </table></div>`;
  }

  function analyticsTable(data, order) {
    const rows = [...data.series].sort((a, b) => order === "desc" ? a.key.localeCompare(b.key) * -1 : a.key.localeCompare(b.key));
    return `<div class="table-wrap"><table class="data analytics-table"><thead><tr>
      <th>Month</th><th>Companies</th><th>Colleges</th><th>MoUs</th><th>Events</th><th>Engagements</th><th>Enquiries</th><th>Follow-ups</th><th>Students</th>
    </tr></thead><tbody>${rows.map((point) => `<tr>
      <td><span class="cell-main">${esc(point.label)}</span><span class="cell-sub">${esc(point.key)}</span></td>
      <td>${point.companies}</td><td>${point.colleges}</td><td>${point.mous}</td><td>${point.events}</td>
      <td>${point.engagements}</td><td>${point.enquiries}</td><td>${point.followups}</td><td>${Number(point.students).toLocaleString("en-IN")}</td>
    </tr>`).join("")}</tbody></table></div>`;
  }

  function analyticsSkeleton() {
    return `<div class="kpi-grid">${[0, 1, 2, 3].map(() => `<div class="kpi"><div class="skeleton" style="width:45%"></div><div class="skeleton" style="width:55%;height:26px;margin:12px 0 5px"></div><div class="skeleton" style="width:80%"></div></div>`).join("")}</div>
      <div class="card"><div class="loading-rows">${[0,1,2,3,4].map(() => `<div class="skeleton" style="width:${70 + Math.random() * 25}%"></div>`).join("")}</div></div>`;
  }

  function exportAnalyticsCsv() {
    const data = state.analytics?.data;
    if (!data) return;
    const columns = ["month", "companies", "colleges", "mous", "events", "engagements", "enquiries", "followups", "students"];
    const lines = [columns.join(","), ...data.series.map((point) => columns.map((column) => column === "month" ? point.label : point[column]).join(","))];
    downloadText(`analytics-${data.months}m-${dateInput(new Date())}.csv`, `\ufeff${lines.join("\n")}`, "text/csv;charset=utf-8");
    toast("Analytics CSV downloaded.", "success");
  }

  async function renderAnalytics() {
    if (!state.analytics) {
      state.analytics = {
        months: 12,
        visible: { engagements: true, events: true, mous: true, enquiries: true },
        metric: "students",
        order: "desc",
        data: null,
        seq: 0,
      };
    }
    const view = $("#view");
    view.innerHTML = `
      ${pageHeading("Growth analytics", "Every metric, every month — toggle series, hover points and switch the heatmap lens.", `<div class="seg" id="analytics-period">${[6, 12, 24].map((month) => `<button class="${state.analytics.months === month ? "active" : ""}" data-period="${month}">${month}M</button>`).join("")}</div>`)}
      <div id="analytics-body">${analyticsSkeleton()}</div>`;
    $$("#analytics-period [data-period]").forEach((button) => button.addEventListener("click", async () => {
      state.analytics.months = Number(button.dataset.period);
      $$("#analytics-period [data-period]").forEach((item) => item.classList.toggle("active", item === button));
      $("#analytics-body").innerHTML = analyticsSkeleton();
      await loadAnalytics();
    }));
    await loadAnalytics();
  }

  async function loadAnalytics() {
    const seq = ++state.analytics.seq;
    const body = $("#analytics-body");
    if (!body) return;
    try {
      const data = await api(`/api/analytics/overview?months=${state.analytics.months}`);
      if (seq !== state.analytics.seq) return;
      state.analytics.data = data;
      paintAnalytics();
    } catch (error) {
      body.innerHTML = `<div class="card pad">${emptyState("Analytics unavailable", error.message)}</div>`;
    }
  }

  function paintAnalytics() {
    const data = state.analytics.data;
    if (!data) return;
    const body = $("#analytics-body");
    const visible = state.analytics.visible;
    body.innerHTML = `
      <div class="kpi-grid">
        ${growthKpi("Students engaged", "students", data, "users", "green", "across all initiatives")}
        ${growthKpi("Engagements", "engagements", data, "briefcase", "indigo", "internships, placements, projects")}
        ${growthKpi("MoUs signed", "mous", data, "file", "violet", "formal partnerships in motion")}
        ${growthKpi("Enquiries", "enquiries", data, "inbox", "amber", `${data.funnel_conversion}% enquiry conversion`)}
      </div>
      <div class="card section">
        <div class="card-head"><h3>Growth momentum</h3><span class="muted">New records per month</span><span class="spacer" style="flex:1"></span>
          <div class="chart-legend">${ANALYTICS_SERIES.map((series) => `<button class="legend-toggle ${visible[series.key] ? "active" : "off"}" data-series-toggle="${series.key}"><i style="background:${series.color}"></i>${esc(series.label)}</button>`).join("")}</div>
        </div>
        <div class="card-body chart-wrap interactive-chart" id="analytics-chart">
          ${multiLineChart(data, visible)}
          <div id="chart-tooltip" class="chart-tooltip" hidden></div>
        </div>
        <div class="card-foot"><span>Current month is month-to-date</span><span>${esc(fmtDate(data.start))} → ${esc(fmtDate(data.end))} · compared with ${esc(fmtDate(data.previous_start))} → ${esc(fmtDate(data.previous_end))}</span></div>
      </div>
      <div class="grid cols-2 section">
        <div class="card"><div class="card-head"><h3>Engagement mix</h3><span class="muted">${data.totals.engagements} in period</span></div><div class="card-body">${mixDonut(data.engagement_mix)}</div></div>
        <div class="card"><div class="card-head"><h3>Enquiry funnel</h3><span class="muted">${data.funnel.reduce((sum, stage) => sum + stage.count, 0)} enquiries</span></div><div class="card-body">${funnelChart(data.funnel, data.funnel_conversion)}</div></div>
      </div>
      <div class="grid side-main section">
        <div class="card">
          <div class="card-head"><h3>Coverage heatmap</h3><span class="muted">Where students actually move</span></div>
          <div class="card-body">${heatmap(data, state.analytics.metric)}</div>
        </div>
        <div class="grid" style="gap:16px;align-content:start">
          <div class="card"><div class="card-head"><h3>MoU renewal runway</h3><span class="muted">Next 6 months</span></div><div class="card-body">${runwayChart(data.renewal_runway)}</div></div>
          <div class="card"><div class="card-head"><h3>Quarterly forecast</h3><span class="muted">Linear trend</span></div><div class="card-body">${forecastChart(data)}</div></div>
        </div>
      </div>
      <div class="grid cols-2 section">
        <div class="card"><div class="card-head"><h3>Top corporate partners</h3><span class="muted">By students engaged</span></div><div class="card-body tight">${rankList(data.top_companies, "open-company")}</div></div>
        <div class="card"><div class="card-head"><h3>Top campuses</h3><span class="muted">By students engaged</span></div><div class="card-body tight">${rankList(data.top_colleges, "open-college")}</div></div>
      </div>
      <div class="grid cols-2 section">
        <div class="card"><div class="card-head"><h3>Owner performance</h3><span class="muted">Students engaged</span></div><div class="card-body tight">${rankList(data.owners, "")}</div></div>
        <div class="card"><div class="card-head"><h3>Monthly detail</h3><span class="muted">Full growth ledger</span><span class="spacer" style="flex:1"></span><div class="toolbar" style="margin:0"><button class="btn sm" id="analytics-order">${state.analytics.order === "desc" ? "Latest first" : "Oldest first"}</button><button class="btn sm" id="analytics-export">${icon("download")} CSV</button></div></div><div class="card-body tight" style="padding:0">${analyticsTable(data, state.analytics.order)}</div></div>
      </div>`;

    $$("[data-series-toggle]").forEach((button) => button.addEventListener("click", () => {
      const key = button.dataset.seriesToggle;
      state.analytics.visible[key] = !state.analytics.visible[key];
      paintAnalytics();
    }));
    $$("[data-heat-metric]").forEach((button) => button.addEventListener("click", () => {
      state.analytics.metric = button.dataset.heatMetric;
      paintAnalytics();
    }));
    const orderButton = $("#analytics-order");
    if (orderButton) orderButton.addEventListener("click", () => {
      state.analytics.order = state.analytics.order === "desc" ? "asc" : "desc";
      paintAnalytics();
    });
    const exportButton = $("#analytics-export");
    if (exportButton) exportButton.addEventListener("click", exportAnalyticsCsv);
    bindChartTooltips();
  }

  /* ------------------------------------------------------------------ */
  /* Dashboard                                                          */
  /* ------------------------------------------------------------------ */
  async function renderDashboard() {
    const [summaryResult, insightResult] = await Promise.allSettled([
      api("/api/dashboard/summary"),
      api("/api/insights"),
    ]);
    if (summaryResult.status !== "fulfilled") throw summaryResult.reason;
    const summary = summaryResult.value;
    const insights = insightResult.status === "fulfilled" ? insightResult.value : [];
    const firstName = (state.user.name || "there").split(" ")[0];
    const hour = new Date().getHours();
    const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
    const view = $("#view");

    view.innerHTML = `
      <div class="hero-strip">
        <div class="avatar">${esc(initials(state.user.name))}</div>
        <div>
          <h2>${greeting}, ${esc(firstName)}.</h2>
          <p>${summary.followups_overdue ? `${plural(summary.followups_overdue, "follow-up")} overdue` : "No overdue follow-ups"} · ${plural(summary.mous_expiring_30d, "MoU")} expiring in 30 days · ${plural(summary.events_upcoming, "upcoming event")}</p>
        </div>
        <div class="spacer"></div>
        <div class="hero-stats">
          <div><strong>${summary.health_avg}</strong><small>Health index</small></div>
          <div><strong>${summary.enquiries_open}</strong><small>Open enquiries</small></div>
          <div><strong>${summary.followups_overdue}</strong><small>Overdue</small></div>
        </div>
      </div>

      <div class="kpi-grid">
        ${kpi("Corporate partners", summary.companies_total, "building", "indigo", `${summary.companies_active} active relationships`, `<span class="trend up">${icon("trend")} ${summary.companies_active}</span>`)}
        ${kpi("Campus network", summary.colleges_total, "cap", "teal", "institutions connected")}
        ${kpi("Active MoUs", summary.mous_active, "file", "violet", `${summary.mous_expiring_30d} expiring within 30 days`, summary.mous_expiring_30d ? `<span class="trend down">${summary.mous_expiring_30d} at risk</span>` : "")}
        ${kpi("Students engaged", Number(summary.students_engaged).toLocaleString("en-IN"), "users", "green", "placements, internships & training")}
      </div>

      <div class="grid main-side section">
        <div class="grid" style="gap:16px">
          <div class="card">
            <div class="card-head"><h3>Engagement momentum</h3><span class="muted">Last 6 months</span><span class="spacer" style="flex:1"></span><div class="chart-legend"><span><i></i>Engagements</span><span><i class="teal"></i>Events</span></div></div>
            <div class="card-body chart-wrap">${lineChart(summary.trend)}</div>
            <div class="card-foot"><span>${summary.momentum_pct > 0 ? "Momentum is building" : summary.momentum_pct < 0 ? "Momentum needs attention" : "Momentum is steady"}</span><span class="trend ${summary.momentum_pct >= 0 ? "up" : "down"}">${icon("trend")} ${Math.abs(summary.momentum_pct)}% vs last month</span></div>
          </div>

          <div class="grid cols-2">
            <div class="card">
              <div class="card-head"><h3>Upcoming events</h3><a class="link" href="#/events">View all</a></div>
              ${summary.upcoming_events.length ? `<div class="list">${summary.upcoming_events.slice(0, 4).map((event) => `
                <div class="list-row clickable" data-action="edit" data-kind="event" data-id="${event.id}">
                  <div class="list-icon">${icon("calendar")}</div>
                  <div class="list-main"><strong>${esc(event.title)}</strong><small>${esc(fmtDay(event.starts_at))} · ${esc(event.company?.name || event.college?.code || "—")}</small></div>
                  <div class="list-meta"><strong>${event.registered_count}</strong>registered</div>
                </div>`).join("")}</div>` : emptyState("No upcoming events", "Schedule the next workshop or drive.")}
            </div>
            <div class="card">
              <div class="card-head"><h3>Follow-ups to clear</h3><a class="link" href="#/followups">Open queue</a></div>
              ${summary.overdue_followups.length ? `<div class="list">${summary.overdue_followups.slice(0, 4).map((f) => `
                <div class="list-row">
                  <div class="list-icon" style="color:var(--rose)">${icon("clock")}</div>
                  <div class="list-main"><strong>${esc(f.company?.name || f.college?.name || `Follow-up #${f.id}`)}</strong><small>${esc(f.notes || titleCase(f.type))}</small></div>
                  <div class="list-meta"><strong class="priority-URGENT">${esc(dueLabel(f.due_at))}</strong><button class="link" data-action="complete-followup" data-id="${f.id}">Done</button></div>
                </div>`).join("")}</div>` : emptyState("Queue is clear", "No overdue follow-ups — excellent.")}
            </div>
          </div>
        </div>

        <div class="grid" style="gap:16px;align-content:start">
          <div class="card">
            <div class="card-head"><h3>MoU portfolio</h3><span class="muted">${summary.mous_active} active</span></div>
            <div class="card-body">${mouDonut(summary.mou_status_distribution)}</div>
          </div>
          <div class="card">
            <div class="card-head"><h3>Relationship leaders</h3><a class="link" href="#/insights">Radar</a></div>
            <div class="card-body tight">
              ${summary.top_companies.length ? summary.top_companies.map((company, index) => `
                <div class="leader-row clickable" data-action="open-company" data-id="${company.company_id}">
                  <span class="leader-rank">${String(index + 1).padStart(2, "0")}</span>
                  <span class="avatar" style="width:28px;height:28px;border-radius:8px;font-size:10px">${esc(initials(company.company_name))}</span>
                  <div class="list-main"><strong>${esc(company.company_name)}</strong><small>${esc(company.next_action)}</small></div>
                  ${healthRing(company.score, company.grade)}
                </div>`).join("") : emptyState("No partners yet", "Add a company to start scoring health.")}
            </div>
          </div>
          <div class="card">
            <div class="card-head"><h3>Signals</h3><span class="muted">${insights.length} found</span></div>
            <div class="card-body tight">
              ${insights.length ? insights.slice(0, 4).map((insight) => `
                <div class="insight sev-${insight.severity}">
                  <div class="insight-icon">${icon(insight.severity === "success" ? "check" : insight.severity === "critical" ? "alert" : "sparkles")}</div>
                  <div class="insight-body"><strong>${esc(insight.title)}</strong><p>${esc(insight.detail)}</p>
                    <span class="link" data-action="open-insight" data-entity="${esc(insight.entity || "")}" data-id="${insight.entity_id || ""}">${esc(insight.action)} →</span>
                  </div>
                </div>`).join("") : emptyState("No signals", "Everything looks healthy.")}
            </div>
            <div class="card-foot"><a class="link" href="#/insights">Open intelligence hub</a><span>Rule-based</span></div>
          </div>
        </div>
      </div>

      <div class="grid cols-2 section">
        <div class="card">
          <div class="card-head"><h3>MoUs expiring soon</h3><a class="link" href="#/mous">All agreements</a></div>
          ${summary.expiring_mous.length ? `<div class="table-wrap"><table class="data"><thead><tr><th>Agreement</th><th>Parties</th><th>Expires</th><th></th></tr></thead><tbody>
            ${summary.expiring_mous.map((mou) => `<tr class="clickable" data-action="edit" data-kind="mou" data-id="${mou.id}">
              <td><span class="cell-main">${esc(mou.title)}</span><span class="cell-sub">#${mou.id}</span></td>
              <td>${esc(mou.company?.name || "—")}<span class="cell-sub">${esc(mou.college?.code || "")}</span></td>
              <td>${esc(fmtDate(mou.valid_until))}<span class="cell-sub">${mou.days_to_expiry !== null ? `${mou.days_to_expiry}d left` : ""}</span></td>
              <td style="text-align:right"><span class="chip warn">Renew</span></td>
            </tr>`).join("")}</tbody></table></div>` : emptyState("No renewals due", "The MoU portfolio is current.")}
        </div>
        <div class="card">
          <div class="card-head"><h3>Recent activity</h3><a class="link" href="#/audit">Audit trail</a></div>
          <div class="card-body tight">
            ${summary.recent_activity.length ? `<div class="timeline" style="padding-top:6px">${summary.recent_activity.map((item) => `
              <div class="timeline-item">
                <strong>${esc(item.summary)}</strong>
                <small>${esc(item.actor_email || "system")} · ${esc(titleCase(item.action))} ${esc(item.entity)}</small>
                <time>${esc(timeAgo(item.created_at))}</time>
              </div>`).join("")}</div>` : emptyState("No activity", "Actions will be tracked here.")}
          </div>
        </div>
      </div>`;
  }

  function kpi(label, value, iconName, tint, foot, trend = "") {
    const palette = {
      indigo: ["var(--indigo-soft)", "var(--indigo)"],
      teal: ["var(--teal-soft)", "var(--teal)"],
      violet: ["var(--violet-soft)", "var(--violet)"],
      green: ["var(--green-soft)", "var(--green)"],
      amber: ["var(--amber-soft)", "var(--amber)"],
      rose: ["var(--rose-soft)", "var(--rose)"],
    }[tint] || ["var(--indigo-soft)", "var(--indigo)"];
    return `<div class="kpi" style="--kpi-tint:${palette[0]};--kpi-color:${palette[1]}">
      <div class="kpi-top"><span class="kpi-icon">${icon(iconName)}</span>${esc(label)}</div>
      <div class="kpi-value">${esc(value)}</div>
      <div class="kpi-foot">${foot}${trend ? ` <span class="spacer" style="flex:1"></span> ${trend}` : ""}</div>
    </div>`;
  }

  function lineChart(trend) {
    const width = 680, height = 230, pad = { l: 30, r: 12, t: 16, b: 30 };
    const max = Math.max(2, ...trend.map((p) => Math.max(p.engagements, p.events)));
    const stepX = (width - pad.l - pad.r) / Math.max(1, trend.length - 1);
    const y = (value) => pad.t + (height - pad.t - pad.b) * (1 - value / max);
    const points = trend.map((p, i) => ({ x: pad.l + i * stepX, yE: y(p.engagements), yV: y(p.events), ...p }));
    const line = points.map((p) => `${p.x.toFixed(1)},${p.yE.toFixed(1)}`).join(" ");
    const eventLine = points.map((p) => `${p.x.toFixed(1)},${p.yV.toFixed(1)}`).join(" ");
    const area = `${pad.l},${height - pad.b} ${line} ${(pad.l + (points.length - 1) * stepX).toFixed(1)},${height - pad.b}`;
    const grid = [0, 0.25, 0.5, 0.75, 1].map((ratio) => {
      const value = Math.round(max * ratio);
      const gy = y(value);
      return `<line class="grid-line" x1="${pad.l}" y1="${gy}" x2="${width - pad.r}" y2="${gy}"/><text class="axis-label" x="${pad.l - 8}" y="${gy + 3}" text-anchor="end">${value}</text>`;
    }).join("");
    return `<svg class="line-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Engagement and event trend">
      <defs><linearGradient id="areaGradient" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#7182ff" stop-opacity="0.32"/><stop offset="1" stop-color="#7182ff" stop-opacity="0"/></linearGradient></defs>
      ${grid}
      <polygon class="area" points="${area}"/>
      <polyline class="line" points="${line}"/>
      <polyline class="line-2" points="${eventLine}"/>
      ${points.map((p) => `<circle class="dot" cx="${p.x}" cy="${p.yE}" r="3.6"><title>${esc(p.month)}: ${p.engagements} engagements</title></circle>`).join("")}
      ${points.map((p) => `<text class="axis-label" x="${p.x}" y="${height - 8}" text-anchor="middle">${esc(p.month)}</text>`).join("")}
    </svg>`;
  }

  function mouDonut(distribution) {
    const order = [
      ["ACTIVE", "var(--green)"], ["DRAFT", "var(--indigo)"],
      ["EXPIRED", "var(--rose)"], ["TERMINATED", "var(--amber)"],
    ];
    const total = order.reduce((sum, [key]) => sum + (distribution[key] || 0), 0);
    let cursor = 0;
    const stops = order.map(([key, color]) => {
      const count = distribution[key] || 0;
      const start = cursor;
      cursor += total ? (count / total) * 100 : 0;
      return `${color} ${start}% ${cursor}%`;
    }).join(", ");
    return `<div class="donut-wrap">
      <div class="donut" style="background:conic-gradient(${stops || "rgba(148,163,184,.16) 0 100%"})">
        <div class="donut-center"><strong>${total}</strong><small>MoUs</small></div>
      </div>
      <div class="legend">
        ${order.map(([key, color]) => `<div class="legend-row"><i style="background:${color}"></i>${titleCase(key)}<strong>${distribution[key] || 0}</strong></div>`).join("")}
      </div>
    </div>`;
  }

  /* ------------------------------------------------------------------ */
  /* Enquiries kanban                                                   */
  /* ------------------------------------------------------------------ */
  async function renderEnquiries() {
    const view = $("#view");
    view.innerHTML = `
      ${pageHeading("Enquiry pipeline", "Drag cards to move status. Every change is audited.", canWrite() ? `<button class="btn btn-primary" data-action="new" data-kind="enquiry">${icon("plus")} New enquiry</button>` : "")}
      <div class="toolbar">
        <div class="search-box">${icon("search")}<input id="enq-search" placeholder="Search enquiries…" autocomplete="off"></div>
        <select id="enq-priority" class="select">
          <option value="">All priorities</option>${PRIORITIES.map((p) => `<option value="${p}">${titleCase(p)}</option>`).join("")}
        </select>
        <span class="spacer"></span>
        <span class="chip">${canWrite() ? "Drag to update status" : "Read-only role"}</span>
        <button class="icon-btn" data-action="refresh" title="Refresh">${icon("refresh")}</button>
      </div>
      <div id="kanban" class="kanban"></div>`;
    const filters = { q: "", priority: "" };
    const load = async () => {
      const host = $("#kanban");
      host.innerHTML = `<div class="loading-rows">${[0,1,2,3].map(() => `<div class="skeleton" style="width:90%"></div>`).join("")}</div>`;
      const data = await api(`/api/enquiries${qs({ page_size: 100, q: filters.q, priority: filters.priority, sort: "created_at", order: "desc" })}`);
      const columns = [
        ["OPEN", "Open"], ["IN_PROGRESS", "In progress"], ["RESOLVED", "Resolved"], ["CLOSED", "Closed"],
      ];
      host.innerHTML = columns.map(([status, label]) => {
        const items = data.items.filter((enquiry) => enquiry.status === status);
        return `<div class="kcol" data-status="${status}">
          <div class="kcol-head"><span class="dot" style="width:7px;height:7px;border-radius:99px;background:${{ OPEN: "var(--amber)", IN_PROGRESS: "var(--indigo)", RESOLVED: "var(--green)", CLOSED: "var(--faint)" }[status]};display:inline-block"></span><strong>${label}</strong><span class="count">${items.length}</span></div>
          <div class="kcol-body" data-drop="${status}">
            ${items.length ? items.map(enquiryCard).join("") : `<div class="kcol-empty">Drop enquiries here</div>`}
          </div>
        </div>`;
      }).join("");
      bindKanban();
    };
    $("#enq-search").addEventListener("input", debounce((event) => { filters.q = event.target.value.trim(); load().catch((e) => toast(e.message, "error")); }, 260));
    $("#enq-priority").addEventListener("change", (event) => { filters.priority = event.target.value; load().catch((e) => toast(e.message, "error")); });
    state.listReload = load;
    await load();
  }

  function enquiryCard(enquiry) {
    const overdue = enquiry.is_overdue;
    return `<div class="kcard" draggable="${canWrite()}" data-enquiry-card="${enquiry.id}">
      <div class="kcard-top">
        <div class="kcard-title">${esc(enquiry.subject)}</div>
        <span class="badge b-${statusTone(enquiry.priority)}">${esc(enquiry.priority)}</span>
      </div>
      <div class="kcard-sub">${esc(enquiry.company?.name || enquiry.college?.name || "Unlinked")}${enquiry.college && enquiry.company ? ` · ${esc(enquiry.college.code)}` : ""}</div>
      <div class="kcard-meta">
        ${overdue ? `<span class="chip bad">${esc(dueLabel(enquiry.due_date))}</span>` : enquiry.due_date ? `<span class="chip">${esc(dueLabel(enquiry.due_date))}</span>` : ""}
        <span class="chip">${icon("users")} ${esc(enquiry.owner?.name?.split(" ")[0] || "Unassigned")}</span>
        ${enquiry.followup_count ? `<span class="chip">${enquiry.followup_count} follow-ups</span>` : ""}
        ${canWrite() ? `<button class="icon-btn sm" style="margin-left:auto" data-action="edit" data-kind="enquiry" data-id="${enquiry.id}" title="Edit">${icon("file")}</button>` : ""}
      </div>
    </div>`;
  }

  function bindKanban() {
    if (!canWrite()) return;
    $$("[data-enquiry-card]").forEach((card) => {
      card.addEventListener("dragstart", (event) => {
        state.dragEnquiry = Number(card.dataset.enquiryCard);
        card.classList.add("dragging");
        event.dataTransfer.effectAllowed = "move";
      });
      card.addEventListener("dragend", () => card.classList.remove("dragging"));
      card.addEventListener("click", (event) => {
        if (event.target.closest("[data-action]")) return;
        openEdit("enquiry", Number(card.dataset.enquiryCard));
      });
    });
    $$("[data-drop]").forEach((column) => {
      column.addEventListener("dragover", (event) => { event.preventDefault(); column.parentElement.classList.add("drop-target"); });
      column.addEventListener("dragleave", () => column.parentElement.classList.remove("drop-target"));
      column.addEventListener("drop", async (event) => {
        event.preventDefault();
        column.parentElement.classList.remove("drop-target");
        if (!state.dragEnquiry) return;
        const id = state.dragEnquiry;
        state.dragEnquiry = null;
        try {
          await api(`/api/enquiries/${id}`, { method: "PATCH", body: { status: column.dataset.drop } });
          toast(`Enquiry moved to ${titleCase(column.dataset.drop)}.`, "success");
          await state.listReload();
        } catch (error) {
          toast(error.message, "error");
        }
      });
    });
  }

  /* ------------------------------------------------------------------ */
  /* Follow-ups                                                         */
  /* ------------------------------------------------------------------ */
  async function renderFollowups() {
    const view = $("#view");
    view.innerHTML = `
      ${pageHeading("Follow-up queue", "Promises made to partners, tracked to completion.", canWrite() ? `<button class="btn btn-primary" data-action="new" data-kind="followup">${icon("plus")} New follow-up</button>` : "")}
      <div id="followup-stats" class="kpi-grid" style="grid-template-columns:repeat(4,minmax(0,1fr))"></div>
      <div class="toolbar">
        <div class="seg" id="followup-seg">
          <button class="active" data-scope="PENDING">Pending</button>
          <button data-scope="overdue">Overdue</button>
          <button data-scope="DONE">Completed</button>
          <button data-scope="all">All</button>
        </div>
        <span class="spacer"></span>
        <button class="icon-btn" data-action="refresh" title="Refresh">${icon("refresh")}</button>
      </div>
      <div class="card">
        <div id="followup-table" class="table-wrap"></div>
        <div id="followup-pager"></div>
      </div>`;
    const followupState = { scope: "PENDING", page: 1 };
    const load = async () => {
      const table = $("#followup-table");
      table.innerHTML = `<div class="loading-rows">${[0,1,2,3].map(() => `<div class="skeleton" style="width:80%"></div>`).join("")}</div>`;
      const params = { page: followupState.page, page_size: 12, sort: "due_at", order: "asc" };
      if (followupState.scope === "overdue") params.overdue = true;
      else if (followupState.scope !== "all") params.status = followupState.scope;
      const [summary, data] = await Promise.all([
        api("/api/followups/summary"),
        api(`/api/followups${qs(params)}`),
      ]);
      $("#followup-stats").innerHTML = [
        kpi("Pending", summary.pending, "clock", "amber", "awaiting action"),
        kpi("Overdue", summary.overdue, "alert", "rose", "past due date"),
        kpi("Due today", summary.due_today, "calendar", "indigo", "scheduled for today"),
        kpi("Completed (7d)", summary.completed_7d, "check", "green", "closed this week"),
      ].join("");
      if (!data.items.length) {
        table.innerHTML = emptyState("Nothing here", "The queue is clear for this filter.");
        $("#followup-pager").innerHTML = "";
        return;
      }
      table.innerHTML = `<table class="data"><thead><tr><th>Follow-up</th><th>Context</th><th>Owner</th><th>Due</th><th>Status</th><th></th></tr></thead><tbody>
        ${data.items.map((f) => `<tr>
          <td><span class="cell-main">${esc(titleCase(f.type))}</span><span class="cell-sub">${esc(f.notes || "No notes")}</span></td>
          <td>${esc(f.company?.name || f.college?.name || "—")}${f.enquiry_id ? `<span class="cell-sub">Enquiry #${f.enquiry_id}</span>` : ""}</td>
          <td>${esc(f.owner?.name || "Unassigned")}</td>
          <td>${esc(fmtDateTime(f.due_at))}<span class="cell-sub">${f.status === "PENDING" ? `<span class="${f.is_overdue ? "priority-URGENT" : ""}">${esc(dueLabel(f.due_at))}</span>` : ""}</span></td>
          <td>${statusBadge(f.status)}${f.is_overdue ? `<span class="cell-sub"><span class="priority-URGENT">Overdue</span></span>` : ""}</td>
          <td><div class="row-actions">
            ${f.status === "PENDING" && canWrite() ? `<button class="btn sm" data-action="complete-followup" data-id="${f.id}">${icon("check")} Done</button>` : ""}
            ${canWrite() ? `<button class="icon-btn sm" data-action="edit" data-kind="followup" data-id="${f.id}" title="Edit">${icon("file")}</button>` : ""}
          </div></td>
        </tr>`).join("")}</tbody></table>`;
      $("#followup-pager").innerHTML = paginationBar(data);
      $$("#followup-pager button[data-page]").forEach((button) => button.addEventListener("click", () => {
        if (button.disabled) return;
        followupState.page = Number(button.dataset.page);
        load().catch((e) => toast(e.message, "error"));
      }));
    };
    $$("#followup-seg button").forEach((button) => button.addEventListener("click", () => {
      $$("#followup-seg button").forEach((b) => b.classList.toggle("active", b === button));
      followupState.scope = button.dataset.scope;
      followupState.page = 1;
      load().catch((e) => toast(e.message, "error"));
    }));
    state.listReload = load;
    await load();
  }

  async function completeFollowup(id) {
    try {
      await api(`/api/followups/${id}/complete`, { method: "POST" });
      toast("Follow-up completed.", "success");
      await refreshAfterMutation();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  async function renewMou(id) {
    if (!window.confirm("Renew this MoU for 12 months? The current agreement will be closed and a successor created.")) return;
    try {
      await api(`/api/mous/${id}/renew?months=12`, { method: "POST" });
      toast("MoU renewed for 12 months.", "success");
      await refreshAfterMutation();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  /* ------------------------------------------------------------------ */
  /* Insights                                                           */
  /* ------------------------------------------------------------------ */
  async function renderInsights() {
    const [insights, health] = await Promise.all([
      api("/api/insights"),
      api("/api/relationships/health?limit=200"),
    ]);
    const view = $("#view");
    const counts = {
      critical: insights.filter((i) => i.severity === "critical").length,
      warning: insights.filter((i) => i.severity === "warning").length,
      info: insights.filter((i) => i.severity === "info").length,
      success: insights.filter((i) => i.severity === "success").length,
    };
    const avg = health.length ? Math.round(health.reduce((sum, h) => sum + h.score, 0) / health.length) : 0;
    view.innerHTML = `
      ${pageHeading("Relationship intelligence", "Deterministic signals computed from the live relationship graph.", `<button class="btn ghost" data-action="refresh">${icon("refresh")} Recompute</button>`)}
      <div class="kpi-grid">
        ${kpi("Health index", avg, "shield", "teal", `${health.filter((h) => h.grade === "STRONG").length} strong relationships`)}
        ${kpi("Critical signals", counts.critical, "alert", "rose", "act immediately")}
        ${kpi("Warnings", counts.warning, "clock", "amber", "need a nudge")}
        ${kpi("Opportunities", counts.info + counts.success, "sparkles", "indigo", "coverage & momentum")}
      </div>
      <div class="grid main-side section">
        <div class="grid" style="gap:12px">
          ${insights.length ? insights.map((insight) => `
            <div class="insight-card sev-${insight.severity}">
              <div class="ic-top">
                <span class="badge b-${insight.severity === "critical" ? "rose" : insight.severity === "warning" ? "amber" : insight.severity === "success" ? "green" : "indigo"}">${esc(insight.severity)}</span>
                <span class="ic-cat">${esc(insight.category)}</span>
                <span class="spacer" style="flex:1"></span>
                <span class="muted small">${insight.metric !== null && insight.metric !== undefined ? esc(insight.metric) : ""}</span>
              </div>
              <h3>${esc(insight.title)}</h3>
              <p>${esc(insight.detail)}</p>
              <button class="link" style="margin-top:8px" data-action="open-insight" data-entity="${esc(insight.entity || "")}" data-id="${insight.entity_id || ""}">${esc(insight.action)} →</button>
            </div>`).join("") : `<div class="card pad">${emptyState("No signals right now", "The relationship graph is calm.")}</div>`}
        </div>
        <div class="card" style="align-self:start">
          <div class="card-head"><h3>Health radar</h3><span class="muted">${health.length} companies</span></div>
          <div class="card-body tight" style="max-height:640px;overflow:auto">
            ${health.map((h) => `
              <div class="leader-row clickable" data-action="open-company" data-id="${h.company_id}">
                ${healthRing(h.score, h.grade)}
                <div class="list-main"><strong>${esc(h.company_name)}</strong><small>${esc(h.next_action)}</small></div>
                ${badge(h.tier, statusTone(h.tier))}
              </div>`).join("") || emptyState("No companies", "Add a corporate partner.")}
          </div>
        </div>
      </div>`;
  }

  async function openInsight(entity, id) {
    if (!entity || !id) { navigateTo("insights"); return; }
    if (entity === "company") return openCompany(id);
    if (entity === "college") return openCollege(id);
    if (entity === "mou") return navigateTo("mous", () => openEdit("mou", id));
    if (entity === "event") return navigateTo("events", () => openEvent(id));
    if (entity === "enquiry") return navigateTo("enquiries", () => openEdit("enquiry", id));
    if (entity === "followup") return navigateTo("followups");
    if (entity === "health") return navigateTo("insights");
  }

  /* ------------------------------------------------------------------ */
  /* Audit + Team                                                       */
  /* ------------------------------------------------------------------ */
  async function renderAudit() {
    if (!canManage()) {
      $("#view").innerHTML = `<div class="card pad">${emptyState("Restricted", "Audit trail access requires a manager role.")}</div>`;
      return;
    }
    const view = $("#view");
    view.innerHTML = `
      ${pageHeading("Audit trail", "Every mutation, login and maintenance sweep, in order.")}
      <div class="toolbar">
        <div class="search-box">${icon("search")}<input id="audit-search" placeholder="Search audit summaries…"></div>
        <select id="audit-entity" class="select"><option value="">All entities</option>${["company","college","mou","event","engagement","enquiry","followup","contact","user","system"].map((e) => `<option value="${e}">${titleCase(e)}</option>`).join("")}</select>
        <select id="audit-action" class="select"><option value="">All actions</option>${["CREATE","UPDATE","DELETE","LOGIN","LOGOUT","COMPLETE","RENEW","EXPORT","MAINTENANCE","DEACTIVATE"].map((a) => `<option value="${a}">${titleCase(a)}</option>`).join("")}</select>
        <span class="spacer"></span>
        <button class="btn sm" id="run-maintenance">${icon("shield")} Run maintenance</button>
      </div>
      <div class="card"><div id="audit-table"></div><div id="audit-pager"></div></div>`;
    const filters = { q: "", entity: "", action: "", page: 1 };
    const load = async () => {
      const table = $("#audit-table");
      table.innerHTML = `<div class="loading-rows">${[0,1,2,3].map(() => `<div class="skeleton" style="width:85%"></div>`).join("")}</div>`;
      const data = await api(`/api/audit${qs({ page: filters.page, page_size: 15, q: filters.q, entity: filters.entity, action: filters.action })}`);
      if (!data.items.length) {
        table.innerHTML = emptyState("No audit entries", "Actions will appear here.");
        $("#audit-pager").innerHTML = "";
        return;
      }
      table.innerHTML = `<div class="table-wrap"><table class="data"><thead><tr><th>When</th><th>Action</th><th>Entity</th><th>Summary</th><th>Actor</th></tr></thead><tbody>
        ${data.items.map((row) => `<tr>
          <td><span class="cell-main">${esc(fmtDateTime(row.created_at))}</span><span class="cell-sub">${esc(timeAgo(row.created_at))}</span></td>
          <td>${statusBadge(row.action)}</td>
          <td>${esc(titleCase(row.entity))}${row.entity_id ? `<span class="cell-sub">#${row.entity_id}</span>` : ""}</td>
          <td>${esc(row.summary)}</td>
          <td>${esc(row.actor_email || "system")}</td>
        </tr>`).join("")}</tbody></table></div>`;
      $("#audit-pager").innerHTML = paginationBar(data);
      $$("#audit-pager button[data-page]").forEach((button) => button.addEventListener("click", () => {
        if (button.disabled) return;
        filters.page = Number(button.dataset.page);
        load().catch((e) => toast(e.message, "error"));
      }));
    };
    $("#audit-search").addEventListener("input", debounce((event) => { filters.q = event.target.value.trim(); filters.page = 1; load().catch((e) => toast(e.message, "error")); }, 260));
    $("#audit-entity").addEventListener("change", (event) => { filters.entity = event.target.value; filters.page = 1; load().catch((e) => toast(e.message, "error")); });
    $("#audit-action").addEventListener("change", (event) => { filters.action = event.target.value; filters.page = 1; load().catch((e) => toast(e.message, "error")); });
    $("#run-maintenance").addEventListener("click", async () => {
      try {
        const result = await api("/api/admin/maintenance/run", { method: "POST" });
        toast(`Maintenance complete — ${plural(result.mous_expired, "MoU")} expired.`, "success");
        await load();
      } catch (error) { toast(error.message, "error"); }
    });
    state.listReload = load;
    await load();
  }

  async function renderTeam() {
    if (!can("ADMIN")) {
      $("#view").innerHTML = `<div class="card pad">${emptyState("Restricted", "Team management requires an administrator role.")}</div>`;
      return;
    }
    const data = await api("/api/users?page_size=100&sort=name&order=asc");
    const view = $("#view");
    view.innerHTML = `
      ${pageHeading("Team", "Roles control who can read, write and administer the relationship graph.", `<button class="btn btn-primary" data-action="new" data-kind="user">${icon("plus")} Invite user</button>`)}
      <div class="card"><div class="table-wrap"><table class="data"><thead><tr><th>User</th><th>Role</th><th>Title</th><th>Status</th><th>Last login</th><th></th></tr></thead><tbody>
        ${data.items.map((user) => `<tr>
          <td><span class="cell-main">${esc(user.name)}</span><span class="cell-sub">${esc(user.email)}</span></td>
          <td>${statusBadge(user.role)}</td>
          <td>${esc(user.title || "—")}</td>
          <td>${user.is_active ? badge("Active", "green") : badge("Disabled", "rose")}</td>
          <td>${user.last_login_at ? esc(timeAgo(user.last_login_at)) : `<span class="muted">Never</span>`}</td>
          <td><div class="row-actions">
            <button class="icon-btn sm" data-action="edit" data-kind="user" data-id="${user.id}" title="Edit">${icon("file")}</button>
            ${user.id !== state.user.id ? `<button class="icon-btn sm" data-action="toggle-user" data-id="${user.id}" title="${user.is_active ? "Deactivate" : "Activate"}">${icon(user.is_active ? "x" : "check")}</button>` : ""}
          </div></td>
        </tr>`).join("")}</tbody></table></div></div>
      <p class="muted small" style="margin-top:12px">Roles: <strong>Viewer</strong> read-only · <strong>Officer</strong> create & edit · <strong>Manager</strong> delete & audit · <strong>Admin</strong> user management.</p>`;
  }

  async function toggleUser(id) {
    if (!window.confirm("Toggle this user's active status?")) return;
    try {
      const user = await api(`/api/users/${id}`);
      await api(`/api/users/${id}`, { method: "PATCH", body: { is_active: !user.is_active } });
      toast(`User ${user.is_active ? "deactivated" : "activated"}.`, "success");
      await renderTeam();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  /* ------------------------------------------------------------------ */
  /* Command palette                                                    */
  /* ------------------------------------------------------------------ */
  function openPalette() {
    $("#palette-backdrop").hidden = false;
    $("#palette-results").innerHTML = quickPalette();
    bindQuickPalette();
    $("#palette-query").value = "";
    $("#palette-query").focus();
    state.palette.items = [];
    state.palette.selected = 0;
    document.body.style.overflow = "hidden";
  }

  function closePalette() {
    $("#palette-backdrop").hidden = true;
    document.body.style.overflow = $("#drawer").hidden && $("#modal-backdrop").hidden ? "" : "hidden";
  }

  function quickPalette() {
    const items = [
      ["dashboard", "Open dashboard", "grid"],
      ["companies", "Browse companies", "building"],
      ["colleges", "Browse colleges", "cap"],
      ["mous", "Review MoUs", "file"],
      ["events", "Upcoming events", "calendar"],
      ["followups", "Clear follow-ups", "clock"],
      ["insights", "Relationship insights", "sparkles"],
    ];
    return `<div class="palette-group">Quick navigation</div><div class="palette-quick">
      ${items.map(([route, label, iconName]) => `<button data-quick="${route}">${icon(iconName)} ${esc(label)}</button>`).join("")}
    </div>`;
  }

  function bindQuickPalette() {
    $$("[data-quick]").forEach((button) => button.addEventListener("click", () => {
      closePalette();
      navigateTo(button.dataset.quick);
    }));
  }

  const paletteSearch = debounce(async (query) => {
    if (query.length < 2) {
      $("#palette-results").innerHTML = quickPalette();
      bindQuickPalette();
      $("#palette-meta").textContent = "Type at least 2 characters";
      state.palette.items = [];
      return;
    }
    $("#palette-meta").textContent = "Searching…";
    try {
      const data = await api(`/api/search${qs({ q: query, limit: 4 })}`);
      if (query !== $("#palette-query").value.trim()) return;
      if (!data.hits.length) {
        $("#palette-results").innerHTML = `<div class="palette-empty">No matches for “${esc(query)}”. Try a company, college or MoU title.</div>`;
        $("#palette-meta").textContent = `${data.took_ms} ms`;
        return;
      }
      const groups = {};
      data.hits.forEach((hit) => { (groups[hit.kind] = groups[hit.kind] || []).push(hit); });
      let index = 0;
      const html = Object.entries(groups).map(([kind, hits]) => `
        <div class="palette-group">${esc(KIND_LABEL[kind] || kind)}</div>
        ${hits.map((hit) => {
          const current = index++;
          return `<div class="palette-item" data-hit="${current}" tabindex="0">
            <span class="pi-icon">${icon(KIND_ICON[kind] || "search")}</span>
            <span class="pi-main"><strong>${esc(hit.title)}</strong><small>${esc(hit.subtitle || "")}</small></span>
            <span class="badge b-slate">${esc(kind)}</span>
          </div>`;
        }).join("")}`).join("");
      $("#palette-results").innerHTML = html;
      state.palette.items = data.hits;
      state.palette.selected = 0;
      highlightPalette();
      $$(".palette-item").forEach((item, itemIndex) => {
        item.addEventListener("click", () => activateHit(state.palette.items[itemIndex]));
        item.addEventListener("mouseenter", () => { state.palette.selected = itemIndex; highlightPalette(); });
      });
      $("#palette-meta").textContent = `${data.hits.length} results · ${data.took_ms} ms`;
    } catch (error) {
      $("#palette-results").innerHTML = `<div class="palette-empty">${esc(error.message)}</div>`;
      $("#palette-meta").textContent = "Search failed";
    }
  }, 180);

  function highlightPalette() {
    $$(".palette-item").forEach((item, index) => item.classList.toggle("selected", index === state.palette.selected));
  }

  async function activateHit(hit) {
    if (!hit) return;
    closePalette();
    try {
      if (hit.kind === "company") return openCompany(hit.id);
      if (hit.kind === "college") return openCollege(hit.id);
      if (hit.kind === "contact") {
        const contact = await api(`/api/contacts/${hit.id}`);
        return openCompany(contact.company_id);
      }
      if (hit.kind === "mou") return navigateTo("mous", () => openEdit("mou", hit.id));
      if (hit.kind === "event") return navigateTo("events", () => openEvent(hit.id));
      if (hit.kind === "enquiry") return navigateTo("enquiries", () => openEdit("enquiry", hit.id));
      if (hit.kind === "engagement") return navigateTo("engagements", () => openEdit("engagement", hit.id));
    } catch (error) {
      toast(error.message, "error");
    }
  }

  $("#search-trigger").addEventListener("click", openPalette);
  $("#palette-backdrop").addEventListener("click", (event) => { if (event.target === $("#palette-backdrop")) closePalette(); });
  $("#palette-query").addEventListener("input", (event) => paletteSearch(event.target.value.trim()));
  $("#palette-query").addEventListener("keydown", (event) => {
    if (!state.palette.items.length) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      state.palette.selected = (state.palette.selected + 1) % state.palette.items.length;
      highlightPalette();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      state.palette.selected = (state.palette.selected - 1 + state.palette.items.length) % state.palette.items.length;
      highlightPalette();
    } else if (event.key === "Enter") {
      event.preventDefault();
      activateHit(state.palette.items[state.palette.selected]);
    }
  });

  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      if ($("#palette-backdrop").hidden) openPalette(); else closePalette();
    }
  });

  $("#menu-btn").addEventListener("click", () => $("#sidebar").classList.toggle("open"));
  $("#side-close").addEventListener("click", () => $("#sidebar").classList.remove("open"));
  $("#refresh-btn").addEventListener("click", () => renderRoute());

  /* ------------------------------------------------------------------ */
  /* Modal close wired                                                  */
  /* ------------------------------------------------------------------ */
  function closeModal() {
    $("#modal-backdrop").hidden = true;
    $("#modal-form").onsubmit = null;
    if ($("#drawer").hidden) document.body.style.overflow = "";
  }
  $("#modal-close").addEventListener("click", closeModal);
  $("#modal-cancel").addEventListener("click", closeModal);
  $("#modal-backdrop").addEventListener("click", (event) => { if (event.target === $("#modal-backdrop")) closeModal(); });

  /* ------------------------------------------------------------------ */
  /* Start                                                              */
  /* ------------------------------------------------------------------ */
  applyTheme(document.documentElement.dataset.theme || "dark", false);
  try {
    applySidebar(localStorage.getItem(SIDEBAR_KEY) === "1", false);
  } catch (_) {
    applySidebar(false, false);
  }
  $$(".theme-toggle").forEach((button) => button.addEventListener("click", toggleTheme));
  $("#collapse-btn")?.addEventListener("click", () => {
    applySidebar(!$("#app-shell").classList.contains("sidebar-collapsed"));
  });
  setupNotifications();
  boot();
})();
