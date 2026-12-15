/**
 * Perbaikan otomatis.
 *
 * Setiap jenis masalah punya "planner". Planner melihat dokumen saat ini lalu
 * mengembalikan rencana perbaikan:
 *   { safe: boolean, preview: {...}, run: () => void }
 * atau null jika tidak ada perbaikan otomatis (pengguna harus memperbaiki manual).
 *
 * - safe = true  → aman diterapkan otomatis lewat "Perbaiki semua".
 * - safe = false → hanya perkiraan; pengguna harus menerapkannya satu per satu.
 * - run()        → mengubah dokumen. Hanya dipanggil pada salinan dokumen.
 *
 * Planner yang sama dipakai oleh pemeriksaan (untuk menampilkan saran) dan oleh
 * perbaikan (untuk menerapkan saran), sehingga keduanya selalu konsisten.
 */
import { isDialogue, readingChars, rewrap, cleanWhitespace } from './text.js';
import { replaceVariant } from './glossary.js';
import { normalizeSettings } from './settings.js';

// ---------- fungsi bantu ----------

export function hasValidTiming(cue) {
  return cue.timingStatus === 'ok' && cue.start != null && cue.end != null;
}

export function isTimed(cue) {
  return hasValidTiming(cue) && cue.end > cue.start;
}

export function prevTimedIndex(cues, i) {
  for (let k = i - 1; k >= 0; k--) if (isTimed(cues[k])) return k;
  return -1;
}

export function nextTimedIndex(cues, i) {
  for (let k = i + 1; k < cues.length; k++) if (hasValidTiming(cues[k])) return k;
  return -1;
}

/** Durasi ideal berdasarkan panjang teks dan kecepatan baca. */
export function idealDuration(text, s) {
  const byReading = Math.ceil((readingChars(text) * 1000) / s.maxCps);
  return Math.min(s.maxDurationMs, Math.max(s.minDurationMs, byReading));
}

export function cloneDoc(doc) {
  return structuredClone(doc);
}

function removeCue(doc, i) {
  doc.cues.splice(i, 1);
}

/** Menghitung perkiraan waktu untuk subtitle yang waktunya rusak/hilang. */
function estimateTiming(doc, i, s) {
  const cue = doc.cues[i];
  const p = prevTimedIndex(doc.cues, i);
  const n = nextTimedIndex(doc.cues, i);
  const prevEnd = p >= 0 ? doc.cues[p].end : 0;
  const nextStart = n >= 0 ? doc.cues[n].start : Infinity;
  const ideal = idealDuration(cue.text, s);

  let start = cue.start;
  let end = cue.end;
  if (start == null && end == null) {
    start = prevEnd;
    end = Math.min(start + ideal, nextStart);
  } else if (start == null) {
    start = Math.max(prevEnd, end - ideal);
  } else {
    end = Math.min(start + ideal, nextStart);
  }
  if (!(end > start)) return null;
  return { start, end };
}

// ---------- planner per jenis masalah ----------

export const PLANNERS = {
  vtt_header_missing(doc) {
    return { safe: true, preview: {}, run: () => (doc.headerMissing = false) };
  },

  srt_numbering(doc) {
    return {
      safe: true,
      preview: {},
      run: () => doc.cues.forEach((c, i) => (c.index = i + 1)),
    };
  },

  timing_missing(doc, i) {
    const cue = doc.cues[i];
    if (readingChars(cue.text) === 0) {
      return { safe: true, preview: { action: 'delete' }, run: () => removeCue(doc, i) };
    }
    if (i === 0) return null;
    const prev = doc.cues[i - 1];
    return {
      safe: false,
      preview: { action: 'merge', prevNumber: i },
      run: () => {
        prev.text = prev.text ? `${prev.text}\n${cue.text}` : cue.text;
        removeCue(doc, i);
      },
    };
  },

  timing_invalid(doc, i, s) {
    const est = estimateTiming(doc, i, s);
    if (!est) return null;
    const cue = doc.cues[i];
    return {
      safe: false,
      preview: { newStart: est.start, newEnd: est.end },
      run: () => {
        cue.start = est.start;
        cue.end = est.end;
        cue.timingStatus = 'ok';
        cue.rawTiming = null;
        delete cue.flags.timestampFormat;
      },
    };
  },

  timestamp_format(doc, i) {
    const cue = doc.cues[i];
    return { safe: true, preview: {}, run: () => delete cue.flags.timestampFormat };
  },

  missing_blank_line(doc, i) {
    const cue = doc.cues[i];
    return { safe: true, preview: {}, run: () => delete cue.flags.missingBlankLine };
  },

  end_before_start(doc, i, s) {
    const cue = doc.cues[i];
    const n = nextTimedIndex(doc.cues, i);
    const nextStart = n >= 0 ? doc.cues[n].start : Infinity;
    const end = Math.min(cue.start + idealDuration(cue.text, s), nextStart);
    if (!(end > cue.start)) return null;
    return { safe: false, preview: { newEnd: end }, run: () => (cue.end = end) };
  },

  order(doc) {
    return {
      safe: true,
      preview: {},
      run: () => {
        // Subtitle tanpa waktu ikut posisi subtitle sebelumnya.
        let lastKey = -1;
        const keyed = doc.cues.map((cue, pos) => {
          if (hasValidTiming(cue)) lastKey = cue.start;
          return { cue, key: hasValidTiming(cue) ? cue.start : lastKey, pos };
        });
        keyed.sort((a, b) => a.key - b.key || a.pos - b.pos);
        doc.cues = keyed.map((k) => k.cue);
      },
    };
  },

  overlap(doc, i) {
    const cue = doc.cues[i];
    const p = prevTimedIndex(doc.cues, i);
    if (p < 0) return null;
    const prev = doc.cues[p];
    if (!(cue.start < prev.end) || cue.start <= prev.start) return null;
    // Jika subtitle ini seluruhnya berada di dalam subtitle sebelumnya,
    // memotong subtitle sebelumnya akan menghilangkan sebagian waktunya → perlu ditinjau.
    const contained = cue.end <= prev.end;
    return {
      safe: !contained,
      preview: { newEnd: cue.start, prevNumber: p + 1 },
      run: () => (prev.end = cue.start),
    };
  },

  duration_short(doc, i, s) {
    const cue = doc.cues[i];
    const newEnd = cue.start + s.minDurationMs;
    const n = nextTimedIndex(doc.cues, i);
    if (n >= 0 && newEnd > doc.cues[n].start) return null;
    return { safe: true, preview: { newEnd }, run: () => (cue.end = newEnd) };
  },

  reading_speed(doc, i, s) {
    const cue = doc.cues[i];
    const needed = Math.ceil((readingChars(cue.text) * 1000) / s.maxCps);
    const newEnd = cue.start + needed;
    if (needed > s.maxDurationMs) return null;
    const n = nextTimedIndex(doc.cues, i);
    if (n >= 0 && newEnd > doc.cues[n].start) return null;
    return { safe: true, preview: { newEnd }, run: () => (cue.end = newEnd) };
  },

  empty_text(doc, i) {
    return { safe: true, preview: {}, run: () => removeCue(doc, i) };
  },

  whitespace(doc, i) {
    const cue = doc.cues[i];
    const newText = cleanWhitespace(cue.text);
    if (newText === cue.text) return null;
    return { safe: true, preview: { newText }, run: () => (cue.text = newText) };
  },

  too_many_lines(doc, i, s) {
    return planRewrap(doc, i, s);
  },

  line_too_long(doc, i, s) {
    return planRewrap(doc, i, s);
  },

  glossary_term(doc, i, s, params) {
    const cue = doc.cues[i];
    const newText = replaceVariant(cue.text, params.variant, params.preferred);
    if (newText === cue.text) return null;
    return { safe: true, preview: { newText }, run: () => (cue.text = newText) };
  },
};

