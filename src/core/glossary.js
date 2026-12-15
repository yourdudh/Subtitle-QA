/**
 * Glosarium: daftar istilah yang benar dan variasi yang harus diganti.
 * Ini pemeriksaan lokal berbasis aturan (bukan AI).
 *
 * Format teks (satu istilah per baris):
 *   istilah yang benar: variasi1, variasi2
 * Contoh:
 *   email: e-mail, surel
 *   log in: login, log-in
 */

/** Mengubah teks glosarium menjadi daftar { preferred, variants }. */
export function parseGlossary(text) {
  const entries = [];
  for (const rawLine of String(text ?? '').split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) continue;
    const colon = line.indexOf(':');
    if (colon <= 0) continue;
    const preferred = line.slice(0, colon).trim();
    const variants = line
      .slice(colon + 1)
      .split(',')
      .map((v) => v.trim())
      .filter((v) => v && v.toLowerCase() !== preferred.toLowerCase());
    if (preferred && variants.length) entries.push({ preferred, variants });
  }
  return entries;
}

function escapeRegExp(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/** Regex yang mencari variasi sebagai kata utuh (tidak di tengah kata lain). */
export function variantRegex(variant) {
  return new RegExp(`(?<![\\p{L}\\p{N}])${escapeRegExp(variant)}(?![\\p{L}\\p{N}])`, 'giu');
}

/** Menghitung berapa kali variasi muncul di teks. */
export function countVariant(text, variant) {
  return (String(text).match(variantRegex(variant)) || []).length;
}

/** Mengganti variasi dengan istilah yang benar, mempertahankan huruf besar di awal. */
export function replaceVariant(text, variant, preferred) {
  return String(text).replace(variantRegex(variant), (match) => {
    const startsUpper = match[0] !== match[0].toLowerCase();
    return startsUpper ? preferred[0].toUpperCase() + preferred.slice(1) : preferred;
  });
}
