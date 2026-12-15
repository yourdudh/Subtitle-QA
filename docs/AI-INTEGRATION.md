# Menghubungkan pemeriksaan AI

Saat ini modul AI **belum terhubung**. Aplikasi menampilkan status "Belum terhubung" dan
**tidak pernah membuat hasil AI palsu**.

## Kenapa butuh backend?

API AI memakai **API key** yang bersifat rahasia. Jika key ditaruh di kode browser, siapa pun
bisa mencurinya. Karena itu aplikasi web hanya berbicara dengan **backend Anda sendiri**, lalu backend
yang memanggil penyedia AI (Claude, OpenAI, Gemini, dll.).

```
Browser (Subtitle QA)  →  Backend Anda (menyimpan API key)  →  Penyedia AI
```

## Cara mengaktifkan

1. Buat backend dengan endpoint `POST` yang mengikuti kontrak di bawah.
2. Buat file `.env` di folder proyek (lihat `.env.example`):

   ```
   VITE_AI_ENDPOINT=https://backend-anda.com/api/ai-review
   VITE_AI_NAME=Claude
   ```

3. Jalankan ulang `npm run dev` (atau `npm run build`).

Panel AI akan berubah menjadi "Terhubung" dan menampilkan tombol **Jalankan pemeriksaan AI**.
Teks subtitle hanya dikirim setelah pengguna menekan tombol itu.

## Kontrak data (versi 1)

Kode kontrak ada di `src/ai/contract.js`.

### Permintaan (browser → backend)

```json
{
  "version": 1,
  "format": "srt",
  "language": "id",
  "sourceLanguage": null,
  "glossary": [{ "preferred": "email", "variants": ["e-mail", "surel"] }],
  "checks": ["terminology", "translation"],
  "cues": [
    { "id": 1, "start": 1000, "end": 3500, "text": "Selamat datang." }
  ]
}
```

- `start`/`end` dalam milidetik.
- `id` adalah id internal subtitle. Pakai id ini lagi di jawaban.

### Jawaban (backend → browser)

```json
{
  "findings": [
    {
      "cueId": 1,
      "category": "terminology",
      "severity": "warning",
      "message": "Istilah 'e-mail' tidak konsisten dengan subtitle lain.",
      "suggestion": "Gunakan 'email'.",
      "replacementText": "Selamat datang di email Anda."
    }
  ]
}
```

| Field | Wajib | Keterangan |
| --- | --- | --- |
| `cueId` | ya | Harus id yang ada di permintaan. Jika tidak, temuan dibuang. |
| `message` | ya | Penjelasan singkat. |
| `category` | tidak | `terminology`, `translation`, `grammar`, atau `other` |
| `severity` | tidak | `error`, `warning` (bawaan), atau `info` |
| `suggestion` | tidak | Saran dalam kalimat |
| `replacementText` | tidak | Teks pengganti lengkap. Jika ada, muncul tombol "Ganti teks". |

Jawaban yang tidak sesuai kontrak ditolak dan ditampilkan sebagai error, bukan sebagai hasil.

## Contoh backend minimal (Node.js + Claude)

Contoh ini **belum termasuk** di proyek. Ini gambaran untuk tahap berikutnya.

```js
// backend/ai-review.js (contoh)
import Anthropic from '@anthropic-ai/sdk';
const client = new Anthropic(); // membaca ANTHROPIC_API_KEY dari environment server

export async function aiReview(request) {
  const message = await client.messages.create({
    model: 'claude-sonnet-5-5',
    max_tokens: 4096,
    system:
      'Anda pemeriksa kualitas subtitle. Periksa konsistensi istilah dan kualitas terjemahan. ' +
      'Balas HANYA JSON: {"findings":[{"cueId","category","severity","message","suggestion","replacementText"}]}. ' +
      'Jika tidak ada masalah, balas {"findings":[]}.',
    messages: [{ role: 'user', content: JSON.stringify(request) }],
  });
  return JSON.parse(message.content[0].text);
}
```

Untuk penyedia lain, cukup ganti isi fungsi `aiReview`. Bentuk permintaan dan jawabannya tetap sama.
