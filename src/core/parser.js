/**
 * Parser subtitle SRT dan WebVTT.
 *
 * Parser ini sengaja "toleran": file yang rusak tetap dibaca sebanyak mungkin,
 * lalu masalahnya dicatat agar bisa ditampilkan dan diperbaiki.
 *
 * Hasilnya adalah objek "dokumen":
 * {
 *   format: 'srt' | 'vtt',
 *   eol: '\n' | '\r\n',          // jenis pindah baris di file asli
 *   header: 'WEBVTT ...',        // baris header VTT
 *   headerMissing: boolean,      // true jika file .vtt tidak diawali WEBVTT
 *   extras: string[],            // blok NOTE / STYLE / REGION milik VTT
 *   cues: Cue[],                 // daftar subtitle
 *   nextId: number
 * }
 *
 * Cue (satu subtitle):
 * {
 *   id: number,                  // id unik internal (tidak berubah saat diurutkan)
 *   index: number|null,          // nomor urut yang tertulis di file SRT
 *   identifier: string|null,     // id cue di VTT (opsional)
 *   start: number|null,          // milidetik
 *   end: number|null,
 *   settings: string,            // pengaturan posisi VTT, misalnya "align:start"
 *   text: string,
 *   line: number,                // nomor baris di file asli
 *   timingStatus: 'ok' | 'missing' | 'invalid',
 *   rawTiming: string|null,      // teks baris waktu asli jika tidak valid
 *   flags: { timestampFormat?: string, missingBlankLine?: boolean }
 * }
 */
import { parseTimestamp } from './time.js';

const INTEGER_LINE = /^\s*\d+\s*$/;
// Baris waktu yang panahnya mungkin salah tulis, misalnya "->", "=>", "—>".
const TIMING_LOOSE =
  /^\s*(\d[\d:.,]*:[\d:.,]*)\s*(-->|-{1,2}>|-{3,}>|–>|—>|=>)\s*(\d[\d:.,]*:[\d:.,]*)(.*)$/;

/**
 * Mendeteksi apakah sebuah baris adalah baris waktu.
 * @returns {{startRaw:string, endRaw:string, arrow:string, rest:string}|null}
 */
export function matchTimingLine(line) {
  const m = TIMING_LOOSE.exec(line);
  if (m) return { startRaw: m[1], arrow: m[2], endRaw: m[3], rest: m[4] };
  const at = line.indexOf('-->');
  if (at >= 0) {
    const right = line.slice(at + 3).trim().split(/\s+/);
    return {
      startRaw: line.slice(0, at).trim(),
      arrow: '-->',
      endRaw: right[0] ?? '',
      rest: right.slice(1).join(' '),
    };
  }
  return null;
}

/**
 * Mendeteksi format dari nama file dan isi file.
 * Isi file lebih dipercaya: jika diawali "WEBVTT", berarti VTT.
 */
export function detectFormat(text, fileName = '') {
  const firstLine = String(text).replace(/^﻿/, '').split(/\r?\n/, 1)[0].trim();
  if (/^WEBVTT(?:[ \t].*)?$/.test(firstLine)) return 'vtt';
  return fileName.toLowerCase().endsWith('.vtt') ? 'vtt' : 'srt';
}

/**
 * Membaca teks subtitle menjadi dokumen.
 * @param {string} input  isi file
 * @param {{fileName?: string}} options
 */
export function parseSubtitle(input, { fileName = '' } = {}) {
  let text = String(input ?? '').replace(/^﻿/, '');
  const eol = /\r\n/.test(text) ? '\r\n' : '\n';
  text = text.replace(/\r\n?/g, '\n');

  const format = detectFormat(text, fileName);
  const doc = {
    format,
    eol,
    header: 'WEBVTT',
    headerMissing: false,
    extras: [],
    cues: [],
    nextId: 1,
  };

  const blocks = splitBlocks(text.split('\n'));

  let startAt = 0;
  if (format === 'vtt') {
    const first = blocks[0];
    if (first && /^WEBVTT(?:[ \t].*)?$/.test(first.lines[0].trim())) {
      startAt = 1;
      const timingAt = first.lines.findIndex((l) => matchTimingLine(l));
      if (timingAt === -1) {
        doc.header = first.lines.join('\n');
      } else {
        // Cue pertama menempel langsung ke header tanpa baris kosong.
        doc.header = first.lines[0];
        const rest = { startLine: first.startLine + 1, lines: first.lines.slice(1) };
        readBlock(doc, rest, true);
      }
    } else {
      doc.headerMissing = true;
    }
  }

  for (const block of blocks.slice(startAt)) {
    const firstLine = block.lines[0].trim();
    const isExtra =
      format === 'vtt' &&
      /^(NOTE|STYLE|REGION)(\s|$)/.test(firstLine) &&
      !block.lines.some((l) => matchTimingLine(l));
    if (isExtra) {
      doc.extras.push(block.lines.join('\n'));
      continue;
    }
    readBlock(doc, block, false);
  }

  return doc;
}

