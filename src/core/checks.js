/**
 * Pemeriksaan subtitle (lokal, tanpa AI, tanpa internet).
 *
 * analyze(doc, settings) mengembalikan daftar masalah (issue):
 * {
 *   id: string,              // id unik masalah
 *   type: string,            // jenis masalah, misalnya 'overlap'
 *   severity: 'error' | 'warning' | 'info',
 *   cueId: number|null,      // subtitle yang bermasalah (null = masalah tingkat file)
 *   cueNumber: number|null,  // posisi subtitle (1, 2, 3, ...)
 *   line: number|null,       // nomor baris di file asli
 *   start: number|null,      // waktu mulai (ms)
 *   end: number|null,        // waktu selesai (ms)
 *   params: object,          // data tambahan untuk pesan & saran
 *   fix: { safe: boolean } | null   // null = harus diperbaiki manual
 * }
 *
 * Teks pesan TIDAK dibuat di sini agar modul ini bisa dipakai di backend/MCP
 * dan diterjemahkan ke bahasa apa pun. Pesan dibuat di src/i18n.
 */
import { normalizeSettings } from './settings.js';
import { planFix, hasValidTiming } from './fixes.js';
import {
  splitLines,
  visibleLength,
  readingChars,
  isVisiblyEmpty,
  hasWhitespaceProblem,
} from './text.js';
import { countVariant } from './glossary.js';

export const SEVERITY_ORDER = { error: 0, warning: 1, info: 2 };

/** Daftar semua jenis masalah dan tingkat keparahannya. */
export const ISSUE_TYPES = {
  no_cues: 'error',
  vtt_header_missing: 'error',
  timing_missing: 'error',
  timing_invalid: 'error',
  end_before_start: 'error',
  order: 'error',
  overlap: 'error',
  timestamp_format: 'warning',
  missing_blank_line: 'warning',
  empty_text: 'warning',
  line_too_long: 'warning',
  too_many_lines: 'warning',
  reading_speed: 'warning',
  duration_short: 'warning',
  duration_long: 'warning',
  glossary_term: 'warning',
  whitespace: 'info',
  srt_numbering: 'info',
};

export function analyze(doc, settings = {}) {
  const s = normalizeSettings(settings);
  const issues = [];

  const add = (type, cueIndex, params = {}, key = '') => {
    const cue = cueIndex == null ? null : doc.cues[cueIndex];
    const plan = planFix(doc, type, cueIndex, s, params);
    issues.push({
      id: `${type}:${cue ? cue.id : 'doc'}${key ? ':' + key : ''}`,
      type,
      severity: ISSUE_TYPES[type],
      cueId: cue ? cue.id : null,
      cueNumber: cueIndex == null ? null : cueIndex + 1,
      line: cue ? cue.line : (params.line ?? null),
      start: cue ? cue.start : null,
      end: cue ? cue.end : null,
      params: { ...params, ...(plan ? plan.preview : {}) },
      fix: plan ? { safe: plan.safe } : null,
    });
  };

  // ----- masalah tingkat file -----
  if (doc.format === 'vtt' && doc.headerMissing) add('vtt_header_missing', null, { line: 1 });
  if (doc.cues.length === 0) add('no_cues', null, { line: 1 });

  // ----- masalah per subtitle -----
  let lastStart = -Infinity;
  let prevTimed = null; // subtitle sebelumnya yang waktunya valid

  doc.cues.forEach((cue, i) => {
    // 1) Waktu
    if (cue.timingStatus === 'missing') {
      add('timing_missing', i);
    } else if (cue.timingStatus === 'invalid') {
      add('timing_invalid', i, { raw: cue.rawTiming });
    } else if (hasValidTiming(cue)) {
      if (cue.flags.timestampFormat) add('timestamp_format', i, { raw: cue.flags.timestampFormat });
      if (cue.flags.missingBlankLine) add('missing_blank_line', i);

      if (cue.end <= cue.start) {
        add('end_before_start', i);
      } else {
        if (cue.start < lastStart) {
          add('order', i);
        } else if (prevTimed && cue.start < prevTimed.cue.end) {
          add('overlap', i, {
            prevNumber: prevTimed.index + 1,
            overlapMs: prevTimed.cue.end - cue.start,
          });
        }

        const duration = cue.end - cue.start;
        if (duration < s.minDurationMs) {
          add('duration_short', i, { durationMs: duration, minMs: s.minDurationMs });
        } else if (duration > s.maxDurationMs) {
          add('duration_long', i, { durationMs: duration, maxMs: s.maxDurationMs });
        }

        const chars = readingChars(cue.text);
        if (chars > 0) {
          const cps = chars / (duration / 1000);
          if (cps > s.maxCps) {
            add('reading_speed', i, { cps: Math.round(cps * 10) / 10, max: s.maxCps, chars });
          }
        }
        prevTimed = { cue, index: i };
      }
      lastStart = Math.max(lastStart, cue.start);
    }

    // 2) Teks (subtitle tanpa waktu sudah dilaporkan di atas)
    if (cue.timingStatus === 'missing') return;

    if (isVisiblyEmpty(cue.text)) {
      add('empty_text', i);
      return;
    }

    if (hasWhitespaceProblem(cue.text)) add('whitespace', i);

    const lines = splitLines(cue.text);
    if (lines.length > s.maxLines) {
      add('too_many_lines', i, { count: lines.length, max: s.maxLines });
    }

    let longest = 0;
    let longestLine = 0;
    lines.forEach((line, n) => {
      const len = visibleLength(line.trim());
      if (len > longest) {
        longest = len;
        longestLine = n + 1;
      }
    });
    if (longest > s.maxCharsPerLine) {
      add('line_too_long', i, { length: longest, max: s.maxCharsPerLine, lineInCue: longestLine });
    }

    for (const entry of s.glossary) {
      for (const variant of entry.variants) {
        const count = countVariant(cue.text, variant);
        if (count > 0) {
          add('glossary_term', i, { variant, preferred: entry.preferred, count }, variant);
        }
      }
    }
  });

  // Info nomor urut ditaruh paling akhir karena paling tidak penting.
  if (doc.format === 'srt') {
    const wrong = doc.cues.filter((c, i) => c.index !== i + 1);
    if (wrong.length) add('srt_numbering', null, { count: wrong.length, line: wrong[0].line });
  }

  return issues;
}

/** Menghitung jumlah masalah per tingkat keparahan. */
export function summarize(issues) {
  const out = { error: 0, warning: 0, info: 0, total: issues.length, fixable: 0, safeFixable: 0 };
  for (const issue of issues) {
    out[issue.severity]++;
    if (issue.fix) out.fixable++;
    if (issue.fix && issue.fix.safe) out.safeFixable++;
  }
  return out;
}
