export function setFieldError(input, errEl, message) {
  if (message) {
    errEl.textContent = message;
    errEl.hidden = false;
    input.setAttribute("aria-invalid", "true");
  } else {
    errEl.hidden = true;
    errEl.textContent = "";
    input.removeAttribute("aria-invalid");
  }
}

export function setFormError(el, message) {
  if (message) {
    el.textContent = message;
    el.hidden = false;
  } else {
    el.textContent = "";
    el.hidden = true;
  }
}

export function validateEmail(input, errEl) {
  const v = input.value.trim();
  if (!v) {
    setFieldError(input, errEl, "Укажите электронную почту");
    return false;
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v)) {
    setFieldError(input, errEl, "Некорректный адрес");
    return false;
  }
  setFieldError(input, errEl, null);
  return true;
}

export function validatePassword(
  input,
  errEl,
  { required = true, min = 8 } = {},
) {
  const v = input.value;
  if (required && !v) {
    setFieldError(input, errEl, "Укажите пароль");
    return false;
  }
  if (v && v.length < min) {
    setFieldError(input, errEl, `Не менее ${min} символов`);
    return false;
  }
  setFieldError(input, errEl, null);
  return true;
}

export function bindPasswordToggles(root = document) {
  root.querySelectorAll(".pw-toggle").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = document.getElementById(btn.dataset.for);
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-pressed", String(show));
      btn.textContent = show ? "Скрыть" : "Показать";
      btn.setAttribute(
        "aria-label",
        show ? "Скрыть пароль" : "Показать пароль",
      );
      input.focus();
    });
  });
}

export function announce(msg) {
  const live = document.getElementById("liveStatus");
  if (!live) return;
  live.textContent = "";
  setTimeout(() => {
    live.textContent = msg;
  }, 30);
}
