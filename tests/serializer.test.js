import { describe, it, expect } from 'vitest';
import { parseSubtitle, serialize, decodeSubtitleBuffer } from '../src/core/index.js';

describe('serialize', () => {
  it('SRT → SRT menormalkan timestamp dan nomor urut', () => {
    const text = '7\n0:0:1.5 --> 00:00:02,000\nHalo\n\n9\n00:00:03,000 --> 00:00:04,000\nDunia\n';
    const { content, written, skipped } = serialize(parseSubtitle(text, { fileName: 'a.srt' }));
    expect(content).toBe('1\n00:00:01,500 --> 00:00:02,000\nHalo\n\n2\n00:00:03,000 --> 00:00:04,000\nDunia\n');
    expect(written).toBe(2);
    expect(skipped).toBe(0);
  });

  it('SRT → VTT', () => {
    const text = '1\n00:00:01,000 --> 00:00:02,000\n{\\an8}<i>Halo</i>\n';
    const { content } = serialize(parseSubtitle(text, { fileName: 'a.srt' }), 'vtt');
    expect(content).toBe('WEBVTT\n\n00:00:01.000 --> 00:00:02.000\n<i>Halo</i>\n');
  });

  it('VTT → SRT menghapus tag khusus VTT', () => {
    const text = 'WEBVTT\n\nid1\n00:01.000 --> 00:02.000 align:start\n<v Rina>Halo</v>\n';
    const { content } = serialize(parseSubtitle(text, { fileName: 'a.vtt' }), 'srt');
    expect(content).toBe('1\n00:00:01,000 --> 00:00:02,000\nHalo\n');
  });

  it('VTT → VTT mempertahankan header, NOTE, id dan pengaturan', () => {
    const text = 'WEBVTT\n\nNOTE x\n\nid1\n00:00:01.000 --> 00:00:02.000 align:start\nHalo\n';
    expect(serialize(parseSubtitle(text, { fileName: 'a.vtt' })).content).toBe(text);
  });

  it('mempertahankan CRLF dan melewati subtitle tanpa waktu valid', () => {
    const text = '1\r\n00:00:01,000 --> 00:00:02,000\r\nA\r\n\r\nB tanpa waktu\r\n';
    const { content, skipped } = serialize(parseSubtitle(text, { fileName: 'a.srt' }));
    expect(content).toBe('1\r\n00:00:01,000 --> 00:00:02,000\r\nA\r\n');
    expect(skipped).toBe(1);
  });
});

describe('decodeSubtitleBuffer', () => {
  it('membaca UTF-8 dan jatuh ke Windows-1252 bila perlu', () => {
    expect(decodeSubtitleBuffer(new TextEncoder().encode('Café'))).toEqual({ text: 'Café', encoding: 'utf-8' });
    const latin1 = new Uint8Array([0x43, 0x61, 0x66, 0xe9]); // "Café" dalam Windows-1252
    expect(decodeSubtitleBuffer(latin1)).toEqual({ text: 'Café', encoding: 'windows-1252' });
  });
});
