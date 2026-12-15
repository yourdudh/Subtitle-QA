/**
 * Menulis dokumen kembali menjadi teks SRT atau VTT.
 * Timestamp selalu ditulis dalam format standar dan nomor SRT selalu diurutkan ulang.
 */
import { formatTimestamp } from './time.js';
import { hasValidTiming } from './fixes.js';

/** Mengubah tag agar cocok dengan format tujuan. */
function convertTags(text, from, to) {
  if (from === to) return text;
  if (to === 'vtt') {
    // Tag gaya ASS seperti {\an8} tidak dikenal VTT. <font> juga tidak.
    return text.replace(/\{\\[^}]*\}/g, '').replace(/<\/?font[^>]*>/gi, '');
  }
  // VTT → SRT: SRT hanya mengenal <i>, <b>, <u>, <font>.
  return text
    .replace(/<\/?(?:v|c|lang|ruby|rt)(?:[.\s][^>]*)?>/gi, '')
    .replace(/<\d{1,2}:\d{2}[^>]*>/g, '');
}

/**
 * @param {object} doc
 * @param {'srt'|'vtt'} format  format tujuan
 * @returns {{ content: string, written: number, skipped: number }}
 *   skipped = jumlah subtitle yang tidak ditulis karena waktunya hilang/rusak
 */
export function serialize(doc, format = doc.format) {
  const eol = doc.eol || '\n';
  const valid = doc.cues.filter(hasValidTiming);
  const skipped = doc.cues.length - valid.length;
  const sameFormat = doc.format === format;

  const blocks = [];
  if (format === 'vtt') {
    blocks.push(doc.format === 'vtt' ? doc.header || 'WEBVTT' : 'WEBVTT');
    if (doc.format === 'vtt') blocks.push(...doc.extras);
  }

  valid.forEach((cue, i) => {
    const lines = [];
    if (format === 'srt') lines.push(String(i + 1));
    else if (sameFormat && cue.identifier) lines.push(cue.identifier);

    let timing = `${formatTimestamp(cue.start, format)} --> ${formatTimestamp(cue.end, format)}`;
    if (sameFormat && cue.settings) timing += ` ${cue.settings}`;
    lines.push(timing);

    // Baris kosong di dalam teks akan merusak file, jadi dibuang.
    const text = convertTags(cue.text, doc.format, format)
      .split('\n')
      .filter((l) => l.trim() !== '')
      .join('\n');
    if (text) lines.push(text);
    blocks.push(lines.join('\n'));
  });

  const content = blocks.join('\n\n') + '\n';
  return { content: content.replace(/\n/g, eol), written: valid.length, skipped };
}
