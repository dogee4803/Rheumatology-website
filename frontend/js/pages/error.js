import { isAuthed } from "../auth.js";
import { announce } from "../forms.js";

// Режим страницы: ?reason=forbidden — нет доступа, иначе — не найдено.
const params = new URLSearchParams(location.search);
const reason = params.get("reason") || "";
const forbidden = reason === "forbidden" || params.has("403");

const els = {
  code: document.getElementById("errCode"),
  title: document.getElementById("errTitle"),
  text: document.getElementById("errText"),
  btnHome: document.getElementById("btnHome"),
  btnLogin: document.getElementById("btnLogin"),
};

if (forbidden) {
  els.code.textContent = "403";
  els.code.dataset.kind = "forbidden";
  els.title.textContent = "Нет доступа";
  els.text.textContent =
    "У вас нет прав на этот объект. Если это ваш отчёт или файл, войдите под нужной учётной записью или обратитесь в поддержку.";
  document.title = "Нет доступа — МРТ сакроилеит";
} else {
  els.code.textContent = "404";
  els.title.textContent = "Страница не найдена";
  els.text.textContent =
    "Возможно, адрес указан неверно или страница была перемещена.";
  document.title = "Страница не найдена — МРТ сакроилеит";
}

// Кнопки зависят от состояния сессии: залогинен — в кабинет, иначе — на вход.
if (isAuthed()) {
  els.btnHome.hidden = false;
  els.btnLogin.hidden = true;
} else {
  els.btnHome.hidden = true;
  els.btnLogin.hidden = false;
}

announce(forbidden ? "Нет доступа" : "Страница не найдена");
