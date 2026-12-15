import { describe, it, expect } from 'vitest';
import { parseTimestamp, formatTimestamp } from '../src/core/time.js';

describe('parseTimestamp', () => {
  it('membaca timestamp SRT standar', () => {
    expect(parseTimestamp('00:01:02,500', 'srt')).toEqual({ ms: 62500, standard: true });
  });

  it('membaca timestamp VTT dengan dan tanpa jam', () => {
    expect(parseTimestamp('01:02:03.004', 'vtt')).toEqual({ ms: 3723004, standard: true });
    expect(parseTimestamp('02:03.500', 'vtt')).toEqual({ ms: 123500, standard: true });
  });

  it('menerima format yang salah tetapi menandainya tidak standar', () => {
    expect(parseTimestamp('00:00:01.500', 'srt')).toEqual({ ms: 1500, standard: false });
    expect(parseTimestamp('0:0:1,5', 'srt')).toEqual({ ms: 1500, standard: false });
    expect(parseTimestamp('00:00:01', 'srt')).toEqual({ ms: 1000, standard: false });
  });

  it('menolak timestamp yang tidak valid', () => {
    expect(parseTimestamp('00:01:75,000', 'srt').ms).toBeNull();
    expect(parseTimestamp('00:61:00,000', 'srt').ms).toBeNull();
    expect(parseTimestamp('abc', 'srt').ms).toBeNull();
    expect(parseTimestamp('', 'srt').ms).toBeNull();
  });
});

describe('formatTimestamp', () => {
  it('menulis format SRT dan VTT', () => {
    expect(formatTimestamp(3723004, 'srt')).toBe('01:02:03,004');
    expect(formatTimestamp(3723004, 'vtt')).toBe('01:02:03.004');
    expect(formatTimestamp(0, 'srt')).toBe('00:00:00,000');
  });
});
