# Arsitektur Subtitle QA

## Keputusan teknis & alasannya

| Keputusan | Alasan |
| --- | --- |
| **Vite + JavaScript biasa** (tanpa React/Vue) | Paling sedikit konsep yang perlu dipelajari. HTML, CSS, dan JS saja. Vite memberi server lokal yang otomatis memuat ulang. |
| **Semua proses di browser** | File pengguna tidak pernah ke server, sehingga tidak perlu database/login dan privasi terjaga. Hosting juga gratis karena hanya file statis. |
| **Logika dipisah di `src/core/`** | Kode ini tidak menyentuh browser sama sekali, jadi bisa dipakai ulang di backend Node.js atau MCP server tanpa diubah. |
| **Pesan dibuat di `src/i18n/`, bukan di core** | Core hanya menghasilkan data (jenis masalah + angka). Bahasa tampilan diatur terpisah, jadi mudah menambah bahasa atau memakai core di API. |
| **Vitest untuk tes** | Satu paket dengan Vite, tanpa konfigurasi tambahan. |
| **Tanpa dependensi runtime** | Aplikasi tidak memakai library pihak ketiga di browser. Lebih ringan dan lebih sedikit yang perlu diperbarui. |

## Alur data

```
File (.srt/.vtt)
   │  decodeSubtitleBuffer()   ← core/decode.js     (byte → teks, deteksi encoding)
   ▼
Teks
   │  parseSubtitle()          ← core/parser.js     (teks → dokumen)
   ▼
Dokumen { format, cues[], ... }
   │  analyze()                ← core/checks.js     (dokumen → daftar masalah)
   ▼
Masalah [{ type, severity, cueNumber, line, start, end, params, fix }]
   │  applyFix() / applyAllSafeFixes()   ← core/fixes.js   (dokumen → dokumen baru)
   ▼
Dokumen yang sudah diperbaiki
   │  serialize()              ← core/serializer.js (dokumen → teks SRT/VTT)
   ▼
File unduhan
```

Dokumen tidak pernah diubah langsung. Setiap perbaikan menghasilkan **salinan baru**,
sehingga tombol "Urungkan" cukup kembali ke salinan sebelumnya.

## Pemeriksaan dan perbaikan

Setiap jenis masalah punya **planner** di `core/fixes.js`. Planner dipakai dua kali:

1. Saat memeriksa: untuk menampilkan saran (misalnya "ubah waktu selesai menjadi 00:00:03,200").
2. Saat memperbaiki: untuk menerapkan saran yang sama persis.

Dengan cara ini, saran yang ditampilkan selalu sama dengan perubahan yang diterapkan.

Planner menandai perbaikan sebagai:

- `safe: true` → aman, ikut tombol "Perbaiki semua yang aman";
- `safe: false` → hanya perkiraan (misalnya waktu yang rusak), harus diterapkan satu per satu;
- `null` → tidak bisa otomatis, pengguna harus memperbaiki manual.

### Menambah pemeriksaan baru

1. Tambahkan jenisnya di `ISSUE_TYPES` (`core/checks.js`) beserta tingkatnya (`error`/`warning`/`info`).
2. Tambahkan logika deteksinya di fungsi `analyze()`.
3. (Opsional) Tambahkan planner di `PLANNERS` (`core/fixes.js`) dan urutannya di `FIX_PRIORITY`.
4. Tambahkan teks `issue.<jenis>.title`, `.desc`, dan `.fix` atau `.manual` di `src/i18n/id.js` dan `en.js`.
5. Tambahkan tes di `tests/`.

## Rencana pengembangan: backend & MCP server

Karena `src/core/` adalah JavaScript murni, langkah berikutnya tidak perlu menulis ulang logika.

### Backend (contoh dengan Node.js)

```js
// server.js (contoh, belum dibuat)
import express from 'express';
import { parseSubtitle, analyze, applyAllSafeFixes, serialize } from './src/core/index.js';

const app = express();
app.use(express.text({ limit: '5mb' }));

app.post('/api/check', (req, res) => {
  const doc = parseSubtitle(req.body, { fileName: req.query.name || 'file.srt' });
  res.json({ issues: analyze(doc) });
});

app.post('/api/fix', (req, res) => {
  const doc = parseSubtitle(req.body, { fileName: req.query.name || 'file.srt' });
  const { doc: fixed } = applyAllSafeFixes(doc);
  res.type('text/plain').send(serialize(fixed).content);
});

app.listen(3000);
```

Backend inilah tempat yang tepat untuk menyimpan **API key AI**. API key tidak boleh ada di kode browser.

### MCP server

MCP server bisa membungkus fungsi core yang sama sebagai "tools", misalnya:

| Tool MCP | Fungsi core |
| --- | --- |
| `check_subtitle(text, fileName)` | `parseSubtitle` + `analyze` |
| `fix_subtitle(text, fileName)` | `parseSubtitle` + `applyAllSafeFixes` + `serialize` |
| `convert_subtitle(text, to)` | `parseSubtitle` + `serialize(doc, to)` |

Hasil `analyze()` sudah berupa JSON tanpa teks bahasa, jadi cocok langsung dikirim ke agen AI.
