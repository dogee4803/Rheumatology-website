import { announce } from "../forms.js";

// Версия и дата документа должны совпадать с теми, что уходят в acceptConsents.
const DOC = {
  version: "privacy-2026-12-01",
  date: "2026-12-01",
};

function fmtDate(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("ru-RU", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
}

const versionEl = document.getElementById("docVersion");
const versionInline = document.getElementById("docVersionInline");
const dateEl = document.getElementById("docDate");

if (versionEl) versionEl.textContent = DOC.version;
if (versionInline) versionInline.textContent = DOC.version;
if (dateEl) dateEl.textContent = fmtDate(DOC.date);

// Подсветка активного раздела в содержании при прокрутке
const sections = Array.from(document.querySelectorAll(".doc-section"));
const tocLinks = Array.from(document.querySelectorAll(".toc a"));

if ("IntersectionObserver" in window && sections.length) {
  const map = new Map();
  tocLinks.forEach((a) => map.set(a.getAttribute("href").slice(1), a));

  const io = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        const link = map.get(entry.target.id);
        if (!link) return;
        if (entry.isIntersecting) {
          tocLinks.forEach((a) => a.removeAttribute("aria-current"));
          link.setAttribute("aria-current", "true");
        }
      });
    },
    { rootMargin: "-20% 0px -70% 0px", threshold: 0 },
  );

  sections.forEach((s) => io.observe(s));
}

// Плавная прокрутка к якорю с учётом sticky-хедера
tocLinks.forEach((a) => {
  a.addEventListener("click", (e) => {
    const id = a.getAttribute("href").slice(1);
    const target = document.getElementById(id);
    if (!target) return;
    e.preventDefault();
    target.scrollIntoView({ behavior: "smooth", block: "start" });
    history.replaceState(null, "", "#" + id);
    target.setAttribute("tabindex", "-1");
    target.focus({ preventScroll: true });
  });
});

announce("Политика обработки персональных данных открыта");