/** Memecah baris menjadi blok-blok yang dipisahkan baris kosong. */
function splitBlocks(lines) {
  const blocks = [];
  let current = null;
  lines.forEach((line, i) => {
    if (line.trim() === '') {
      if (current) blocks.push(current);
      current = null;
    } else {
      if (!current) current = { startLine: i + 1, lines: [] };
      current.lines.push(line);
    }
  });
  if (current) blocks.push(current);
  return blocks;
}

function newCue(doc, fields) {
  const cue = {
    id: doc.nextId++,
    index: null,
    identifier: null,
    start: null,
    end: null,
    settings: '',
    text: '',
    line: 1,
    timingStatus: 'ok',
    rawTiming: null,
    flags: {},
    ...fields,
  };
  doc.cues.push(cue);
  return cue;
}

/**
 * Membaca satu blok. Satu blok normalnya berisi satu subtitle, tetapi jika
 * baris kosong pemisah hilang, satu blok bisa berisi beberapa subtitle.
 */
function readBlock(doc, block, firstStuckToHeader) {
  const { lines, startLine } = block;
  const isSrt = doc.format === 'srt';
  const timingRows = [];
  lines.forEach((l, i) => {
    const t = matchTimingLine(l);
    if (t) timingRows.push({ i, t });
  });

  // Tidak ada baris waktu sama sekali: teks "yatim".
  if (timingRows.length === 0) {
    let textLines = lines;
    let index = null;
    if (isSrt && INTEGER_LINE.test(lines[0])) {
      index = Number(lines[0].trim());
      textLines = lines.slice(1);
    }
    newCue(doc, {
      index,
      text: textLines.join('\n'),
      line: startLine,
      timingStatus: 'missing',
    });
    return;
  }

  let previous = null;
  timingRows.forEach(({ i, t }, n) => {
    const from = n === 0 ? 0 : timingRows[n - 1].i + 1;
    const before = lines.slice(from, i);
    let index = null;
    let identifier = null;

    if (n === 0) {
      if (isSrt) {
        if (before.length && INTEGER_LINE.test(before[before.length - 1])) {
          index = Number(before.pop().trim());
        }
      } else if (before.length) {
        identifier = before.pop().trim();
      }
      if (before.length) {
        // Ada teks sebelum nomor/baris waktu yang tidak punya waktunya sendiri.
        newCue(doc, { text: before.join('\n'), line: startLine, timingStatus: 'missing' });
      }
    } else {
      // Baris di antara dua baris waktu = teks subtitle sebelumnya (+ nomor subtitle berikutnya).
      if (isSrt && before.length && INTEGER_LINE.test(before[before.length - 1])) {
        index = Number(before.pop().trim());
      }
      previous.text = before.join('\n');
    }

    const cue = newCue(doc, { index, identifier, line: startLine + i });
    applyTiming(cue, t, lines[i], doc.format);
    if (n > 0 || (firstStuckToHeader && n === 0)) cue.flags.missingBlankLine = true;
    previous = cue;
  });

  previous.text = lines.slice(timingRows[timingRows.length - 1].i + 1).join('\n');
}

function applyTiming(cue, t, rawLine, format) {
  const start = parseTimestamp(t.startRaw, format);
  const end = parseTimestamp(t.endRaw, format);
  cue.start = start.ms;
  cue.end = end.ms;
  cue.settings = t.rest.trim();

  if (start.ms == null || end.ms == null) {
    cue.timingStatus = 'invalid';
    cue.rawTiming = rawLine.trim();
    return;
  }

  const canonical = `${t.startRaw} --> ${t.endRaw}${cue.settings ? ' ' + cue.settings : ''}`;
  const standard = start.standard && end.standard && rawLine.trim() === canonical;
  if (!standard) cue.flags.timestampFormat = rawLine.trim();
}
