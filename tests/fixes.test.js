import { describe, it, expect } from 'vitest';
import fs from 'node:fs';
import {
  parseSubtitle,
  analyze,
  applyFix,
  applyAllSafeFixes,
  serialize,
  rewrap,
} from '../src/core/index.js';

const sample = (name) => fs.readFileSync(new URL(`../samples/${name}`, import.meta.url), 'utf8');

function fixType(text, type, settings = {}, fileName = 'a.srt') {
  const doc = parseSubtitle(text, { fileName });
  const issue = analyze(doc, settings).find((i) => i.type === type);
  expect(issue, `masalah ${type} harus ditemukan`).toBeTruthy();
  const result = applyFix(doc, issue, settings);
  return { before: doc, after: result.doc, applied: result.applied, issue };
}

describe('applyFix', () => {
  it('memperbaiki overlap dengan memotong subtitle sebelumnya', () => {
    const text = '1\n00:00:01,000 --> 00:00:04,000\nSatu.\n\n2\n00:00:03,000 --> 00:00:06,000\nDua.\n';
    const { before, after, applied } = fixType(text, 'overlap');
    expect(applied).toBe(true);
    expect(after.cues[0].end).toBe(3000);
    expect(before.cues[0].end).toBe(4000); // dokumen asli tidak berubah
    expect(analyze(after).map((i) => i.type)).not.toContain('overlap');
  });

  it('menghapus subtitle kosong', () => {
    const text = '1\n00:00:01,000 --> 00:00:02,000\n\n\n2\n00:00:03,000 --> 00:00:04,500\nIsi\n';
    const { after } = fixType(text, 'empty_text');
    expect(after.cues.map((c) => c.text)).toEqual(['Isi']);
  });

  it('membungkus ulang teks yang terlalu panjang', () => {
    const text =
      '1\n00:00:01,000 --> 00:00:06,000\nKalimat ini cukup panjang untuk melewati batas karakter per baris\n';
    const { after } = fixType(text, 'line_too_long');
    const lines = after.cues[0].text.split('\n');
    expect(lines).toHaveLength(2);
    lines.forEach((l) => expect(l.length).toBeLessThanOrEqual(42));
  });

  it('tidak menggabungkan baris dialog secara otomatis', () => {
    const text = '1\n00:00:01,000 --> 00:00:06,000\n- Halo, apa kabar hari ini?\n- Baik, terima kasih banyak ya teman lama.\n';
    const doc = parseSubtitle(text, { fileName: 'a.srt' });
    const issue = analyze(doc, { maxCharsPerLine: 30 }).find((i) => i.type === 'line_too_long');
    expect(issue.fix).toBeNull();
  });

  it('memperpanjang durasi untuk kecepatan baca jika ada ruang', () => {
    const text = '1\n00:00:01,000 --> 00:00:02,000\nIni teks yang lumayan panjang sekali.\n';
    const { after, issue } = fixType(text, 'reading_speed');
    expect(after.cues[0].end).toBe(issue.params.newEnd);
    expect(analyze(after).map((i) => i.type)).not.toContain('reading_speed');
  });

  it('memperkirakan waktu untuk timestamp rusak (perlu ditinjau)', () => {
    const text =
      '1\n00:00:01,000 --> 00:00:02,000\nSatu\n\n2\n00:00:03,000 --> 00:00:99,000\nDua\n\n3\n00:00:08,000 --> 00:00:09,000\nTiga\n';
    const { after, issue } = fixType(text, 'timing_invalid');
    expect(issue.fix.safe).toBe(false);
    expect(after.cues[1]).toMatchObject({ timingStatus: 'ok', start: 3000 });
    expect(after.cues[1].end).toBeGreaterThan(3000);
    expect(after.cues[1].end).toBeLessThanOrEqual(8000);
  });

  it('menggabungkan teks tanpa timestamp ke subtitle sebelumnya', () => {
    const text = '1\n00:00:01,000 --> 00:00:04,000\nSatu\n\nlanjutan\n';
    const { after } = fixType(text, 'timing_missing');
    expect(after.cues).toHaveLength(1);
    expect(after.cues[0].text).toBe('Satu\nlanjutan');
  });

  it('mengurutkan subtitle berdasarkan waktu', () => {
    const text = '1\n00:00:05,000 --> 00:00:06,000\nB\n\n2\n00:00:01,000 --> 00:00:02,000\nA\n';
    const { after } = fixType(text, 'order');
    expect(after.cues.map((c) => c.text)).toEqual(['A', 'B']);
  });

  it('menambahkan header VTT', () => {
    const { after } = fixType('00:01.000 --> 00:03.000\nHalo\n', 'vtt_header_missing', {}, 'a.vtt');
    expect(serialize(after).content.startsWith('WEBVTT\n')).toBe(true);
  });
});

describe('applyAllSafeFixes', () => {
  it('memperbaiki semua masalah aman di file contoh SRT', () => {
    const doc = parseSubtitle(sample('contoh-bermasalah.srt'), { fileName: 'contoh-bermasalah.srt' });
    const before = analyze(doc);
    const { doc: fixed, applied } = applyAllSafeFixes(doc, {});
    const after = analyze(fixed);
    expect(applied).toBeGreaterThan(10);
    expect(after.length).toBeLessThan(before.length);
    // Yang tersisa hanyalah masalah tanpa perbaikan aman.
    after.forEach((issue) => expect(issue.fix?.safe ?? false).toBe(false));
    for (const type of ['overlap', 'empty_text', 'order', 'timestamp_format', 'missing_blank_line']) {
      expect(after.map((i) => i.type)).not.toContain(type);
    }
  });

  it('hasil perbaikan VTT bisa dibaca ulang tanpa error struktur', () => {
    const doc = parseSubtitle(sample('contoh-bermasalah.vtt'), { fileName: 'contoh-bermasalah.vtt' });
    const { doc: fixed } = applyAllSafeFixes(doc, {});
    const reparsed = parseSubtitle(serialize(fixed).content, { fileName: 'x.vtt' });
    const errors = analyze(reparsed).filter((i) => i.severity === 'error');
    expect(errors).toEqual([]);
  });

  it('file yang sudah benar tidak diubah', () => {
    const doc = parseSubtitle(sample('contoh-benar.srt'), { fileName: 'contoh-benar.srt' });
    const { applied } = applyAllSafeFixes(doc, {});
    expect(applied).toBe(0);
    expect(analyze(doc)).toEqual([]);
  });
});

describe('rewrap', () => {
  it('menyeimbangkan dua baris dan mengembalikan null jika tidak muat', () => {
    expect(rewrap('satu dua tiga empat', 42, 2)).toBe('satu dua tiga empat');
    expect(rewrap('aaaa bbbb cccc dddd', 10, 2)).toBe('aaaa bbbb\ncccc dddd');
    expect(rewrap('kata-yang-sangat-panjang-sekali-tanpa-spasi', 10, 2)).toBeNull();
  });
});
