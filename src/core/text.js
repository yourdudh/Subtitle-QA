/**
 * Fungsi bantu untuk teks subtitle: menghitung panjang teks yang terlihat,
 * merapikan spasi, dan membungkus ulang baris (rewrap).
 */

/** Menghapus tag format seperti <i>, </b>, <v Nama>, {\an8} lalu mengubah entitas HTML dasar. */
export function stripTags(text) {
  return String(text ?? '')
    .replace(/<[^>]*>/g, '')
    .replace(/\{\\[^}]*\}/g, '')
    .replace(/&nbsp;/g, ' ')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&amp;/g, '&');
}

/** Jumlah karakter yang benar-benar terlihat di layar (emoji dihitung 1). */
export function visibleLength(text) {
  return [...stripTags(text)].length;
}

/** Memecah teks subtitle menjadi baris-baris. */
export function splitLines(text) {
  return String(text ?? '').split('\n');
}

/** Jumlah karakter terlihat untuk menghitung kecepatan baca (pindah baris tidak dihitung). */
export function readingChars(text) {
  return splitLines(text)
    .map((line) => stripTags(line).trim())
    .join('').length;
}

/** true jika subtitle tidak berisi teks yang terlihat. */
export function isVisiblyEmpty(text) {
  return stripTags(text).trim() === '';
}

/**
 * Dialog dua orang biasanya ditulis:
 *   - Halo!
 *   - Hai juga.
 * Baris seperti ini tidak boleh digabung otomatis.
 */
export function isDialogue(text) {
  const lines = splitLines(text).filter((l) => l.trim() !== '');
  const dashLines = lines.filter((l) => /^\s*(?:<[^>]+>)*\s*[-–—]/.test(l));
  return dashLines.length >= 2;
}

/** Merapikan spasi: hapus spasi di awal/akhir baris, spasi ganda, dan baris kosong di tengah. */
export function cleanWhitespace(text) {
  return splitLines(text)
    .map((line) => line.replace(/[ \t]+/g, ' ').trim())
    .filter((line) => line !== '')
    .join('\n');
}

/** true jika teks punya masalah spasi yang bisa dirapikan. */
export function hasWhitespaceProblem(text) {
  return cleanWhitespace(text) !== text && !isVisiblyEmpty(text);
}

/**
 * Membungkus ulang teks agar setiap baris <= maxChars dan jumlah baris <= maxLines.
 * Baris dibuat seimbang (tidak satu baris panjang dan satu baris pendek).
 *
 * @returns {string|null} teks baru, atau null jika tidak mungkin memenuhi batas.
 */
export function rewrap(text, maxChars, maxLines) {
  const words = splitLines(text)
    .join(' ')
    .split(/\s+/)
    .filter((w) => w !== '');
  if (words.length === 0) return null;

  const lengths = words.map((w) => visibleLength(w));
  // Panjang baris dari kata ke-i sampai kata ke-(j-1), termasuk spasi di antaranya.
  const lineLength = (i, j) => {
    let total = j - i - 1;
    for (let k = i; k < j; k++) total += lengths[k];
    return total;
  };

  if (lineLength(0, words.length) <= maxChars) return words.join(' ');

  const n = words.length;
  for (let lines = 2; lines <= maxLines; lines++) {
    if (lines > n) break;
    // best[k][j] = panjang baris terpanjang paling kecil untuk k baris berisi j kata pertama.
    const best = Array.from({ length: lines + 1 }, () => new Array(n + 1).fill(Infinity));
    const from = Array.from({ length: lines + 1 }, () => new Array(n + 1).fill(-1));
    best[0][0] = 0;
    for (let k = 1; k <= lines; k++) {
      for (let j = k; j <= n; j++) {
        for (let i = k - 1; i < j; i++) {
          if (best[k - 1][i] === Infinity) continue;
          const cost = Math.max(best[k - 1][i], lineLength(i, j));
          // Pakai "<" (bukan "<="): jika hasilnya sama, pilihan pertama dipakai,
          // sehingga baris atas cenderung lebih pendek (gaya piramida).
          if (cost < best[k][j]) {
            best[k][j] = cost;
            from[k][j] = i;
          }
        }
      }
    }
    if (best[lines][n] <= maxChars) {
      const result = [];
      let j = n;
      for (let k = lines; k >= 1; k--) {
        const i = from[k][j];
        result.unshift(words.slice(i, j).join(' '));
        j = i;
      }
      return result.join('\n');
    }
  }
  return null;
}
