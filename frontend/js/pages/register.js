import { api } from "../api.js";
import { setSession, isAuthed } from "../auth.js";
import {
  validateEmail,
  validatePassword,
  setFieldError,
  setFormError,
  bindPasswordToggles,
  announce,
} from "../forms.js";

if (isAuthed()) location.replace("history.html");

bindPasswordToggles();

const form = document.getElementById("registerForm");
const submit = document.getElementById("regSubmit");
const formErr = document.getElementById("regFormErr");

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  setFormError(formErr, null);

  const email = document.getElementById("regEmail");
  const p1 = document.getElementById("regPassword");
  const p2 = document.getElementById("regPassword2");

  const okEmail = validateEmail(email, document.getElementById("regEmailErr"));
  const okP1 = validatePassword(p1, document.getElementById("regPasswordErr"));
  const okP2 = validatePassword(p2, document.getElementById("regPassword2Err"));

  let okMatch = true;
  if (p1.value && p2.value && p1.value !== p2.value) {
    setFieldError(
      p2,
      document.getElementById("regPassword2Err"),
      "Пароли не совпадают",
    );
    okMatch = false;
  }
  if (!(okEmail & okP1 & okP2 & okMatch)) return;

  submit.disabled = true;
  submit.textContent = "Регистрация…";
  try {
    const res = await api.register(email.value.trim(), p1.value);
    setSession(res);
    announce("Регистрация выполнена");
    location.assign("onboarding.html");
  } catch (err) {
    const msg =
      err.status === 409
        ? "Пользователь с такой почтой уже существует"
        : "Не удалось зарегистрироваться. Попробуйте позже.";
    setFormError(formErr, msg);
    announce(msg);
  } finally {
    submit.disabled = false;
    submit.textContent = "Зарегистрироваться";
  }
});
