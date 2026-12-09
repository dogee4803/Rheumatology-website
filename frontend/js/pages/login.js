import { api } from "../api.js";
import { setSession, isAuthed } from "../auth.js";
import {
  validateEmail,
  validatePassword,
  setFormError,
  bindPasswordToggles,
  announce,
} from "../forms.js";

if (isAuthed()) location.replace("history.html");

bindPasswordToggles();

const form = document.getElementById("loginForm");
const submit = document.getElementById("loginSubmit");
const formErr = document.getElementById("loginFormErr");

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  setFormError(formErr, null);

  const email = document.getElementById("loginEmail");
  const password = document.getElementById("loginPassword");

  const ok =
    validateEmail(email, document.getElementById("loginEmailErr")) &
    validatePassword(password, document.getElementById("loginPasswordErr"));
  if (!ok) return;

  submit.disabled = true;
  submit.textContent = "Вход…";
  try {
    const res = await api.login(email.value.trim(), password.value);
    setSession(res);
    announce("Вход выполнен");
    location.assign(res.onboarded ? "history.html" : "onboarding.html");
  } catch (err) {
    const msg =
      err.status === 401
        ? "Неверная почта или пароль"
        : "Не удалось войти. Попробуйте позже.";
    setFormError(formErr, msg);
    announce(msg);
    password.focus();
  } finally {
    submit.disabled = false;
    submit.textContent = "Войти";
  }
});
