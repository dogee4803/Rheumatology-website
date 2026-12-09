import { api } from "../api.js";
import { requireSession, setOnboarded, logout } from "../auth.js";
import { setFormError, announce } from "../forms.js";

// На этой странице онбординг ещё не пройден — не требуем его, иначе цикл редиректов.
// if (!requireSession({ requireOnboarding: false }))
//   throw new Error("no session");

// Уже прошёл онбординг — дальше по флоу.
if (sessionStorage.getItem("onboarded") === "true") {
  location.replace("upload.html");
}

document.getElementById("btnLogout").addEventListener("click", logout);

const form = document.getElementById("consentForm");
const btnContinue = document.getElementById("btnContinue");
const formErr = document.getElementById("consentErr");
const checks = ["cbTerms", "cbPrivacy", "cbPurpose", "cbFirstUpload"].map(
  (id) => document.getElementById(id),
);

function allChecked() {
  return checks.every((c) => c.checked);
}

function syncButton() {
  btnContinue.disabled = !allChecked();
}

checks.forEach((c) => c.addEventListener("change", syncButton));
syncButton();

// Версии документов должны совпадать с теми, что зафиксированы на сервере.
// Источник версий — конфиг или ответ /api/consents; здесь — заглушка для прототипа.
const DOC_VERSIONS = {
  termsVersion: "terms-2026-12-01",
  privacyVersion: "privacy-2026-12-01",
  disclaimerVersion: "disclaimer-2026-12-01",
};

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  setFormError(formErr, null);

  if (!allChecked()) {
    setFormError(formErr, "Подтвердите все пункты, чтобы продолжить");
    announce("Подтвердите все пункты");
    return;
  }

  btnContinue.disabled = true;
  btnContinue.textContent = "Сохранение…";

  try {
    await api.acceptConsents({
      ...DOC_VERSIONS,
      purposeAcknowledged: true,
    });
    setOnboarded(true);
    announce("Согласия сохранены");
    location.assign("upload.html");
  } catch (err) {
    const msg =
      err.status === 400
        ? "Не удалось сохранить согласия. Проверьте подтверждения."
        : "Не удалось сохранить согласия. Попробуйте позже.";
    setFormError(formErr, msg);
    announce(msg);
  } finally {
    btnContinue.disabled = !allChecked();
    btnContinue.textContent = "Продолжить к загрузке";
  }
});
