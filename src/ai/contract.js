/**
 * "Kontrak" data antara aplikasi dan layanan AI.
 *
 * File ini JavaScript murni (tanpa browser) sehingga bisa dipakai ulang oleh
 * backend atau MCP server nanti. Detail lengkap: docs/AI-INTEGRATION.md
 */
import { hasValidTiming } from '../core/fixes.js';

export const AI_CONTRACT_VERSION = 1;
export const AI_CATEGORIES = ['terminology', 'translation', 'grammar', 'other'];
const SEVERITIES = ['error', 'warning', 'info'];

export class AiContractError extends Error {
  constructor(message) {
    super(message);
    this.name = 'AiContractError';
  }
}

/**
 * Membuat permintaan yang dikirim ke layanan AI.
 * @param {object} doc  dokumen subtitle
 * @param {{ glossary?: Array, language?: string, sourceLanguage?: string }} options
 */
export function buildAiReviewRequest(doc, options = {}) {
  return {
    version: AI_CONTRACT_VERSION,
    format: doc.format,
    language: options.language ?? null,
    sourceLanguage: options.sourceLanguage ?? null,
    glossary: options.glossary ?? [],
    checks: ['terminology', 'translation'],
    cues: doc.cues.filter(hasValidTiming).map((cue) => ({
      id: cue.id,
      start: cue.start,
      end: cue.end,
      text: cue.text,
    })),
  };
}

/**
 * Memeriksa jawaban dari layanan AI. Jawaban yang tidak sesuai kontrak ditolak,
 * sehingga aplikasi tidak pernah menampilkan data yang tidak jelas asalnya.
 *
 * @returns {{ findings: Array, dropped: number }}
 */
export function parseAiReviewResponse(json, doc) {
  if (!json || typeof json !== 'object' || !Array.isArray(json.findings)) {
    throw new AiContractError('Response must be an object with a "findings" array.');
  }
  const ids = new Set(doc.cues.map((c) => c.id));
  const findings = [];
  let dropped = 0;

  json.findings.forEach((f, n) => {
    const valid =
      f &&
      typeof f === 'object' &&
      ids.has(f.cueId) &&
      typeof f.message === 'string' &&
      f.message.trim() !== '';
    if (!valid) {
      dropped++;
      return;
    }
    findings.push({
      id: `ai:${f.cueId}:${n}`,
      cueId: f.cueId,
      category: AI_CATEGORIES.includes(f.category) ? f.category : 'other',
      severity: SEVERITIES.includes(f.severity) ? f.severity : 'warning',
      message: f.message.trim(),
      suggestion: typeof f.suggestion === 'string' ? f.suggestion.trim() : '',
      replacementText: typeof f.replacementText === 'string' ? f.replacementText : null,
    });
  });

  return { findings, dropped };
}
