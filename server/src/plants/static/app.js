"use strict";

const REFRESH_MS = 3000;
const status = document.getElementById("status");
const flash = document.getElementById("flash");

function editing() {
  const el = document.activeElement;
  return el && status.contains(el) && (el.tagName === "INPUT" || el.tagName === "SELECT");
}

async function refresh() {
  if (editing() || document.hidden) return;
  try {
    const resp = await fetch("/status");
    if (resp.ok) status.innerHTML = await resp.text();
  } catch {
    // Keep the last state; the next tick retries.
  }
}

function show(message, ok) {
  flash.textContent = message;
  flash.className = ok ? "ok" : "error";
  clearTimeout(show.timer);
  show.timer = setTimeout(() => { flash.textContent = ""; flash.className = ""; }, 6000);
}

async function send(form) {
  const body = new FormData(form);
  const box = form.querySelector("input[type=checkbox]");
  if (box) body.set(box.name, box.checked ? "true" : "false");
  try {
    const resp = await fetch(form.dataset.post, {
      method: "POST",
      body,
      headers: { "X-Plants": "1" },
    });
    const data = await resp.json().catch(() => ({ message: resp.statusText }));
    show(data.message || (resp.ok ? "Done" : "Failed"), resp.ok);
  } catch {
    show("Could not reach the server", false);
  }
  if (document.activeElement) document.activeElement.blur();
  setTimeout(refresh, 500);
}

status.addEventListener("submit", (event) => {
  const form = event.target.closest("form[data-post]");
  if (!form) return;
  event.preventDefault();
  send(form);
});

status.addEventListener("change", (event) => {
  if (event.target.matches("[data-autosubmit]")) send(event.target.form);
});

setInterval(refresh, REFRESH_MS);
document.addEventListener("visibilitychange", refresh);
