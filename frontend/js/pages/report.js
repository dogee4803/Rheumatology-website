import { api } from "../api.js";
import { requireSession } from "../auth.js";
import { VOCAB, FINDING_TYPES } from "../vocabulary.js";
import { validateReport } from "../contracts.js";
import { announce } from "../forms.js";

// if (!requireSession()) throw new Error("no session");

const DEMO = new URLSearchParams(location.search).has("demo");
const reportId = new URLSearchParams(location.search).get("rid") || "";

const els = {
  repSub: document.getElementById("repSub"),
  badge: document.getElementById("badge"),
  badgeText: document.getElementById("badgeText"),
  confValue: document.getElementById("confValue"),
  confBar: document.getElementById("confBar"),
  confLimit: document.getElementById("confLimit"),
  factAnalysis: document.getElementById("factAnalysis"),
  factDate: document.getElementById("factDate"),
  factVersion: document.getElementById("factVersion"),
  factModel: document.getElementById("factModel"),
  factReport: document.getElementById("factReport"),
  content: document.getElementById("content"),
  findingsBlock: document.getElementById("findingsBlock"),
  findingsList: document.getElementById("findingsList"),
  framesBox: document.getElementById("framesBox"),
  aiBlock: document.getElementById("aiBlock"),
  aiBox: document.getElementById("aiBox"),
  state: document.getElementById("stateBox"),
  stateText: document.getElementById("stateText"),
  formErr: document.getElementById("formErr"),
  btnBackResult: document.getElementById("btnBackResult"),
  btnPdf: document.getElementById("btnPdf"),
};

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

const CLASS_STATE = {
  inflammation: { state: "pos", text: VOCAB.classes.inflammation },
  erosion: { state: "pos", text: VOCAB.classes.erosion },
  none: { state: "neg", text: VOCAB.noFindings },
  unavailable: { state: "na", text: VOCAB.unavailable },
};

function sideLabel(side) {
  return side === "right" ? "правая" : side === "left" ? "левая" : side;
}

function renderSummary(rep) {
  const cls = CLASS_STATE[rep.class.code] || {
    state: "pos",
    text: "Результат",
  };
  els.badge.dataset.state = cls.state;
  els.badgeText.textContent = cls.text;

  if (rep.class.code === "unavailable") {
    els.confValue.textContent = "—";
    els.confBar.style.width = "0%";
    els.confLimit.textContent =
      "Оценка недоступна: недостаточное качество или неопределённый выход модели.";
    return;
  }

  const pct = Math.round((rep.confidence || 0) * 100);
  els.confValue.textContent = pct + "%";
  els.confBar.style.width = pct + "%";
  els.confLimit.textContent = `Шкала: ${rep.confidenceScale || "—"}. Ограничение интерпретации: ${rep.interpretationLimit || "—"}.`;
}

function renderFacts(rep) {
  els.factAnalysis.textContent = rep.analysisId || "—";
  els.factDate.textContent = fmtDate(rep.date);
  els.factVersion.textContent = rep.version || "—";
  els.factModel.textContent = rep.model
    ? `${rep.model.id}-${rep.model.version}`
    : "—";
  els.factReport.textContent = rep.id || "—";

  els.repSub.textContent = `Сохранён ${fmtDate(rep.date)} · версия ${rep.version || "—"}`;

  // Возврат к той же версии результата
  const q = new URLSearchParams({ id: rep.analysisId });
  if (rep.version) q.set("v", rep.version);
  els.btnBackResult.href = `result.html?${q.toString()}`;
  els.btnBackResult.setAttribute("aria-disabled", "false");

  // PDF доступен только владельцу; сервер проверяет доступ при скачивании
  els.btnPdf.href = api.pdfUrl(rep.id);
  els.btnPdf.setAttribute("aria-disabled", "false");
}

function renderFindings(rep) {
  els.findingsList.innerHTML = "";
  const findings = Array.isArray(rep.findings) ? rep.findings : [];

  if (!findings.length) {
    const li = document.createElement("li");
    li.innerHTML = `<p class="type">${VOCAB.noFindings}</p>
      <p class="meta">Слой разметки пуст</p>`;
    els.findingsList.appendChild(li);
    els.findingsBlock.hidden = false;
    return;
  }

  findings.forEach((f) => {
    const meta = FINDING_TYPES[f.type] || { kind: "box", label: "Разметка" };
    const li = document.createElement("li");
    li.innerHTML = `
      <p class="type">${VOCAB.classes[f.type] || f.type}</p>
      <p class="meta">${meta.label} · Серия ${f.sliceRef.series}, кадр ${f.sliceRef.frame}${f.side ? " · Сторона: " + sideLabel(f.side) : ""}</p>`;
    els.findingsList.appendChild(li);
  });

  els.findingsBlock.hidden = false;
  renderFrames(rep, findings);
}

