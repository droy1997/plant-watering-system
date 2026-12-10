"use strict";

const REFRESH_MS = 3000;
const SAVE_DELAY_MS = 600;
const status = document.getElementById("status");
const flash = document.getElementById("flash");
let pending = 0;
const queued = new Set();

function editing() {
  const el = document.activeElement;
  return el && status.contains(el) && (el.tagName === "INPUT" || el.tagName === "SELECT");
}

function setOpen(id, open) {
  const panel = document.getElementById(id);
  const toggle = status.querySelector(`[data-toggle="${id}"]`);
  if (!panel || !toggle) return;
  panel.hidden = !open;
  toggle.setAttribute("aria-expanded", String(open));
}

async function refresh() {
  if (editing() || pending || queued.size || document.hidden) return;
  try {
    const resp = await fetch("/status");
    if (!resp.ok) return;
    // Keep open plant panels open across the swap.
    const open = [...status.querySelectorAll(".panel:not([hidden])")].map((p) => p.id);
    status.innerHTML = await resp.text();
    open.forEach((id) => setOpen(id, true));
  } catch {
    // Keep the last state; the next tick retries.
  }
}

function show(message, ok) {
  flash.textContent = message;
  flash.className = ok ? "ok" : "error";
  clearTimeout(show.timer);
  show.timer = setTimeout(() => { flash.textContent = ""; flash.className = ""; }, 4000);
}

async function send(form, url) {
  const body = new FormData(form);
  const box = form.querySelector("input[type=checkbox]");
  if (box) body.set(box.name, box.checked ? "true" : "false");
  pending++;
  try {
    const resp = await fetch(url, { method: "POST", body, headers: { "X-Plants": "1" } });
    const data = await resp.json().catch(() => ({ message: resp.statusText }));
    show(data.message || (resp.ok ? "Done" : "Failed"), resp.ok);
  } catch {
    show("Could not reach the server", false);
  } finally {
    pending--;
  }
  setTimeout(refresh, 400);
}

// Settings save on their own shortly after a change.
function saveSoon(form) {
  clearTimeout(form.saveTimer);
  queued.add(form);
  form.saveTimer = setTimeout(() => {
    queued.delete(form);
    send(form, form.dataset.post);
  }, SAVE_DELAY_MS);
}

status.addEventListener("submit", (event) => {
  const form = event.target.closest("form[data-post]");
  if (!form) return;
  event.preventDefault();
  // In a setting, Enter just leaves the field; leaving it saves.
  if (form.querySelector("[data-autosubmit]")) {
    if (document.activeElement) document.activeElement.blur();
    return;
  }
  send(form, form.dataset.post);
});

status.addEventListener("change", (event) => {
  const el = event.target;
  if (!el.matches("[data-autosubmit]")) return;
  if (!el.checkValidity()) {
    show(el.validationMessage, false);
    return;
  }
  saveSoon(el.form);
});

status.addEventListener("click", (event) => {
  const toggle = event.target.closest("[data-toggle]");
  if (toggle) {
    setOpen(toggle.dataset.toggle, toggle.getAttribute("aria-expanded") !== "true");
    return;
  }
  const step = event.target.closest("[data-step]");
  if (step) {
    const input = step.form.querySelector("input[type=number]");
    const value = (parseFloat(input.value) || 0) + parseFloat(step.dataset.step);
    input.value = Math.min(parseFloat(input.max), Math.max(parseFloat(input.min), value));
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }
});

setInterval(refresh, REFRESH_MS);
document.addEventListener("visibilitychange", refresh);
