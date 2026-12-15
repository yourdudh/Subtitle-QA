/**
 * Pengaturan pemeriksaan bawaan.
 * Nilai ini mengikuti pedoman umum subtitle (misalnya Netflix/BBC).
 */
export const DEFAULT_SETTINGS = Object.freeze({
  maxCharsPerLine: 42, // karakter per baris
  maxLines: 2, // baris per subtitle
  maxCps: 20, // karakter per detik (kecepatan baca)
  minDurationMs: 1000, // durasi tampil minimum
  maxDurationMs: 7000, // durasi tampil maksimum
  glossary: [], // [{ preferred: 'email', variants: ['e-mail', 'surel'] }]
});

/** Menggabungkan pengaturan pengguna dengan bawaan dan memastikan angkanya masuk akal. */
export function normalizeSettings(input = {}) {
  const s = { ...DEFAULT_SETTINGS, ...input };
  const num = (v, fallback, min, max) => {
    const n = Number(v);
    if (!Number.isFinite(n)) return fallback;
    return Math.min(max, Math.max(min, n));
  };
  return {
    maxCharsPerLine: Math.round(num(s.maxCharsPerLine, DEFAULT_SETTINGS.maxCharsPerLine, 10, 200)),
    maxLines: Math.round(num(s.maxLines, DEFAULT_SETTINGS.maxLines, 1, 10)),
    maxCps: num(s.maxCps, DEFAULT_SETTINGS.maxCps, 5, 100),
    minDurationMs: Math.round(num(s.minDurationMs, DEFAULT_SETTINGS.minDurationMs, 0, 60000)),
    maxDurationMs: Math.round(num(s.maxDurationMs, DEFAULT_SETTINGS.maxDurationMs, 1000, 600000)),
    glossary: Array.isArray(s.glossary) ? s.glossary : [],
  };
}