// Подписанные кадры: хотя бы один на каждый тип и сторону находки
function renderFrames(rep, findings) {
  els.framesBox.innerHTML = "";
  const seen = new Set();
  const unique = [];

  findings.forEach((f) => {
    const key = `${f.type}:${f.side || "na"}:${f.sliceRef.series}:${f.sliceRef.frame}`;
    if (seen.has(key)) return;
    seen.add(key);
    unique.push(f);
  });

  unique.forEach((f, idx) => {
    const fig = document.createElement("figure");
    fig.className = "frame";

    const canvas = document.createElement("canvas");
    canvas.width = 320;
    canvas.height = 220;
    canvas.setAttribute("role", "img");
    canvas.setAttribute(
      "aria-label",
      `${VOCAB.classes[f.type] || f.type}, серия ${f.sliceRef.series}, кадр ${f.sliceRef.frame}${f.side ? ", сторона " + sideLabel(f.side) : ""}`,
    );

    drawFrame(canvas, f);

    const cap = document.createElement("figcaption");
    cap.innerHTML = `<b>${VOCAB.classes[f.type] || f.type}</b><br>
      Серия ${f.sliceRef.series}, кадр ${f.sliceRef.frame}${f.side ? " · " + sideLabel(f.side) : ""}`;

    fig.appendChild(canvas);
    fig.appendChild(cap);
    els.framesBox.appendChild(fig);
  });
}

function drawFrame(canvas, f) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width,
    h = canvas.height;

  const g = ctx.createRadialGradient(
    w * 0.5,
    h * 0.45,
    30,
    w * 0.5,
    h * 0.5,
    w * 0.7,
  );
  g.addColorStop(0, "#2a2f3a");
  g.addColorStop(1, "#0a0c10");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, w, h);

  ctx.strokeStyle = "rgba(200,210,225,.25)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.ellipse(w / 2, h / 2, 90, 64, 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.beginPath();
  ctx.ellipse(w / 2, h / 2, 64, 44, 0, 0, Math.PI * 2);
  ctx.stroke();

  if (f.type === "inflammation" && f.geometry && f.geometry.kind === "mask") {
    ctx.beginPath();
    ctx.ellipse(w / 2 - 30, h / 2 - 14, 22, 15, -0.3, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(210,153,34,.30)";
    ctx.fill();
    ctx.strokeStyle = "#d29922";
    ctx.lineWidth = 2.5;
    ctx.stroke();
  }
  if (f.type === "erosion" && f.geometry && f.geometry.kind === "box") {
    ctx.setLineDash([6, 4]);
    ctx.strokeStyle = "#4c8dff";
    ctx.lineWidth = 2.5;
    ctx.strokeRect(w / 2 + 18, h / 2 + 6, 44, 32);
    ctx.setLineDash([]);
  }

  ctx.fillStyle = "rgba(255,255,255,.55)";
  ctx.font = "10px system-ui, sans-serif";
  ctx.fillText("R", 8, h / 2 + 3);
  ctx.fillText("L", w - 14, h / 2 + 3);
}

function renderAi(rep) {
  els.aiBox.classList.remove("empty");
  if (rep.explanation && rep.explanation.text) {
    const src = rep.explanation.sourceFrame
      ? ` <span class="src">(кадр ${rep.explanation.sourceFrame})</span>`
      : "";
    els.aiBox.innerHTML = `<p>${escapeHtml(rep.explanation.text)}${src}</p>`;
  } else {
    els.aiBox.classList.add("empty");
    els.aiBox.innerHTML = `<p>${VOCAB.aiNoData}</p>`;
  }
  els.aiBlock.hidden = false;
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

// --- Мок для демо --------------------------------------------------------
const MOCK = {
  schemaVersion: "1.0",
  id: "rep-demo-1",
  analysisId: "demo",
  version: "r-2026-12-09-001",
  date: "2026-12-09T10:15:00+03:00",
  model: { id: "SI-MRI", version: "1.2.0" },
  class: { code: "inflammation" },
  confidence: 0.72,
  confidenceScale:
    "Калиброванная вероятность 0–100%. Порог отказа: ниже 40% результат не выдаётся",
  interpretationLimit:
    "Оценка по одному исследованию, без клинического контекста",
  findings: [
    {
      type: "inflammation",
      side: "right",
      sliceRef: { series: 3, frame: 8 },
      geometry: { kind: "mask", frame: 8 },
    },
    {
      type: "erosion",
      side: "right",
      sliceRef: { series: 3, frame: 8 },
      geometry: { kind: "box", frame: 8 },
    },
  ],
  explanation: {
    text: "Модель отметила признаки воспалительных изменений в области крестцово-подвздошного сустава справа.",
    sourceFrame: 8,
  },
};

async function load() {
  showState("warn", "Загрузка отчёта…");
  let rep;
  try {
    rep = validateReport(DEMO ? MOCK : await api.getReport(reportId));
  } catch (e) {
    if (e.message === "SCHEMA_VIOLATION" || e.status === 404) {
      showState("err", "Отчёт не найден или недоступен.");
      announce("Отчёт не найден");
      return;
    }
    showState("err", "Не удалось загрузить отчёт. Попробуйте позже.");
    setError("Ошибка загрузки отчёта.");
    announce("Ошибка загрузки отчёта");
    return;
  }

  showState(null, null);
  els.content.hidden = false;

  renderSummary(rep);
  renderFacts(rep);
  renderFindings(rep);
  renderAi(rep);

  announce("Отчёт загружен");
}

load();
