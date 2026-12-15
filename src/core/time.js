/**
 * Membaca dan menulis timestamp subtitle.
 *
 * Semua waktu di dalam aplikasi disimpan sebagai angka milidetik (ms).
 *   SRT : 00:01:02,500   (koma sebelum milidetik)
 *   VTT : 00:01:02.500   atau 01:02.500 (jam boleh tidak ditulis)
 */

// Versi "longgar": menerima format yang sedikit salah agar tetap bisa dibaca.
const LENIENT = /^(?:(\d{1,3}):)?(\d{1,2}):(\d{1,2})(?:[,.](\d{1,3}))?$/;
// Versi "ketat": format yang benar menurut standar.
const STRICT_SRT = /^\d{2,}:\d{2}:\d{2},\d{3}$/;
const STRICT_VTT = /^(?:\d{2,}:)?\d{2}:\d{2}\.\d{3}$/;

/**
 * @param {string} raw  teks timestamp, misalnya "00:00:01,500"
 * @param {'srt'|'vtt'} format
 * @returns {{ ms: number|null, standard: boolean }}
 *   ms       = null jika timestamp tidak bisa dibaca sama sekali
 *   standard = true jika penulisannya sudah sesuai standar format
 */
export function parseTimestamp(raw, format = 'srt') {
  const s = String(raw ?? '').trim();
  const m = LENIENT.exec(s);
  if (!m) return { ms: null, standard: false };

  const hours = m[1] ? Number(m[1]) : 0;
  const minutes = Number(m[2]);
  const seconds = Number(m[3]);
  // "1,5" berarti 1,500 detik, jadi angka milidetik ditambah nol di kanan.
  const millis = m[4] ? Number(m[4].padEnd(3, '0')) : 0;

  if (minutes > 59 || seconds > 59) return { ms: null, standard: false };

  const ms = ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis;
  const standard = (format === 'vtt' ? STRICT_VTT : STRICT_SRT).test(s);
  return { ms, standard };
}

/**
 * Mengubah milidetik menjadi teks timestamp.
 * @param {number} ms
 * @param {'srt'|'vtt'} format
 */
export function formatTimestamp(ms, format = 'srt') {
  if (ms == null || !Number.isFinite(ms)) return '--:--:--';
  const value = Math.max(0, Math.round(ms));
  const h = Math.floor(value / 3600000);
  const m = Math.floor((value % 3600000) / 60000);
  const s = Math.floor((value % 60000) / 1000);
  const milli = value % 1000;
  const sep = format === 'vtt' ? '.' : ',';
  return `${pad(h, 2)}:${pad(m, 2)}:${pad(s, 2)}${sep}${pad(milli, 3)}`;
}

function pad(n, len) {
  return String(n).padStart(len, '0');
}
