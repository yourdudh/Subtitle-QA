import { describe, it, expect } from 'vitest';
import { parseSubtitle, analyze, summarize, parseGlossary } from '../src/core/index.js';

/** Membuat file SRT kecil dari daftar [mulai, selesai, teks]. */
function srt(rows) {
  return rows.map(([s, e, text], i) => `${i + 1}\n${s} --> ${e}\n${text}`).join('\n\n') + '\n';
}

function types(text, settings = {}, fileName = 'a.srt') {
  return analyze(parseSubtitle(text, { fileName }), settings).map((i) => i.type);
}

describe('analyze', () => {
  it('file yang rapi tidak punya masalah', () => {
    const text = srt([
      ['00:00:01,000', '00:00:03,000', 'Halo semuanya.'],
      ['00:00:03,500', '00:00:06,000', 'Apa kabar?'],
    ]);
    expect(types(text)).toEqual([]);
  });

  it('mendeteksi subtitle bertabrakan beserta nomor baris dan timestamp', () => {
    const text = srt([
      ['00:00:01,000', '00:00:04,000', 'Satu dua tiga.'],
      ['00:00:03,000', '00:00:06,000', 'Empat lima enam.'],
    ]);
    const issue = analyze(parseSubtitle(text, { fileName: 'a.srt' })).find((i) => i.type === 'overlap');
    expect(issue).toMatchObject({
      severity: 'error',
      cueNumber: 2,
      line: 6,
      start: 3000,
      end: 6000,
      params: { prevNumber: 1, overlapMs: 1000, newEnd: 3000 },
      fix: { safe: true },
    });
  });

  it('mendeteksi waktu selesai sebelum mulai dan urutan salah', () => {
    const text = srt([
      ['00:00:05,000', '00:00:04,000', 'Terbalik.'],
      ['00:00:10,000', '00:00:12,000', 'Normal.'],
      ['00:00:07,000', '00:00:09,000', 'Mundur.'],
    ]);
    const found = types(text);
    expect(found).toContain('end_before_start');
    expect(found).toContain('order');
  });

  it('mendeteksi subtitle kosong', () => {
    const text = '1\n00:00:01,000 --> 00:00:02,000\n\n\n2\n00:00:03,000 --> 00:00:04,000\nIsi\n';
    expect(types(text)).toContain('empty_text');
  });

  it('mendeteksi teks terlalu panjang dan terlalu banyak baris', () => {
    const long = 'Kalimat ini cukup panjang untuk melewati batas karakter per baris';
    const found = types(srt([['00:00:01,000', '00:00:06,000', long]]));
    expect(found).toContain('line_too_long');
    const many = types(srt([['00:00:01,000', '00:00:06,000', 'Satu\nDua\nTiga']]));
    expect(many).toContain('too_many_lines');
  });

  it('memakai batas dari pengaturan', () => {
    const text = srt([['00:00:01,000', '00:00:05,000', 'Teks dua puluh lima karakter']]);
    expect(types(text, { maxCharsPerLine: 42 })).not.toContain('line_too_long');
    expect(types(text, { maxCharsPerLine: 20 })).toContain('line_too_long');
  });

  it('tag format tidak dihitung sebagai karakter', () => {
    const text = srt([['00:00:01,000', '00:00:05,000', '<i>Teks miring yang cukup normal panjangnya</i>']]);
    expect(types(text)).not.toContain('line_too_long');
  });

  it('mendeteksi kecepatan baca dan durasi', () => {
    expect(types(srt([['00:00:01,000', '00:00:01,500', 'Terlalu cepat dibaca sekali.']]))).toEqual(
      expect.arrayContaining(['reading_speed', 'duration_short']),
    );
    expect(types(srt([['00:00:01,000', '00:00:20,000', 'Lama.']]))).toContain('duration_long');
  });

  it('mendeteksi timestamp rusak, hilang, dan tidak standar', () => {
    const text =
      '1\n00:00:01,000 --> 00:00:99,000\nRusak\n\n2\n00:00:05.000 --> 00:00:07,000\nTitik koma\n\nTanpa waktu\n';
    const found = types(text);
    expect(found).toEqual(expect.arrayContaining(['timing_invalid', 'timestamp_format', 'timing_missing']));
  });

  it('mendeteksi header VTT yang hilang', () => {
    expect(types('00:01.000 --> 00:03.000\nHalo\n', {}, 'a.vtt')).toContain('vtt_header_missing');
  });

  it('mendeteksi file tanpa subtitle', () => {
    expect(types('teks biasa saja', {}, 'a.srt')).toContain('timing_missing');
    expect(types('', {}, 'a.srt')).toEqual(['no_cues']);
  });

  it('mendeteksi spasi berlebih dan nomor urut salah', () => {
    const text = '5\n00:00:01,000 --> 00:00:03,000\nHalo   dunia \n';
    expect(types(text)).toEqual(expect.arrayContaining(['whitespace', 'srt_numbering']));
  });

  it('memeriksa istilah dari glosarium', () => {
    const text = srt([['00:00:01,000', '00:00:04,000', 'Cek E-mail dan e-mail Anda.']]);
    const glossary = parseGlossary('email: e-mail');
    const issue = analyze(parseSubtitle(text, { fileName: 'a.srt' }), { glossary }).find(
      (i) => i.type === 'glossary_term',
    );
    expect(issue.params).toMatchObject({ variant: 'e-mail', preferred: 'email', count: 2 });
    expect(issue.params.newText).toBe('Cek Email dan email Anda.');
  });

  it('summarize menghitung jumlah per tingkat', () => {
    const issues = analyze(
      parseSubtitle(srt([['00:00:02,000', '00:00:01,000', '']]), { fileName: 'a.srt' }),
    );
    const sum = summarize(issues);
    expect(sum.error).toBeGreaterThan(0);
    expect(sum.total).toBe(issues.length);
  });
});

describe('parseGlossary', () => {
  it('membaca baris "benar: salah1, salah2" dan mengabaikan baris tidak valid', () => {
    expect(parseGlossary('email: e-mail, surel\n# komentar\ntanpa titik dua\nsama: Sama')).toEqual([
      { preferred: 'email', variants: ['e-mail', 'surel'] },
    ]);
  });
});
