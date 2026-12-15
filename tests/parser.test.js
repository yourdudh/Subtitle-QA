import { describe, it, expect } from 'vitest';
import { parseSubtitle, detectFormat } from '../src/core/parser.js';

describe('detectFormat', () => {
  it('memakai isi file lebih dulu, lalu ekstensi', () => {
    expect(detectFormat('WEBVTT\n\n00:01.000 --> 00:02.000\nHi', 'a.srt')).toBe('vtt');
    expect(detectFormat('1\n00:00:01,000 --> 00:00:02,000\nHi', 'a.vtt')).toBe('vtt');
    expect(detectFormat('1\n00:00:01,000 --> 00:00:02,000\nHi', 'a.srt')).toBe('srt');
  });
});

describe('parseSubtitle: SRT', () => {
  it('membaca file SRT normal, termasuk BOM dan CRLF', () => {
    const text = '﻿1\r\n00:00:01,000 --> 00:00:02,500\r\nHalo\r\ndunia\r\n\r\n2\r\n00:00:03,000 --> 00:00:04,000\r\nLagi\r\n';
    const doc = parseSubtitle(text, { fileName: 'a.srt' });
    expect(doc.format).toBe('srt');
    expect(doc.eol).toBe('\r\n');
    expect(doc.cues).toHaveLength(2);
    expect(doc.cues[0]).toMatchObject({ index: 1, start: 1000, end: 2500, text: 'Halo\ndunia', line: 2 });
    expect(doc.cues[1]).toMatchObject({ index: 2, start: 3000, end: 4000, text: 'Lagi', line: 7 });
    expect(doc.cues[0].flags).toEqual({});
  });

  it('memisahkan subtitle yang tidak dipisah baris kosong', () => {
    const text = '1\n00:00:01,000 --> 00:00:02,000\nSatu\n2\n00:00:03,000 --> 00:00:04,000\nDua\n';
    const doc = parseSubtitle(text, { fileName: 'a.srt' });
    expect(doc.cues).toHaveLength(2);
    expect(doc.cues[0].text).toBe('Satu');
    expect(doc.cues[1]).toMatchObject({ index: 2, text: 'Dua' });
    expect(doc.cues[1].flags.missingBlankLine).toBe(true);
  });

  it('mencatat teks tanpa timestamp (baris kosong di tengah teks)', () => {
    const text = '1\n00:00:01,000 --> 00:00:02,000\nSatu\n\nlanjutan\n';
    const doc = parseSubtitle(text, { fileName: 'a.srt' });
    expect(doc.cues).toHaveLength(2);
    expect(doc.cues[1]).toMatchObject({ timingStatus: 'missing', text: 'lanjutan', line: 5 });
  });

  it('mencatat timestamp tidak valid dan format tidak standar', () => {
    const text =
      '1\n00:00:01,000 --> 00:00:75,000\nRusak\n\n2\n00:00:05.000 --> 00:00:06,000\nTitik\n\n3\n00:00:07,000 -> 00:00:08,000\nPanah\n';
    const doc = parseSubtitle(text, { fileName: 'a.srt' });
    expect(doc.cues[0]).toMatchObject({ timingStatus: 'invalid', start: 1000, end: null });
    expect(doc.cues[0].rawTiming).toBe('00:00:01,000 --> 00:00:75,000');
    expect(doc.cues[1]).toMatchObject({ timingStatus: 'ok', start: 5000, end: 6000 });
    expect(doc.cues[1].flags.timestampFormat).toBeTruthy();
    expect(doc.cues[2]).toMatchObject({ timingStatus: 'ok', start: 7000, end: 8000 });
    expect(doc.cues[2].flags.timestampFormat).toBeTruthy();
  });

  it('subtitle tanpa nomor tetap terbaca', () => {
    const doc = parseSubtitle('00:00:01,000 --> 00:00:02,000\nTanpa nomor\n', { fileName: 'a.srt' });
    expect(doc.cues[0]).toMatchObject({ index: null, text: 'Tanpa nomor', timingStatus: 'ok' });
  });

  it('file kosong menghasilkan nol subtitle', () => {
    expect(parseSubtitle('', { fileName: 'a.srt' }).cues).toHaveLength(0);
  });
});

describe('parseSubtitle: VTT', () => {
  it('membaca header, NOTE, identifier dan pengaturan cue', () => {
    const text =
      'WEBVTT - Judul\nKind: captions\n\nNOTE catatan\n\nintro\n00:01.000 --> 00:02.000 align:start\n<v Rina>Halo</v>\n';
    const doc = parseSubtitle(text, { fileName: 'a.vtt' });
    expect(doc.format).toBe('vtt');
    expect(doc.headerMissing).toBe(false);
    expect(doc.header).toBe('WEBVTT - Judul\nKind: captions');
    expect(doc.extras).toEqual(['NOTE catatan']);
    expect(doc.cues[0]).toMatchObject({
      identifier: 'intro',
      start: 1000,
      end: 2000,
      settings: 'align:start',
      text: '<v Rina>Halo</v>',
    });
    expect(doc.cues[0].flags).toEqual({});
  });

  it('menandai header WEBVTT yang hilang', () => {
    const doc = parseSubtitle('00:01.000 --> 00:02.000\nHalo\n', { fileName: 'a.vtt' });
    expect(doc.headerMissing).toBe(true);
    expect(doc.cues).toHaveLength(1);
  });

  it('cue yang menempel ke header tetap terbaca', () => {
    const doc = parseSubtitle('WEBVTT\n00:01.000 --> 00:02.000\nHalo\n', { fileName: 'a.vtt' });
    expect(doc.cues).toHaveLength(1);
    expect(doc.cues[0].flags.missingBlankLine).toBe(true);
  });
});
