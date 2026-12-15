/**
 * Penyedia (provider) AI.
 *
 * Setiap provider punya bentuk yang sama:
 * {
 *   id: string,
 *   name: string,             // nama yang ditampilkan ke pengguna
 *   connected: boolean,       // false = belum bisa dipakai
 *   review(doc, options): Promise<{ findings, dropped }>
 * }
 *
 * Untuk menambah penyedia baru (misalnya langsung ke API tertentu lewat backend),
 * buat fungsi seperti createHttpProvider lalu pilih di createAiProvider.
 */
import { buildAiReviewRequest, parseAiReviewResponse } from './contract.js';

export class AiNotConnectedError extends Error {
  constructor() {
    super('AI provider is not connected.');
    this.name = 'AiNotConnectedError';
  }
}

/** Provider bawaan: belum terhubung. Tidak pernah mengembalikan hasil. */
export const notConnectedProvider = Object.freeze({
  id: 'none',
  name: 'AI',
  connected: false,
  async review() {
    throw new AiNotConnectedError();
  },
});

/**
 * Provider yang mengirim permintaan ke backend Anda sendiri (bukan langsung ke API AI,
 * agar API key tidak pernah ada di browser).
 * Backend menerima JSON dari buildAiReviewRequest dan membalas { findings: [...] }.
 *
 * @param {{ endpoint: string, name?: string, fetchFn?: typeof fetch }} config
 */
export function createHttpProvider({ endpoint, name = 'AI', fetchFn } = {}) {
  if (!endpoint) return notConnectedProvider;
  return {
    id: 'http',
    name,
    connected: true,
    async review(doc, options = {}) {
      const doFetch = fetchFn ?? globalThis.fetch.bind(globalThis);
      const response = await doFetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildAiReviewRequest(doc, options)),
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return parseAiReviewResponse(await response.json(), doc);
    },
  };
}

/**
 * Memilih provider berdasarkan konfigurasi.
 * Tanpa konfigurasi → notConnectedProvider (tidak ada hasil AI).
 */
export function createAiProvider(config = {}) {
  if (config.endpoint) return createHttpProvider(config);
  return notConnectedProvider;
}
