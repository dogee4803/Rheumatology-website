import { requireSession } from "../auth.js";
import { api } from "../api.js";
import { markUploadStart, markUploaded } from "../clock.js";
import { announce } from "../forms.js";

// if (!requireSession()) throw new Error("no session");

const ALLOWED_EXT = [".dcm", ".dicom", ".ima"];
const MAX_SIZE = 500 * 1024 * 1024; // 500 МБ на файл
const DEMO = new URLSearchParams(location.search).has("demo");

const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("fileInput");
const filesBox = document.getElementById("filesBox");
const fileList = document.getElementById("fileList");
const btnClear = document.getElementById("btnClear");
const progressBox = document.getElementById("progressBox");
const progressBar = document.getElementById("progressBar");
const progressPct = document.getElementById("progressPct");
const progressLabel = document.getElementById("progressLabel");
const stateBox = document.getElementById("stateBox");
const stateText = document.getElementById("stateText");
const stateReason = document.getElementById("stateReason");
const formErr = document.getElementById("formErr");
const btnAnalyze = document.getElementById("btnAnalyze");
const actionHint = document.getElementById("actionHint");

let files = [];
let uploadId = null;
let uploadReady = false;
let analysisStarted = false;

function fmtSize(bytes) {
  if (bytes < 1024) return bytes + " Б";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " КБ";
  if (bytes < 1024 * 1024 * 1024)
    return (bytes / 1024 / 1024).toFixed(1) + " МБ";
  return (bytes / 1024 / 1024 / 1024).toFixed(2) + " ГБ";
}

function isAllowed(file) {
  const name = file.name.toLowerCase();
  return ALLOWED_EXT.some((ext) => name.endsWith(ext));
}

function setFormError(msg) {
  if (msg) {
    formErr.textContent = msg;
    formErr.hidden = false;
  } else {
    formErr.textContent = "";
    formErr.hidden = true;
  }
}

function showState(kind, text, reason) {
  stateBox.hidden = false;
  stateBox.className = "state " + kind;
  stateText.textContent = text;
  if (reason) {
    stateReason.textContent = reason;
    stateReason.hidden = false;
  } else {
    stateReason.textContent = "";
    stateReason.hidden = true;
  }
}

function hideState() {
  stateBox.hidden = true;
}

