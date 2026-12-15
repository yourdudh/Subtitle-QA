# Subtitle QA

Aplikasi web untuk **memeriksa dan memperbaiki file subtitle** `.srt` dan `.vtt`.

Semua pemeriksaan berjalan **di browser pengguna**. File tidak pernah diunggah ke server,
dan aplikasi ini tidak butuh database, login, atau API berbayar.

## Fitur

| Fitur | Keterangan |
| --- | --- |
| Unggah file | `.srt` dan `.vtt`, seret & lepas atau pilih file (maks. 5 MB) |
| Validasi format | Header `WEBVTT`, nomor urut SRT, baris kosong pemisah, teks tanpa timestamp |
| Timestamp salah | Format tidak standar (`.` vs `,`), nilai tidak valid (detik > 59), waktu selesai sebelum mulai, urutan salah |
| Overlap | Subtitle yang dimulai sebelum subtitle sebelumnya selesai |
| Baris kosong & teks panjang | Subtitle kosong, baris > 42 karakter, lebih dari 2 baris, spasi berlebih |
| Kecepatan baca & durasi | > 20 karakter/detik, durasi < 1 detik atau > 7 detik |
| Glosarium istilah | Cek konsistensi istilah berdasarkan daftar yang Anda isi (tanpa AI) |
| Modul AI | Disiapkan untuk konsistensi istilah & kualitas terjemahan. **Belum terhubung, jadi tidak ada hasil AI palsu** |
| Daftar kesalahan | Lengkap dengan nomor baris di file asli, nomor subtitle, dan timestamp |
| Saran perbaikan | Per kesalahan ("Terapkan saran") atau sekaligus ("Perbaiki semua yang aman") |
| Edit manual | Ubah waktu dan teks setiap subtitle, hapus subtitle, urungkan perubahan |
| Unduh | Sebagai `.srt` atau `.vtt` (bisa sekaligus konversi format) |
| Dua bahasa | Indonesia / English (tombol ID | EN di kanan atas) |

Semua batas (42 karakter, 2 baris, dst.) bisa diubah di **Pengaturan pemeriksaan**.

---

## Cara menjalankan (untuk pemula)

### 1. Pasang Node.js (sekali saja)

Unduh dan pasang **Node.js versi LTS** (20.19 ke atas) dari <https://nodejs.org>.
Setelah terpasang, buka **Terminal** (macOS/Linux) atau **Command Prompt** (Windows), lalu cek:

```bash
node -v
```

Jika muncul angka versi (misalnya `v22.x.x`), Node.js sudah siap.

### 2. Masuk ke folder proyek

```bash
cd Subtitle-QA
```

### 3. Pasang dependensi (sekali saja)

```bash
npm install
```

Perintah ini mengunduh alat bantu (Vite dan Vitest) ke folder `node_modules/`.

### 4. Jalankan aplikasi

```bash
npm run dev
```

Buka alamat yang muncul di terminal, biasanya **<http://localhost:5173>**.
Untuk menghentikan aplikasi, tekan `Ctrl + C` di terminal.

> Tips: klik **"Contoh SRT bermasalah"** di halaman utama untuk langsung mencoba tanpa file sendiri.

### Perintah lain

| Perintah | Fungsi |
| --- | --- |
| `npm test` | Menjalankan semua tes otomatis |
| `npm run build` | Membuat versi siap online di folder `dist/` |
| `npm run preview` | Mencoba hasil `build` di komputer sendiri |

### Menaruh aplikasi online

Hasil `npm run build` (folder `dist/`) adalah file statis biasa. Folder itu bisa diunggah ke
hosting statis gratis seperti Netlify, Vercel, Cloudflare Pages, atau GitHub Pages. Tidak perlu server khusus.

---

## Cara memakai

1. Unggah file `.srt` atau `.vtt`.
2. Lihat **Daftar masalah** di kiri. Setiap masalah menampilkan baris, nomor subtitle, timestamp, penjelasan, dan saran.
3. Klik **Terapkan saran** untuk satu masalah, atau **Perbaiki semua yang aman** untuk semuanya sekaligus.
   - Saran bertanda **"Terapkan perkiraan"** adalah tebakan otomatis (misalnya waktu yang rusak).
     Saran ini tidak ikut "Perbaiki semua", jadi terapkan satu per satu lalu periksa hasilnya.
   - Masalah bertanda **"Perlu diperbaiki manual"** harus diubah lewat tombol **Edit** di daftar Subtitle.
4. Klik sebuah subtitle di kanan untuk melihat masalah subtitle itu saja.
5. Klik **Unduh sebagai .SRT** atau **.VTT**. File hasil diberi nama `namafile.fixed.srt`.

---

## Struktur proyek

```
Subtitle-QA/
├── index.html            ← kerangka halaman
├── public/favicon.svg    ← ikon
├── samples/              ← file contoh untuk dicoba & dites
├── src/
│   ├── main.js           ← titik awal aplikasi
│   ├── styles.css        ← tampilan
│   ├── core/             ← LOGIKA UTAMA (tanpa browser, bisa dipakai di backend/MCP)
│   │   ├── parser.js     ← membaca SRT/VTT
│   │   ├── checks.js     ← semua pemeriksaan
│   │   ├── fixes.js      ← semua perbaikan otomatis
│   │   ├── serializer.js ← menulis SRT/VTT
│   │   ├── time.js       ← membaca/menulis timestamp
│   │   ├── text.js       ← panjang teks, rapikan spasi, susun ulang baris
│   │   ├── glossary.js   ← glosarium istilah
│   │   ├── decode.js     ← deteksi encoding file
│   │   └── settings.js   ← batas bawaan (42 karakter, dll.)
│   ├── ai/               ← modul AI yang bisa disambungkan nanti
│   ├── i18n/             ← teks Bahasa Indonesia & English
│   └── ui/               ← tampilan & interaksi
├── tests/                ← tes otomatis (npm test)
└── docs/
    ├── ARCHITECTURE.md   ← penjelasan arsitektur & rencana backend/MCP
    └── AI-INTEGRATION.md ← cara menghubungkan API AI
```

Penjelasan lebih lengkap: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Privasi

- File dibaca dengan JavaScript di browser dan tidak dikirim ke mana pun.
- Yang disimpan di browser (localStorage) hanya pilihan bahasa dan pengaturan pemeriksaan, bukan isi file.
- Jika nanti AI diaktifkan, teks subtitle **baru dikirim** ke backend AI setelah pengguna menekan tombol
  "Jalankan pemeriksaan AI", dan aplikasi memberi tahu hal ini dengan jelas.

## Lisensi

Lihat [LICENSE](LICENSE).
