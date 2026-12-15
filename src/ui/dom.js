/** Fungsi bantu kecil untuk tampilan. */

/** Wajib dipakai sebelum memasukkan teks pengguna ke HTML (mencegah XSS). */
export function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

/** Menampilkan pesan singkat di pojok layar. */
export function showToast(message, { warn = false, duration = 3500 } = {}) {
  const box = document.getElementById('toasts');
  if (!box) return;
  const el = document.createElement('div');
  el.className = `toast${warn ? ' toast--warn' : ''}`;
  el.textContent = message;
  box.appendChild(el);
  setTimeout(() => el.remove(), duration);
}

/** Menjalankan fungsi setelah pengguna berhenti mengetik selama `wait` ms. */
export function debounce(fn, wait = 250) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
}

/** Mengunduh teks sebagai file tanpa server. */
export function downloadText(content, fileName, mime = 'text/plain') {
  const blob = new Blob([content], { type: `${mime};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = fileName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
