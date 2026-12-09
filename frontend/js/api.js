const AUTH_PAGES = ["index.html", "register.html"];

function isAuthPage() {
  const p = location.pathname;
  return AUTH_PAGES.some((name) => p.endsWith(name)) || p === "/" || p === "";
}

function parseBody(res) {
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    return res.json().catch(() => null);
  }
  if (ct.startsWith("text/")) {
    return res.text().catch(() => null);
  }
  return Promise.resolve(null);
}

async function request(path, options = {}) {
  const res = await fetch(BACKEND_API_URL + path, {
    credentials: "same-origin",
    headers: { Accept: "application/json", ...(options.headers || {}) },
    ...options,
  });

  // 401 — сессия истекла или неверные учётные данные
  if (res.status === 401) {
    if (!isAuthPage()) location.href = "index.html";
    const err = new Error("UNAUTHORIZED");
    err.status = 401;
    throw err;
  }

  // 403 — нет доступа к чужому объекту
  if (res.status === 403) {
    location.href = "404.html";
    const err = new Error("FORBIDDEN");
    err.status = 403;
    throw err;
  }

  const body = await parseBody(res);

  if (!res.ok) {
    const code =
      (body && body.error && body.error.code) || `HTTP_${res.status}`;
    // лог без ПДн, снимков, имён, токенов и ключей
    console.warn("[api]", code, res.status);
    const err = new Error(code);
    err.status = res.status;
    err.payload = body;
    throw err;
  }
  return body;
}

function jsonBody(data) {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  };
}

export const api = {
  // --- Аутентификация -----------------------------------------------------
  login: (email, password) =>
    request("/api/auth/login", jsonBody({ email, password })),

  register: (email, password) =>
    request("/api/auth/register", jsonBody({ email, password })),

  logout: () => request("/api/auth/logout", { method: "POST" }),

  me: () => request("/api/auth/me"),

  // --- Онбординг и согласия ----------------------------------------------
  getConsents: () => request("/api/consents"),

  acceptConsents: (payload) =>
    // payload: { termsVersion, privacyVersion, disclaimerVersion, purposeAcknowledged }
    request("/api/consents", jsonBody(payload)),

  // --- Загрузка DICOM -----------------------------------------------------
  // files — File[]; onProgress(pct), onLastByte() — событие последнего байта на клиенте (T0)
  uploadSeries: (files, { onProgress, onLastByte, signal } = {}) => {
    // fetch не даёт события «последний байт» на клиенте; используем XHR
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", BACKEND_API_URL + "/api/uploads");
      xhr.withCredentials = true;
      xhr.setRequestHeader("Accept", "application/json");

      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable && onProgress) {
          onProgress(Math.round((e.loaded / e.total) * 100));
        }
      };
      xhr.upload.onload = () => {
        // отправка тела завершена — это «последний байт» на клиенте
        if (onLastByte) onLastByte();
      };
      xhr.onload = () => {
        let body = null;
        try {
          body = JSON.parse(xhr.responseText);
        } catch {
          /* ignore */
        }

        if (xhr.status >= 200 && xhr.status < 300) return resolve(body);

        if (xhr.status === 401) {
          if (!isAuthPage()) location.href = "index.html";
          return reject(
            Object.assign(new Error("UNAUTHORIZED"), { status: 401 }),
          );
        }
        if (xhr.status === 403) {
          location.href = "404.html";
          return reject(Object.assign(new Error("FORBIDDEN"), { status: 403 }));
        }

        const code =
          (body && body.error && body.error.code) || `HTTP_${xhr.status}`;
        console.warn("[api]", code, xhr.status);
        reject(
          Object.assign(new Error(code), { status: xhr.status, payload: body }),
        );
      };
      xhr.onerror = () => reject(new Error("NETWORK"));
      xhr.onabort = () => reject(new Error("ABORTED"));
      if (signal) signal.addEventListener("abort", () => xhr.abort());

      const fd = new FormData();
      for (const f of files) fd.append("files", f, f.name);
      xhr.send(fd);
    });
  },

  // Статус проверки совместимости и достаточности данных
  getUploadStatus: (uploadId) =>
    request(`/api/uploads/${encodeURIComponent(uploadId)}`),

  // --- Анализ -------------------------------------------------------------
  // Запуск анализа после успешной загрузки; возвращает { analysisId, version }
  startAnalysis: (uploadId) => request("/api/analyses", jsonBody({ uploadId })),

  // Результат по ID и версии; версия обязательна для возврата к той же версии
  getAnalysis: (id, version) =>
    request(
      `/api/analyses/${encodeURIComponent(id)}?v=${encodeURIComponent(version || "")}`,
    ),

  // --- ИИ-пояснение -------------------------------------------------------
  explain: (id, version) =>
    request(
      `/api/analyses/${encodeURIComponent(id)}/explain`,
      jsonBody({ v: version }),
    ),

  // --- Отчёты и PDF -------------------------------------------------------
  saveReport: (id, version) =>
    request("/api/reports", jsonBody({ analysisId: id, v: version })),

  getReport: (reportId) =>
    request(`/api/reports/${encodeURIComponent(reportId)}`),

  listReports: ({ cursor, limit = 20 } = {}) => {
    const q = new URLSearchParams();
    if (cursor) q.set("cursor", cursor);
    q.set("limit", String(limit));
    return request(`/api/reports?${q.toString()}`);
  },

  // PDF отдаётся сервером с проверкой владельца; для <a href> без fetch
  pdfUrl: (reportId) =>
    `${BACKEND_API_URL}/api/reports/${encodeURIComponent(reportId)}/pdf`,

  // --- История исследований ----------------------------------------------
  listAnalyses: ({ cursor, limit = 20 } = {}) => {
    const q = new URLSearchParams();
    if (cursor) q.set("cursor", cursor);
    q.set("limit", String(limit));
    return request(`/api/analyses?${q.toString()}`);
  },
};
