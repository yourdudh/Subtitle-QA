/**
 * Panel pemeriksaan AI.
 * Jika AI belum terhubung, panel hanya menjelaskan statusnya: tidak ada hasil palsu.
 */
import { t } from '../i18n/index.js';
import { escapeHtml } from './dom.js';

export function renderAiPanel(root, state, { onRun, onApply }) {
  const { provider, status, findings, error, version, applied = 0 } = state.ai;
  const connected = Boolean(provider && provider.connected);

  const head = `<div class="ai__head">
    <h2 id="ai-title">${escapeHtml(t('ai.title'))}</h2>
    <span class="badge ${connected ? 'badge--on' : 'badge--off'}">${escapeHtml(t(connected ? 'ai.badge.on' : 'ai.badge.off'))}</span>
  </div>`;

  const willCheck = `<p>${escapeHtml(t(connected ? 'ai.checks' : 'ai.willCheck'))}</p>
    <ul>
      <li>${escapeHtml(t('ai.check.terminology'))}</li>
      <li>${escapeHtml(t('ai.check.translation'))}</li>
    </ul>`;

  if (!connected) {
    root.innerHTML = `${head}
      <p>${escapeHtml(t('ai.offText'))}</p>
      ${willCheck}
      <p>${escapeHtml(t('ai.offLocal'))}</p>
      <p class="ai__dev">${escapeHtml(t('ai.offDev')).replace('docs/AI-INTEGRATION.md', '<code>docs/AI-INTEGRATION.md</code>')}</p>`;
    return;
  }

  let body = '';
  if (status === 'error') {
    body = `<p class="ai__error" role="alert">${escapeHtml(t('ai.error', { message: error }))}</p>`;
  } else if (status === 'done') {
    const stale = version !== state.version ? `<p>${escapeHtml(t('ai.stale'))}</p>` : '';
    body =
      stale +
      (findings.length === 0
        ? `<p>${escapeHtml(t(applied > 0 ? 'ai.allHandled' : 'ai.noFindings'))}</p>`
        : `<p><strong>${escapeHtml(t('ai.findings', { count: findings.length }))}</strong></p>
           <div class="ai__results">${findings.map((f) => findingCard(f, state)).join('')}</div>`);
  }

  root.innerHTML = `${head}
    <p>${escapeHtml(t('ai.onText', { provider: provider.name }))}</p>
    ${willCheck}
    <div class="ai__actions">
      <button type="button" class="btn btn--secondary" data-ai="run" ${status === 'running' ? 'disabled' : ''}>
        ${escapeHtml(t(status === 'running' ? 'ai.running' : 'ai.run'))}</button>
    </div>
    ${body}`;

  root.querySelector('[data-ai="run"]').addEventListener('click', onRun);
  root.querySelectorAll('[data-ai-apply]').forEach((btn) =>
    btn.addEventListener('click', () => onApply(btn.dataset.aiApply)),
  );
}

function findingCard(f, state) {
  const index = state.doc.cues.findIndex((c) => c.id === f.cueId);
  const replacement =
    f.replacementText != null
      ? `<div class="issue__fix"><div class="issue__fix-text"><pre class="preview">${escapeHtml(f.replacementText)}</pre></div>
         <button type="button" class="btn btn--primary btn--sm" data-ai-apply="${escapeHtml(f.id)}">${escapeHtml(t('ai.apply'))}</button></div>`
      : '';
  return `<article class="issue issue--${f.severity}">
    <div class="issue__title"><span class="sev sev--${f.severity}">${escapeHtml(t(`ai.category.${f.category}`))}</span>
      ${escapeHtml(index >= 0 ? t('issues.cue', { number: index + 1 }) : '')}</div>
    <p class="issue__desc">${escapeHtml(f.message)}</p>
    ${f.suggestion ? `<p class="issue__meta">${escapeHtml(t('issues.suggestion'))}: ${escapeHtml(f.suggestion)}</p>` : ''}
    ${replacement}
  </article>`;
}