function planRewrap(doc, i, s) {
  const cue = doc.cues[i];
  if (isDialogue(cue.text)) return null;
  const newText = rewrap(cue.text, s.maxCharsPerLine, s.maxLines);
  if (newText == null || newText === cue.text) return null;
  return { safe: true, preview: { newText }, run: () => (cue.text = newText) };
}

/** Membuat rencana perbaikan untuk satu masalah (dipakai juga oleh pemeriksaan). */
export function planFix(doc, type, cueIndex, settings, params = {}) {
  const planner = PLANNERS[type];
  if (!planner) return null;
  return planner(doc, cueIndex, settings, params) ?? null;
}

// ---------- menerapkan perbaikan ----------

/**
 * Menerapkan saran perbaikan untuk satu masalah.
 * Dokumen asli tidak diubah; hasilnya dokumen baru.
 * @returns {{doc: object, applied: boolean}}
 */
export function applyFix(doc, issue, settings) {
  const s = normalizeSettings(settings);
  const draft = cloneDoc(doc);
  const applied = applyOnDraft(draft, issue, s, false);
  return { doc: applied ? draft : doc, applied };
}

function applyOnDraft(draft, issue, s, safeOnly) {
  let i = null;
  if (issue.cueId != null) {
    i = draft.cues.findIndex((c) => c.id === issue.cueId);
    if (i < 0) return false;
  }
  const plan = planFix(draft, issue.type, i, s, issue.params);
  if (!plan || (safeOnly && !plan.safe)) return false;
  plan.run();
  return true;
}

// Urutan perbaikan otomatis. Struktur dulu, baru teks, lalu waktu, nomor urut terakhir.
export const FIX_PRIORITY = [
  'vtt_header_missing',
  'timestamp_format',
  'missing_blank_line',
  'timing_missing',
  'order',
  'empty_text',
  'whitespace',
  'glossary_term',
  'too_many_lines',
  'line_too_long',
  'overlap',
  'duration_short',
  'reading_speed',
  'srt_numbering',
];

/**
 * Menerapkan semua perbaikan yang aman (safe = true).
 * Perbaikan berupa perkiraan dilewati agar pengguna meninjaunya sendiri.
 *
 * @param {object} doc
 * @param {object} settings
 * @param {(doc: object, settings: object) => object[]} analyzeFn  fungsi pemeriksaan
 * @returns {{doc: object, applied: number}}
 */
export function applyAllSafeFixes(doc, settings, analyzeFn) {
  const s = normalizeSettings(settings);
  const draft = cloneDoc(doc);
  let applied = 0;

  for (let pass = 0; pass < 50; pass++) {
    const safeIssues = analyzeFn(draft, s).filter((iss) => iss.fix && iss.fix.safe);
    if (safeIssues.length === 0) break;
    const types = new Set(safeIssues.map((iss) => iss.type));
    const type = FIX_PRIORITY.find((tp) => types.has(tp)) ?? safeIssues[0].type;

    let appliedThisPass = 0;
    for (const issue of safeIssues.filter((iss) => iss.type === type)) {
      if (applyOnDraft(draft, issue, s, true)) appliedThisPass++;
    }
    applied += appliedThisPass;
    if (appliedThisPass === 0) break;
  }
  return { doc: applied ? draft : doc, applied };
}
