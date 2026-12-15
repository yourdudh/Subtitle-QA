/**
 * Pintu masuk modul inti Subtitle QA.
 *
 * Semua kode di folder core/ adalah JavaScript murni: tidak memakai DOM,
 * browser, atau internet. Artinya kode ini bisa dipakai ulang di:
 *   - aplikasi web (sekarang)
 *   - backend Node.js (nanti)
 *   - MCP server (nanti)
 */
import { analyze } from './checks.js';
import { applyAllSafeFixes as applyAllSafeFixesWith } from './fixes.js';

export { parseSubtitle, detectFormat } from './parser.js';
export { analyze, summarize, ISSUE_TYPES, SEVERITY_ORDER } from './checks.js';
export { applyFix, cloneDoc, FIX_PRIORITY } from './fixes.js';
export { serialize } from './serializer.js';
export { decodeSubtitleBuffer } from './decode.js';
export { parseTimestamp, formatTimestamp } from './time.js';
export { parseGlossary } from './glossary.js';
export { DEFAULT_SETTINGS, normalizeSettings } from './settings.js';
export { visibleLength, readingChars, rewrap } from './text.js';

/** Menerapkan semua perbaikan yang aman. */
export function applyAllSafeFixes(doc, settings) {
  return applyAllSafeFixesWith(doc, settings, analyze);
}
