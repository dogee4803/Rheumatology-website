import { api } from "./api.js";

const KEY_SESSION = "session";
const KEY_USER = "user";
const KEY_ONBOARDED = "onboarded";

export function setSession(res) {
  sessionStorage.setItem(KEY_SESSION, "active");
  if (res && res.user) {
    sessionStorage.setItem(KEY_USER, JSON.stringify(res.user));
  }
  if (res && typeof res.onboarded === "boolean") {
    sessionStorage.setItem(KEY_ONBOARDED, String(res.onboarded));
  }
}

export function clearSession() {
  sessionStorage.removeItem(KEY_SESSION);
  sessionStorage.removeItem(KEY_USER);
  sessionStorage.removeItem(KEY_ONBOARDED);
}

export function isAuthed() {
  return sessionStorage.getItem(KEY_SESSION) === "active";
}

export function isOnboarded() {
  return sessionStorage.getItem(KEY_ONBOARDED) === "true";
}

export function setOnboarded(v) {
  sessionStorage.setItem(KEY_ONBOARDED, String(Boolean(v)));
}

export function getUser() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY_USER) || "null");
  } catch {
    return null;
  }
}

// Guard для защищённых страниц.
// Если сессии нет — на вход. Если онбординг не пройден — на онбординг.
export function requireSession({ requireOnboarding = true } = {}) {
  if (!isAuthed()) {
    location.replace("index.html");
    return false;
  }
  if (requireOnboarding && !isOnboarded()) {
    location.replace("onboarding.html");
    return false;
  }
  return true;
}

// Выход: сообщаем серверу, чистим локальную сессию, возвращаемся на вход.
export async function logout() {
  try {
    await api.logout();
  } catch {
    /* сеть/сессия уже неактуальны */
  }
  clearSession();
  location.assign("index.html");
}
