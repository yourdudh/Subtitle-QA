/**
 * Terjemahan sederhana (Indonesia / English).
 * Untuk menambah bahasa baru: buat file seperti en.js lalu daftarkan di LANGUAGES.
 */
import id from './id.js';
import en from './en.js';

export const LANGUAGES = { id, en };
const STORAGE_KEY = 'subtitle-qa:lang';

let current = 'id';
const listeners = new Set();

/** Mengambil teks berdasarkan kunci, lalu mengganti {param} dengan nilainya. */
export function t(key, params = {}) {
  const dict = LANGUAGES[current] || LANGUAGES.id;
  const template = dict[key] ?? LANGUAGES.id[key] ?? key;
  return template.replace(/\{(\w+)\}/g, (match, name) =>
    params[name] !== undefined && params[name] !== null ? String(params[name]) : match,
  );
}

/** true jika kunci terjemahan tersedia. */
export function has(key) {
  return key in (LANGUAGES[current] || {}) || key in LANGUAGES.id;
}

export function getLanguage() {
  return current;
}

export function setLanguage(lang) {
  if (!LANGUAGES[lang]) return;
  current = lang;
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    /* localStorage bisa diblokir; tidak masalah */
  }
  if (typeof document !== 'undefined') document.documentElement.lang = lang;
  listeners.forEach((fn) => fn(lang));
}

export function onLanguageChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/** Memilih bahasa awal: pilihan tersimpan, lalu bahasa browser, lalu Indonesia. */
export function initLanguage() {
  let lang = 'id';
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved && LANGUAGES[saved]) lang = saved;
    else if (typeof navigator !== 'undefined' && /^en\b/i.test(navigator.language || '')) lang = 'en';
  } catch {
    /* abaikan */
  }
  setLanguage(lang);
}

/** Mengisi semua elemen HTML yang punya atribut data-i18n. */
export function translateStatic(root = document) {
  root.querySelectorAll('[data-i18n]').forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  root.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
    el.placeholder = t(el.dataset.i18nPlaceholder);
  });
  root.querySelectorAll('[data-i18n-title]').forEach((el) => {
    el.title = t(el.dataset.i18nTitle);
    el.setAttribute('aria-label', t(el.dataset.i18nTitle));
  });
}
