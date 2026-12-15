/** Mengubah data masalah menjadi teks yang bisa dibaca pengguna (sesuai bahasa). */
import { formatTimestamp } from '../core/index.js';
import { t, has, getLanguage } from '../i18n/index.js';

function numberFormat(digits = 2) {
  return new Intl.NumberFormat(getLanguage() === 'id' ? 'id-ID' : 'en-US', {
    maximumFractionDigits: digits,
  });
}

export function formatNumber(n, digits = 2) {
  return numberFormat(digits).format(n);
}

export function formatSeconds(ms) {
  const value = formatNumber(ms / 1000);
  return getLanguage() === 'id' ? `${value} dtk` : `${value} s`;
}

export function formatTime(ms, format) {
  return formatTimestamp(ms, format);
}

const REWRAP_TYPES = new Set(['too_many_lines', 'line_too_long']);

/**
 * @returns {{ title, desc, suggestion, preview, manual }}
 *   suggestion = teks saran jika ada perbaikan otomatis
 *   preview    = teks hasil (untuk susun ulang baris)
 *   manual     = petunjuk jika harus diperbaiki manual
 */
export function describeIssue(issue, format) {
  const raw = issue.params || {};
  const p = { ...raw };
  if (raw.newStart != null) p.newStart = formatTime(raw.newStart, format);
  if (raw.newEnd != null) p.newEnd = formatTime(raw.newEnd, format);
  if (raw.overlapMs != null) p.overlap = formatSeconds(raw.overlapMs);
  if (raw.durationMs != null) p.duration = formatSeconds(raw.durationMs);
  if (raw.minMs != null) p.min = formatSeconds(raw.minMs);
  if (raw.maxMs != null) p.max = formatSeconds(raw.maxMs);
  if (raw.cps != null) p.cps = formatNumber(raw.cps, 1);

  const base = `issue.${issue.type}`;
  const out = {
    title: t(`${base}.title`, p),
    desc: t(`${base}.desc`, p),
    suggestion: null,
    preview: null,
    manual: null,
  };

  if (issue.fix) {
    out.suggestion = t(raw.action ? `${base}.fix.${raw.action}` : `${base}.fix`, p);
    if (REWRAP_TYPES.has(issue.type)) out.preview = raw.newText;
  } else if (has(`${base}.manual`)) {
    out.manual = t(`${base}.manual`, p);
  }
  return out;
}
