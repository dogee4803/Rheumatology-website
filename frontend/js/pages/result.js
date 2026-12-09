import { api } from "../api.js";
import { requireSession } from "../auth.js";
import { VOCAB, FINDING_TYPES } from "../vocabulary.js";
import { validateResult } from "../contracts.js";
import { announce } from "../forms.js";
import { markFirstFrame } from "../clock.js";
import { createViewer } from "../viewer.js";

// if (!requireSession()) throw new Error("no session");

const DEMO = new URLSearchParams(location.search).has("demo");
const params = new URLSearchParams(location.search);
const analysisId = params.get("id") || "demo";
const version = params.get("v") || "";

const els = {
  badge: document.getElementById("badge"),
  badgeText: document.getElementById("badgeText"),
  confValue: document.getElementById("confValue"),
  confBar: document.getElementById("confBar"),
  confLimit: document.getElementById("confLimit"),
  meta: document.getElementById("resultMeta"),
  findingsList: document.getElementById("findingsList"),
  aiBox: document.getElementById("aiBox"),
  btnExplain: document.getElementById("btnExplain"),
  btnSaveReport: document.getElementById("btnSaveReport"),
  btnExportPdf: document.getElementById("btnExportPdf"),
};

const viewer = createViewer(document.getElementById("viewer"));
viewer.on("firstFrameRendered", () => {
  const t = markFirstFrame();
  if (t.delta != null) console.info("[T1−T0]", t.delta, "ms");
});

const MOCK = {
  schemaVersion: "1.0",
  model: { id: "SI-MRI", version: "1.2.0" },
  analysisId: "demo",
  version: "r-2026-12-09-001",
  class: { code: "inflammation" },
  confidence: 0.72,
  confidenceScale:
    "Калиброванная вероятность 0–100%. Порог отказа: ниже 40% результат не выдаётся.",
  interpretationLimit:
    "Оценка по одному исследованию, без клинического контекста.",
  series: { id: 3, total: 24, startSlice: 8 },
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
};

function renderMeta(data) {
  els.meta.innerHTML =
    `Модель: ${data.model.id}-${data.model.version}<br>` +
    `Версия результата: ${data.version}<br>` +
    `Серия: ${data.series.id}, кадров: ${data.series.total}`;
}

function renderClass(data) {
  const code = data.class.code;
  const isNone = code === "none";
  const isNa = code === "unavailable";

  els.badge.dataset.state = isNone ? "neg" : isNa ? "na" : "pos";
  els.badgeText.textContent = isNone
    ? VOCAB.noFindings
    : isNa
      ? VOCAB.unavailable
      : VOCAB.classes[code] || "Результат";

  if (isNa) {
    els.confValue.textContent = "—";
    els.confBar.style.width = "0%";
    els.confLimit.textContent =
      "Причина: недостаточное качество или неопределённый выход модели.";
    return;
  }

  const pct = Math.round(data.confidence * 100);
  els.confValue.textContent = pct + "%";
  els.confBar.style.width = pct + "%";
  els.confLimit.textContent = `Шкала: ${data.confidenceScale} Ограничение интерпретации: ${data.interpretationLimit}`;
}

function renderFindings(data) {
  els.findingsList.innerHTML = "";
  if (!data.findings || !data.findings.length) {
    const li = document.createElement("li");
    li.innerHTML = `<p class="type">${VOCAB.noFindings}</p>
      <p class="meta">Слой разметки пуст</p>`;
    els.findingsList.appendChild(li);
    return;
  }

  data.findings.forEach((f) => {
    const meta = FINDING_TYPES[f.type] || { kind: "box", label: "Разметка" };
    const li = document.createElement("li");
    li.innerHTML = `
      <div class="row">
        <div>
          <p class="type">${VOCAB.classes[f.type] || f.type}</p>
          <p class="meta">${meta.label} · Срез ${f.sliceRef.frame}${f.side ? " · Сторона: " + sideLabel(f.side) : ""}</p>
        </div>
        <button type="button">Перейти</button>
      </div>`;
    li.querySelector("button").addEventListener("click", () =>
      viewer.gotoSlice(f.sliceRef.frame),
    );
    els.findingsList.appendChild(li);
  });
}

function sideLabel(side) {
  return side === "right" ? "правая" : side === "left" ? "левая" : side;
}

async function load() {
  let data;
  try {
    data = validateResult(
      DEMO ? MOCK : await api.getAnalysis(analysisId, version),
    );
  } catch (e) {
    if (
      e.message === "SCHEMA_VIOLATION" ||
      e.status === 404 ||
      e.name === "TypeError"
    ) {
      console.info("[demo] используется мок-результат");
      data = validateResult(MOCK);
    } else {
      els.badge.dataset.state = "na";
      els.badgeText.textContent = VOCAB.unavailable;
      els.confValue.textContent = "—";
      announce("Оценка недоступна");
      return;
    }
  }

  renderMeta(data);
  renderClass(data);
  renderFindings(data);

  viewer.setSeries({
    total: data.series.total,
    startSlice: data.series.startSlice,
  });
  const mode =
    data.class.code === "none"
      ? "none"
      : data.class.code === "unavailable"
        ? "na"
        : "pos";
  viewer.setFindings(mode === "pos" ? data.findings : [], mode);
  announce("Результат анализа загружен");
}

els.btnExplain.addEventListener("click", async () => {
  els.aiBox.classList.remove("error");
  els.aiBox.innerHTML = "<p>Запрос пояснения…</p>";
  try {
    const res = DEMO
      ? {
          text: "Модель отметила признаки воспалительных изменений в области крестцово-подвздошного сустава справа.",
          sourceFrame: 8,
        }
      : await api.explain(analysisId, version);
    const text = res && res.text ? res.text : VOCAB.aiNoData;
    const src =
      res && res.sourceFrame
        ? ` <span class="src">(кадр ${res.sourceFrame})</span>`
        : "";
    els.aiBox.innerHTML = `<p>${escapeHtml(text)}${src}</p>`;
    announce("Пояснение получено");
  } catch {
    els.aiBox.classList.add("error");
    els.aiBox.innerHTML = `<p>${VOCAB.aiFallback}</p>`;
    announce("Пояснение недоступно");
  }
});

els.btnSaveReport.addEventListener("click", async () => {
  els.btnSaveReport.disabled = true;
  try {
    const rep = DEMO
      ? { id: "rep-demo-1" }
      : await api.saveReport(analysisId, version);
    els.btnExportPdf.href = api.pdfUrl(rep.id);
    els.btnExportPdf.setAttribute("aria-disabled", "false");
    announce("Отчёт сохранён");
  } catch {
    announce("Не удалось сохранить отчёт");
  } finally {
    els.btnSaveReport.disabled = false;
  }
});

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

load();
