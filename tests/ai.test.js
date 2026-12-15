import { describe, it, expect, vi } from 'vitest';
import { parseSubtitle } from '../src/core/index.js';
import {
  createAiProvider,
  notConnectedProvider,
  AiNotConnectedError,
  buildAiReviewRequest,
  parseAiReviewResponse,
  AiContractError,
} from '../src/ai/index.js';

const doc = parseSubtitle('1\n00:00:01,000 --> 00:00:02,000\nHalo\n\n2\n00:00:03,000 --> 00:00:04,000\nDunia\n', {
  fileName: 'a.srt',
});

describe('AI provider', () => {
  it('tanpa konfigurasi: belum terhubung dan tidak pernah memberi hasil', async () => {
    const provider = createAiProvider({});
    expect(provider).toBe(notConnectedProvider);
    expect(provider.connected).toBe(false);
    await expect(provider.review(doc)).rejects.toBeInstanceOf(AiNotConnectedError);
  });

  it('dengan endpoint: mengirim permintaan dan memvalidasi jawaban', async () => {
    const fetchFn = vi.fn(async () => ({
      ok: true,
      json: async () => ({
        findings: [
          { cueId: 1, category: 'translation', severity: 'warning', message: 'Kurang alami', replacementText: 'Hai' },
          { cueId: 999, message: 'cue tidak ada' },
        ],
      }),
    }));
    const provider = createAiProvider({ endpoint: 'https://backend.example/api/ai-review', fetchFn });
    expect(provider.connected).toBe(true);
    const result = await provider.review(doc, { language: 'id' });
    expect(fetchFn).toHaveBeenCalledOnce();
    const body = JSON.parse(fetchFn.mock.calls[0][1].body);
    expect(body.cues).toHaveLength(2);
    expect(result.findings).toHaveLength(1);
    expect(result.dropped).toBe(1);
    expect(result.findings[0]).toMatchObject({ cueId: 1, category: 'translation', replacementText: 'Hai' });
  });

  it('error HTTP diteruskan, bukan diganti hasil palsu', async () => {
    const provider = createAiProvider({ endpoint: 'x', fetchFn: async () => ({ ok: false, status: 500 }) });
    await expect(provider.review(doc)).rejects.toThrow('HTTP 500');
  });
});

describe('kontrak AI', () => {
  it('buildAiReviewRequest berisi subtitle dan glosarium', () => {
    const req = buildAiReviewRequest(doc, { glossary: [{ preferred: 'email', variants: ['e-mail'] }] });
    expect(req).toMatchObject({ version: 1, format: 'srt', checks: ['terminology', 'translation'] });
    expect(req.cues[0]).toEqual({ id: 1, start: 1000, end: 2000, text: 'Halo' });
  });

  it('parseAiReviewResponse menolak jawaban yang tidak sesuai', () => {
    expect(() => parseAiReviewResponse(null, doc)).toThrow(AiContractError);
    expect(() => parseAiReviewResponse({ result: 'ok' }, doc)).toThrow(AiContractError);
  });
});
