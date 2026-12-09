import { api } from "../api.js";
import { requireSession, logout } from "../auth.js";
import { announce } from "../forms.js";

// if (!requireSession()) throw new Error("no session");

const DEMO = new URLSearchParams(location.search).has("demo");

const els = {
  list: document.getElementById("studyList"),
  count: document.getElementById("listCount"),
  empty: document.getElementById("emptyBox"),
  state: document.getElementById("stateBox"),
  stateText: document.getElementById("stateText"),
  more: document.getElementById("moreBox"),
  btnMore: document.getElementById("btnMore"),
  formErr: document.getElementById("formErr"),
  btnLogout: document.getElementById("btnLogout"),
};

let cursor = null;
let loading = false;

els.btnLogout.addEventListener("click", () => logout());

function setError(msg) {
  if (msg) {
    els.formErr.textContent = msg;
    els.formErr.hidden = false;
  } else {
    els.formErr.textContent = "";
    els.formErr.hidden = true;
  }
}

function showState(kind, text) {
  if (!text) {
    els.state.hidden = true;
    return;
  }
  els.state.hidden = false;
  els.state.className = "state " + kind;
  els.stateText.textContent = text;
}

function fmtDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString("ru-RU", {
    day: "2-digit",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

const STATUS = {
  processing: { kind: "processing", label: "Обработка" },
  ready: { kind: "ready", label: "Готово" },
  failed: { kind: "failed", label: "Ошибка" },
};

const CLASS = {
  inflammation: { kind: "pos", label: "Признаки воспалительных изменений" },
  erosion: { kind: "pos", label: "Возможная костная эрозия" },
  none: { kind: "neg", label: "Целевых признаков не найдено" },
  unavailable: { kind: "failed", label: "Оценка недоступна" },
};

function pill(kind, label) {
  return `<span class="pill" data-kind="${kind}"><span class="dot" aria-hidden="true"></span>${label}</span>`;
}

function renderItem(item) {
  const li = document.createElement("li");
  li.className = "study";

  const st = STATUS[item.status] || { kind: "processing", label: "Обработка" };
  const cls = item.classCode ? CLASS[item.classCode] : null;

  const actions = [];
  if (item.status === "ready") {
    const q = new URLSearchParams({ id: item.id });
    if (item.version) q.set("v", item.version);
    actions.push(
      `<a class="btn primary" href="result.html?${q.toString()}">Открыть результат</a>`,
    );
    if (item.reportId) {
      actions.push(
        `<a class="btn" href="report.html?rid=${encodeURIComponent(item.reportId)}">Отчёт</a>`,
      );
    }
  } else if (item.status === "failed") {
    actions.push(`<a class="btn" href="upload.html">Загрузить заново</a>`);
  }

  li.innerHTML = `
    <div class="study-main">
      <p class="study-date">${fmtDate(item.date)}</p>
      <p class="study-title">МРТ крестцово-подвздошных суставов</p>
      <p class="study-meta">
        ${pill(st.kind, st.label)}
        ${cls ? pill(cls.kind, cls.label) : ""}
        ${item.modelVersion ? `<span>Модель: ${escapeHtml(item.modelVersion)}</span>` : ""}
      </p>
    </div>
    <div class="study-actions">${actions.join("")}</div>
  `;
  return li;
}

function escapeHtml(s) {
  return String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      })[c],
  );
}

function updateCount(total) {
  els.count.textContent = total ? `Всего: ${total}` : "";
}

async function loadPage({ reset = false } = {}) {
  if (loading) return;
  loading = true;
  setError(null);
  showState("warn", reset ? "Загрузка исследований…" : null);
  els.btnMore.disabled = true;

  try {
    const data = DEMO
      ? demoPage(cursor)
      : await api.listAnalyses({ cursor, limit: 20 });

    if (reset) els.list.innerHTML = "";
    const items = (data && data.items) || [];
    items.forEach((item) => els.list.appendChild(renderItem(item)));

    const total = els.list.children.length;
    updateCount(total);

    cursor = data && data.nextCursor ? data.nextCursor : null;
    els.more.hidden = !cursor;
    els.empty.hidden = total > 0;
    showState(null, null);
    announce(total ? `Загружено исследований: ${total}` : "Исследований нет");
  } catch (e) {
    showState("err", "Не удалось загрузить историю. Попробуйте позже.");
    setError("Ошибка загрузки списка исследований.");
    announce("Ошибка загрузки истории");
  } finally {
    loading = false;
    els.btnMore.disabled = false;
  }
}

els.btnMore.addEventListener("click", () => loadPage({ reset: false }));

// --- Демо без бэкенда ----------------------------------------------------
const DEMO_ITEMS = [
  {
    id: "demo",
    version: "r-2026-12-09-001",
    date: "2026-12-09T10:15:00+03:00",
    status: "ready",
    classCode: "inflammation",
    modelVersion: "SI-MRI-1.2.0",
    reportId: "rep-demo-1",
  },
  {
    id: "demo-2",
    version: "r-2026-11-28-001",
    date: "2026-11-28T18:40:00+03:00",
    status: "ready",
    classCode: "none",
    modelVersion: "SI-MRI-1.2.0",
  },
  {
    id: "demo-3",
    version: "r-2026-11-20-001",
    date: "2026-11-20T09:05:00+03:00",
    status: "processing",
    modelVersion: "SI-MRI-1.2.0",
  },
  {
    id: "demo-4",
    version: "r-2026-11-11-001",
    date: "2026-11-11T13:22:00+03:00",
    status: "failed",
    modelVersion: "SI-MRI-1.2.0",
  },
];

function demoPage(after) {
  // одна «страница» в демо; пагинация не нужна
  return after
    ? { items: [], nextCursor: null }
    : { items: DEMO_ITEMS, nextCursor: null };
}

loadPage({ reset: true });