function renderFiles() {
  filesBox.hidden = files.length === 0;
  fileList.innerHTML = "";
  files.forEach((f, i) => {
    const li = document.createElement("li");
    const allowed = isAllowed(f) && f.size <= MAX_SIZE;
    li.innerHTML = `
      <span class="name">${escapeHtml(f.name)}</span>
      <span class="size">${fmtSize(f.size)}</span>
      ${allowed ? "" : `<span class="bad">${!isAllowed(f) ? "не DICOM" : "слишком большой"}</span>`}
    `;
    const rm = document.createElement("button");
    rm.type = "button";
    rm.textContent = "Убрать";
    rm.addEventListener("click", () => {
      files.splice(i, 1);
      resetUploadState();
      renderFiles();
      syncButtons();
    });
    li.appendChild(rm);
    fileList.appendChild(li);
  });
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

function resetUploadState() {
  uploadId = null;
  uploadReady = false;
  analysisStarted = false;
  progressBox.hidden = true;
  progressBar.value = 0;
  progressPct.textContent = "0%";
  hideState();
}

function syncButtons() {
  const valid =
    files.length > 0 && files.every((f) => isAllowed(f) && f.size <= MAX_SIZE);
  btnAnalyze.disabled = !(valid && uploadReady) || analysisStarted;
  actionHint.textContent = !files.length
    ? "Сначала выберите файлы исследования."
    : !valid
      ? "Уберите неподходящие файлы, чтобы продолжить."
      : uploadReady
        ? "Данных достаточно. Можно начинать анализ."
        : "Проверяем совместимость и достаточность данных…";
}

function addFiles(list) {
  setFormError(null);
  const incoming = Array.from(list);
  const merged = [...files, ...incoming];
  // защита от дублей по имени+размеру
  const seen = new Set();
  files = merged.filter((f) => {
    const key = f.name + ":" + f.size;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
  resetUploadState();
  renderFiles();
  syncButtons();
  if (files.length) {
    showState("warn", "Файлы выбраны. Загрузка начнётся автоматически.");
    startUpload();
  }
}

// --- Загрузка с фиксацией T0 ---------------------------------------------
async function startUpload() {
  if (!files.length) return;
  setFormError(null);
  hideState();
  progressBox.hidden = false;
  progressLabel.textContent = "Загрузка файлов…";

  // T0 — старт отправки; фактическое событие последнего байта фиксируем ниже
  markUploadStart();

  try {
    if (DEMO) {
      await demoUpload();
    } else {
      const res = await api.uploadSeries(files, {
        onLastByte: () => {
          // Событие передачи последнего байта на клиенте — T0 по ТЗ 7.1
          markUploaded();
        },
        onProgress: (pct) => {
          progressBar.value = pct;
          progressPct.textContent = Math.round(pct) + "%";
        },
      });
      uploadId = res.uploadId;
      await pollStatus();
    }
  } catch (e) {
    progressBox.hidden = true;
    showState(
      "err",
      "Не удалось загрузить файлы",
      "Проверьте соединение и повторите попытку.",
    );
    announce("Ошибка загрузки");
    syncButtons();
  }
}

async function pollStatus() {
  progressLabel.textContent = "Проверка совместимости и достаточности данных…";
  for (let i = 0; i < 30; i++) {
    const st = DEMO ? await demoStatus() : await api.getUploadStatus(uploadId);
    if (st.status === "ready" && st.enough) {
      uploadReady = true;
      showState("ok", "Данных достаточно для анализа.", st.reason || "");
      announce("Данных достаточно, можно начинать анализ");
      syncButtons();
      return;
    }
    if (st.status === "rejected" || st.status === "error") {
      uploadReady = false;
      showState(
        "err",
        "Данных недостаточно для анализа",
        st.reason || "Проверьте набор файлов.",
      );
      announce("Данных недостаточно для анализа");
      syncButtons();
      return;
    }
    await new Promise((r) => setTimeout(r, 400));
  }
  uploadReady = false;
  showState(
    "warn",
    "Проверка занимает больше времени, чем обычно",
    "Попробуйте повторить позже.",
  );
  syncButtons();
}

// --- Анализ --------------------------------------------------------------
btnAnalyze.addEventListener("click", async () => {
  if (btnAnalyze.disabled) return;
  analysisStarted = true;
  btnAnalyze.disabled = true;
  btnAnalyze.textContent = "Запуск анализа…";
  setFormError(null);
  try {
    const res = DEMO
      ? { analysisId: "demo", version: "r-2026-12-09-001" }
      : await api.startAnalysis(uploadId);
    announce("Анализ запущен");
    location.assign(
      `result.html?id=${encodeURIComponent(res.analysisId)}&v=${encodeURIComponent(res.version)}`,
    );
  } catch (e) {
    analysisStarted = false;
    btnAnalyze.textContent = "Начать анализ";
    showState("err", "Не удалось запустить анализ", "Повторите попытку.");
    announce("Ошибка запуска анализа");
    syncButtons();
  }
});

// --- Выбор файлов --------------------------------------------------------
dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    fileInput.click();
  }
});
fileInput.addEventListener("change", (e) => addFiles(e.target.files));

["dragenter", "dragover"].forEach((ev) =>
  dropzone.addEventListener(ev, (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  }),
);
["dragleave", "drop"].forEach((ev) =>
  dropzone.addEventListener(ev, (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
  }),
);
dropzone.addEventListener("drop", (e) => {
  if (e.dataTransfer && e.dataTransfer.files) addFiles(e.dataTransfer.files);
});

btnClear.addEventListener("click", () => {
  files = [];
  fileInput.value = "";
  resetUploadState();
  renderFiles();
  syncButtons();
  announce("Список файлов очищен");
});

// --- Демо без бэкенда ----------------------------------------------------
function demoUpload() {
  return new Promise((resolve) => {
    let pct = 0;
    const t = setInterval(() => {
      pct = Math.min(100, pct + 20);
      progressBar.value = pct;
      progressPct.textContent = pct + "%";
      if (pct >= 100) {
        clearInterval(t);
        markUploaded(); // T0 — последний байт
        uploadId = "demo-upload";
        resolve({ uploadId });
      }
    }, 200);
  });
}
function demoStatus() {
  return new Promise((resolve) =>
    setTimeout(
      () =>
        resolve({
          status: "ready",
          enough: true,
          reason: "Синтетический набор, 24 кадра, серия 3.",
        }),
      400,
    ),
  );
}

syncButtons();
