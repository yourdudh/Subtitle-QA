/**
 * Aplikasi web Subtitle QA.
 *
 * Alurnya sederhana:
 *   1. Pengguna memilih file → dibaca di browser → parseSubtitle()
 *   2. analyze() menghasilkan daftar masalah
 *   3. Setiap perubahan (perbaiki/edit/undo) → commit() → analisis ulang → render()
 *   4. Unduh → serialize() → file dibuat langsung di browser
 *
 * Tidak ada data yang dikirim ke server.
 */
import * as core from '../core/index.js';
import { t, getLanguage, setLanguage, onLanguageChange, translateStatic } from '../i18n/index.js';
import { $, $$, escapeHtml, showToast, debounce, downloadText } from './dom.js';
import { describeIssue, formatTime, formatSeconds } from './format.js';
import { renderAiPanel } from './aiPanel.js';
import sampleSrt from '../../samples/contoh-bermasalah.srt?raw';
import sampleVtt from '../../samples/contoh-bermasalah.vtt?raw';

const MAX_FILE_SIZE = 5 * 1024 * 1024;
const PAGE_SIZE = 200;
const HISTORY_LIMIT = 50;
const SETTINGS_KEY = 'subtitle-qa:settings';
const SEVERITIES = ['error', 'warning', 'info'];

const state = {
  fileName: '',
  originalText: '',
  encoding: 'utf-8',
  doc: null,
  issues: [],
  history: [],
  edited: false,
  version: 0,
  filter: 'all',
  cueFilter: null,
  issueLimit: PAGE_SIZE,
  editingCueId: null,
  editDraft: null, // isi form edit yang belum disimpan
  editError: '',
  settings: loadSettings(),
  ai: { provider: null, status: 'idle', findings: [], dropped: 0, error: null, version: null },
};

// ================= Pengaturan =================

function loadSettings() {
  const defaults = { ...core.DEFAULT_SETTINGS, glossaryText: '' };
  try {
    const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) || 'null');
    return saved ? { ...defaults, ...saved } : defaults;
  } catch {
    return defaults;
  }
}

function saveSettings() {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(state.settings));
  } catch {
    /* abaikan */
  }
}

/** Pengaturan dalam bentuk yang dimengerti modul inti. */
function coreSettings() {
  const { glossaryText, ...rest } = state.settings;
  return core.normalizeSettings({ ...rest, glossary: core.parseGlossary(glossaryText) });
}

function fillSettingsForm() {
  const form = $('#settings-form');
  const s = state.settings;
  form.maxCharsPerLine.value = s.maxCharsPerLine;
  form.maxLines.value = s.maxLines;
  form.maxCps.value = s.maxCps;
  form.minDuration.value = s.minDurationMs / 1000;
  form.maxDuration.value = s.maxDurationMs / 1000;
  form.glossary.value = s.glossaryText;
}

function readSettingsForm() {
  const form = $('#settings-form');
  const n = (v, fallback) => (v === '' || !Number.isFinite(Number(v)) ? fallback : Number(v));
  const d = core.DEFAULT_SETTINGS;
  state.settings = {
    maxCharsPerLine: n(form.maxCharsPerLine.value, d.maxCharsPerLine),
    maxLines: n(form.maxLines.value, d.maxLines),
    maxCps: n(form.maxCps.value, d.maxCps),
    minDurationMs: Math.round(n(form.minDuration.value, d.minDurationMs / 1000) * 1000),
    maxDurationMs: Math.round(n(form.maxDuration.value, d.maxDurationMs / 1000) * 1000),
    glossaryText: form.glossary.value,
  };
}

// ================= Membuka file =================

function showUploadError(message) {
  const el = $('#upload-error');
  el.textContent = message;
  el.hidden = !message;
}

async function openFile(file) {
  showUploadError('');
  if (!file) return;
  if (!/\.(srt|vtt)$/i.test(file.name)) return showUploadError(t('upload.errorType'));
  if (file.size > MAX_FILE_SIZE) return showUploadError(t('upload.errorSize'));
  try {
    const { text, encoding } = core.decodeSubtitleBuffer(await file.arrayBuffer());
    openText(text, file.name, encoding);
  } catch (err) {
    console.error(err);
    showUploadError(t('upload.errorRead'));
  }
}

function openText(text, fileName, encoding = 'utf-8') {
  state.fileName = fileName;
  state.originalText = text;
  state.encoding = encoding;
  state.doc = core.parseSubtitle(text, { fileName });
  state.history = [];
  state.edited = false;
  state.version++;
  state.filter = 'all';
  state.cueFilter = null;
  state.issueLimit = PAGE_SIZE;
  stopEdit();
  state.ai = { ...state.ai, status: 'idle', findings: [], dropped: 0, error: null, version: null };
  analyzeNow();
  $('#upload-view').hidden = true;
  $('#workspace').hidden = false;
  render();
  window.scrollTo({ top: 0 });
}

function closeFile() {
  state.doc = null;
  $('#workspace').hidden = true;
  $('#upload-view').hidden = false;
  $('#file-input').value = '';
}

// ================= Mengubah dokumen =================

function analyzeNow() {
  state.issues = state.doc ? core.analyze(state.doc, coreSettings()) : [];
}

/** Menyimpan dokumen baru (dan versi lama ke riwayat untuk tombol Urungkan). */
function commit(newDoc) {
  state.history.push(state.doc);
  if (state.history.length > HISTORY_LIMIT) state.history.shift();
  state.doc = newDoc;
  state.edited = true;
  state.version++;
  analyzeNow();
  render();
}

function undo() {
  if (!state.history.length) return;
  state.doc = state.history.pop();
  state.edited = state.history.length > 0;
  state.version++;
  stopEdit();
  analyzeNow();
  render();
  showToast(t('toast.undone'));
}

function resetToOriginal() {
  const { originalText, fileName, encoding } = state;
  openText(originalText, fileName, encoding);
  showToast(t('toast.reset'));
}

function applyIssue(issueId) {
  const issue = state.issues.find((i) => i.id === issueId);
  if (!issue) return;
  const result = core.applyFix(state.doc, issue, coreSettings());
  if (result.applied) {
    commit(result.doc);
    showToast(t('toast.applied'));
  } else {
    showToast(t('toast.notApplied'), { warn: true });
  }
}

function fixAll() {
  const result = core.applyAllSafeFixes(state.doc, coreSettings());
  if (result.applied) {
    commit(result.doc);
    showToast(t('toast.fixed', { count: result.applied }));
  } else {
    showToast(t('toast.nothing'));
  }
}

function download(format) {
  const { content, skipped } = core.serialize(state.doc, format);
  const base = state.fileName.replace(/\.(srt|vtt)$/i, '') || 'subtitle';
  const name = `${base}.fixed.${format}`;
  downloadText(content, name, format === 'vtt' ? 'text/vtt' : 'application/x-subrip');
  showToast(t('toast.downloaded', { name }));
  if (skipped) showToast(t('toast.skipped', { count: skipped }), { warn: true, duration: 6000 });
}

// ================= Edit subtitle =================

function stopEdit() {
  state.editingCueId = null;
  state.editDraft = null;
  state.editError = '';
}

function startEdit(cueId) {
  stopEdit();
  state.editingCueId = cueId;
  renderCues();
  const input = $(`[data-cue-id="${cueId}"] textarea`);
  if (input) input.focus();
}

/** Menyimpan isi form edit sebelum tampilan digambar ulang, agar ketikan tidak hilang. */
function stashEditDraft() {
  const form = $('.cue-edit');
  if (!form || Number(form.dataset.cueId) !== state.editingCueId) return;
  state.editDraft = { start: form.start.value, end: form.end.value, text: form.text.value };
}

function saveEdit(form) {
  const cueId = Number(form.dataset.cueId);
  const start = core.parseTimestamp(form.start.value, state.doc.format).ms;
  const end = core.parseTimestamp(form.end.value, state.doc.format).ms;
  if (start == null || end == null) {
    state.editError = t('cues.invalidTime');
    renderCues();
    return;
  }
  const draft = core.cloneDoc(state.doc);
  const cue = draft.cues.find((c) => c.id === cueId);
  if (!cue) return;
  cue.start = start;
  cue.end = end;
  cue.timingStatus = 'ok';
  cue.rawTiming = null;
  delete cue.flags.timestampFormat;
  cue.text = form.text.value.replace(/\r\n?/g, '\n');
  stopEdit();
  commit(draft);
  showToast(t('toast.saved'));
}

function deleteCue(cueId) {
  const draft = core.cloneDoc(state.doc);
  draft.cues = draft.cues.filter((c) => c.id !== cueId);
  stopEdit();
  if (state.cueFilter === cueId) state.cueFilter = null;
  commit(draft);
  showToast(t('toast.deleted'));
}

function focusCue(cueId) {
  const el = $(`#cue-list [data-cue-id="${cueId}"]`);
  if (!el) return;
  $$('#cue-list .cue.is-selected').forEach((n) => n.classList.remove('is-selected'));
  el.classList.add('is-selected', 'is-flash');
  el.scrollIntoView({ block: 'center', behavior: 'smooth' });
  setTimeout(() => el.classList.remove('is-flash'), 900);
}

// ================= Render =================

function render() {
  if (!state.doc) return;
  renderSummary();
  renderToolbar();
  renderIssues();
  renderCues();
  renderAi();
}

function renderSummary() {
  const sum = core.summarize(state.issues);
  $('#file-name').textContent = state.fileName;
  $('#file-name').title = state.fileName;
  $('#file-format').textContent = state.doc.format.toUpperCase();
  $('#file-edited').hidden = !state.edited;

  const stat = (cls, label, value) =>
    `<span class="stat ${cls}"><strong>${value}</strong>${escapeHtml(label)}</span>`;
  $('#stats').innerHTML =
    stat('', t('summary.cues'), state.doc.cues.length) +
    stat('stat--error', t('summary.errors'), sum.error) +
    stat('stat--warning', t('summary.warnings'), sum.warning) +
    stat('stat--info', t('summary.infos'), sum.info);

  const note = $('#encoding-note');
  note.hidden = state.encoding === 'utf-8';
  note.textContent = t('summary.encoding', { encoding: state.encoding.toUpperCase() });
}

function renderToolbar() {
  const sum = core.summarize(state.issues);
  const fixAllBtn = $('#btn-fix-all');
  fixAllBtn.textContent = t('toolbar.fixAll', { count: sum.safeFixable });
  fixAllBtn.disabled = sum.safeFixable === 0;
  $('#btn-undo').disabled = state.history.length === 0;
  $('#btn-reset').disabled = !state.edited;
  $$('[data-download]').forEach((btn) => {
    btn.textContent = t('toolbar.downloadAs', { format: '.' + btn.dataset.download.toUpperCase() });
    btn.disabled = state.doc.cues.length === 0;
  });
  $('#unresolved-note').textContent = sum.error ? t('toolbar.unresolved', { count: sum.error }) : '';
}

function renderIssues() {
  const counts = { all: state.issues.length, error: 0, warning: 0, info: 0 };
  state.issues.forEach((i) => counts[i.severity]++);

  $('#issue-tabs').innerHTML = ['all', ...SEVERITIES]
    .map(
      (f) =>
        `<button type="button" class="tab" role="tab" data-filter="${f}" aria-selected="${state.filter === f}">` +
        `${escapeHtml(t(`issues.filter.${f}`))}<span class="tab__count">${counts[f]}</span></button>`,
    )
    .join('');

  const chip = $('#cue-filter');
  const cueIndex = state.cueFilter == null ? -1 : state.doc.cues.findIndex((c) => c.id === state.cueFilter);
  if (cueIndex < 0) state.cueFilter = null;
  chip.hidden = state.cueFilter == null;
  if (state.cueFilter != null) {
    chip.innerHTML = `<span>${escapeHtml(t('issues.forCue', { number: cueIndex + 1 }))}</span>
      <button type="button" class="link-btn" data-action="clear-cue-filter">${escapeHtml(t('issues.showAll'))}</button>`;
  }

  const list = state.issues.filter(
    (i) =>
      (state.filter === 'all' || i.severity === state.filter) &&
      (state.cueFilter == null || i.cueId === state.cueFilter),
  );

  const box = $('#issue-list');
  if (state.issues.length === 0) {
    box.innerHTML = `<p class="empty empty--ok">${escapeHtml(t('issues.empty'))}</p>`;
    return;
  }
  if (list.length === 0) {
    box.innerHTML = `<p class="empty">${escapeHtml(t('issues.emptyFilter'))}</p>`;
    return;
  }

  const shown = list.slice(0, state.issueLimit);
  let html = shown.map(issueCard).join('');
  if (list.length > shown.length) {
    html += `<button type="button" class="btn btn--secondary more" data-action="more">${escapeHtml(
      t('issues.more', { count: Math.min(PAGE_SIZE, list.length - shown.length) }),
    )}</button>`;
  }
  box.innerHTML = html;
}

function issueCard(issue) {
  const fmt = state.doc.format;
  const d = describeIssue(issue, fmt);
  const meta = [];
  if (issue.line != null) meta.push(escapeHtml(t('issues.line', { line: issue.line })));
  meta.push(
    escapeHtml(issue.cueNumber != null ? t('issues.cue', { number: issue.cueNumber }) : t('issues.file')),
  );
  if (issue.start != null || issue.end != null) {
    meta.push(
      `<span class="mono">${escapeHtml(formatTime(issue.start, fmt))} → ${escapeHtml(formatTime(issue.end, fmt))}</span>`,
    );
  }

  let fix = '';
  if (d.suggestion) {
    const review = !issue.fix.safe;
    fix = `<div class="issue__fix">
      <div class="issue__fix-text">
        <span class="issue__fix-label">${escapeHtml(t('issues.suggestion'))}:</span>${escapeHtml(d.suggestion)}
        ${d.preview ? `<pre class="preview">${escapeHtml(d.preview)}</pre>` : ''}
        ${review ? `<span class="issue__hint">${escapeHtml(t('issues.reviewHint'))}</span>` : ''}
      </div>
      <button type="button" class="btn btn--primary btn--sm" data-action="apply" data-issue-id="${escapeHtml(issue.id)}">
        ${escapeHtml(t(review ? 'issues.applyReview' : 'issues.apply'))}</button>
    </div>`;
  } else if (d.manual) {
    fix = `<div class="issue__fix"><div class="issue__fix-text issue__manual">
      <span class="issue__fix-label">${escapeHtml(t('issues.manual'))}:</span>${escapeHtml(d.manual)}</div></div>`;
  }

  const show =
    issue.cueId != null
      ? `<button type="button" class="btn btn--ghost btn--sm" data-action="show" data-cue-id="${issue.cueId}">${escapeHtml(t('issues.show'))}</button>`
      : '';

  return `<article class="issue issue--${issue.severity}">
    <div class="issue__top">
      <div>
        <div class="issue__title"><span class="sev sev--${issue.severity}">${escapeHtml(t(`severity.${issue.severity}`))}</span>${escapeHtml(d.title)}</div>
        <div class="issue__meta">${meta.join(' · ')}</div>
      </div>
      ${show}
    </div>
    <p class="issue__desc">${escapeHtml(d.desc)}</p>
    ${fix}
  </article>`;
}

function renderCues() {
  stashEditDraft();
  const fmt = state.doc.format;
  const byCue = new Map();
  for (const issue of state.issues) {
    if (issue.cueId == null) continue;
    const entry = byCue.get(issue.cueId) || { error: 0, warning: 0, info: 0 };
    entry[issue.severity]++;
    byCue.set(issue.cueId, entry);
  }

  $('#cue-count').textContent = String(state.doc.cues.length);
  $('#cue-list').innerHTML =
    state.doc.cues.map((cue, i) => cueRow(cue, i, byCue.get(cue.id), fmt)).join('') ||
    `<p class="empty">${escapeHtml(t('issues.empty'))}</p>`;
}

function cueRow(cue, index, counts, fmt) {
  const worst = counts ? SEVERITIES.find((s) => counts[s] > 0) : null;
  const badTiming = cue.timingStatus !== 'ok';
  const time = badTiming
    ? `<span class="cue__time cue__time--bad">${escapeHtml(cue.rawTiming || t('cues.noTiming'))}</span>`
    : `<span class="cue__time">${escapeHtml(formatTime(cue.start, fmt))} → ${escapeHtml(formatTime(cue.end, fmt))}</span>`;
  const badges = counts
    ? SEVERITIES.filter((s) => counts[s])
        .map((s) => `<span class="count count--${s}">${counts[s]}</span>`)
        .join('')
    : '';
  const empty = cue.text.trim() === '';
  const duration =
    !badTiming && cue.end > cue.start ? ` · ${escapeHtml(formatSeconds(cue.end - cue.start))}` : '';

  const editing = state.editingCueId === cue.id;
  return `<div class="cue${worst ? ` cue--${worst}` : ''}${state.cueFilter === cue.id ? ' is-selected' : ''}" data-cue-id="${cue.id}" data-action="select">
    <div class="cue__head">
      <span class="cue__num">#${index + 1}</span>
      ${time}
      <span class="cue__badges">${badges}
        ${editing ? '' : `<button type="button" class="btn btn--ghost btn--sm" data-action="edit" data-cue-id="${cue.id}">${escapeHtml(t('cues.edit'))}</button>`}
      </span>
    </div>
    ${
      editing
        ? editForm(cue, fmt)
        : `<p class="cue__text${empty ? ' cue__text--empty' : ''}">${escapeHtml(empty ? t('cues.empty') : cue.text)}</p>
           <div class="cue__meta">${escapeHtml(t('issues.line', { line: cue.line }))} · ${escapeHtml(
             t('cues.chars', { count: core.readingChars(cue.text) }),
           )}${duration}</div>`
    }
  </div>`;
}

function editForm(cue, fmt) {
  const draft = state.editDraft || {
    start: cue.start != null ? formatTime(cue.start, fmt) : '',
    end: cue.end != null ? formatTime(cue.end, fmt) : '',
    text: cue.text,
  };
  return `<form class="cue-edit" data-cue-id="${cue.id}">
    <label>${escapeHtml(t('cues.start'))}<input name="start" value="${escapeHtml(draft.start)}" placeholder="00:00:01,000" required /></label>
    <label>${escapeHtml(t('cues.end'))}<input name="end" value="${escapeHtml(draft.end)}" placeholder="00:00:03,000" required /></label>
    <label class="cue-edit__text">${escapeHtml(t('cues.text'))}<textarea name="text" rows="3">${escapeHtml(draft.text)}</textarea></label>
    ${state.editError ? `<p class="cue-edit__error" role="alert">${escapeHtml(state.editError)}</p>` : ''}
    <div class="cue-edit__actions">
      <button type="button" class="btn btn--ghost btn--sm btn--danger" data-action="delete" data-cue-id="${cue.id}">${escapeHtml(t('cues.delete'))}</button>
      <button type="button" class="btn btn--ghost btn--sm" data-action="cancel">${escapeHtml(t('cues.cancel'))}</button>
      <button type="submit" class="btn btn--primary btn--sm">${escapeHtml(t('cues.save'))}</button>
    </div>
  </form>`;
}

function renderAi() {
  renderAiPanel($('#ai-panel'), state, {
    onRun: runAiReview,
    onApply: applyAiFinding,
  });
}

// ================= AI =================

async function runAiReview() {
  const provider = state.ai.provider;
  if (!provider || !provider.connected) return;
  state.ai.status = 'running';
  state.ai.error = null;
  renderAi();
  try {
    const { findings, dropped } = await provider.review(state.doc, {
      glossary: coreSettings().glossary,
      language: getLanguage(),
    });
    state.ai = { ...state.ai, status: 'done', findings, dropped, applied: 0, version: state.version };
  } catch (err) {
    state.ai = { ...state.ai, status: 'error', error: err.message || String(err) };
  }
  renderAi();
}

function applyAiFinding(findingId) {
  const finding = state.ai.findings.find((f) => f.id === findingId);
  if (!finding || finding.replacementText == null) return;
  const draft = core.cloneDoc(state.doc);
  const cue = draft.cues.find((c) => c.id === finding.cueId);
  if (!cue) return showToast(t('toast.notApplied'), { warn: true });
  cue.text = finding.replacementText;
  state.ai.findings = state.ai.findings.filter((f) => f.id !== findingId);
  state.ai.applied = (state.ai.applied || 0) + 1;
  commit(draft);
  state.ai.version = state.version; // perubahan ini berasal dari AI sendiri
  renderAi();
  showToast(t('toast.applied'));
}

// ================= Event =================

function bindEvents() {
  // Bahasa
  $$('[data-lang]').forEach((btn) => btn.addEventListener('click', () => setLanguage(btn.dataset.lang)));

  // Unggah
  const input = $('#file-input');
  input.addEventListener('change', () => openFile(input.files[0]));
  const zone = $('#dropzone');
  ['dragenter', 'dragover'].forEach((ev) =>
    zone.addEventListener(ev, (e) => {
      e.preventDefault();
      zone.classList.add('is-dragging');
    }),
  );
  ['dragleave', 'drop'].forEach((ev) =>
    zone.addEventListener(ev, () => zone.classList.remove('is-dragging')),
  );
  zone.addEventListener('drop', (e) => {
    e.preventDefault();
    openFile(e.dataTransfer.files[0]);
  });
  // Mencegah browser membuka file jika dilepas di luar area unggah.
  window.addEventListener('dragover', (e) => e.preventDefault());
  window.addEventListener('drop', (e) => e.preventDefault());

  $$('[data-sample]').forEach((btn) =>
    btn.addEventListener('click', () => {
      const isVtt = btn.dataset.sample === 'vtt';
      openText(isVtt ? sampleVtt : sampleSrt, isVtt ? 'contoh-bermasalah.vtt' : 'contoh-bermasalah.srt');
    }),
  );

  // Toolbar
  $('#btn-fix-all').addEventListener('click', fixAll);
  $('#btn-undo').addEventListener('click', undo);
  $('#btn-reset').addEventListener('click', resetToOriginal);
  $('#btn-new').addEventListener('click', closeFile);
  $$('[data-download]').forEach((btn) => btn.addEventListener('click', () => download(btn.dataset.download)));

  // Pengaturan
  const onSettings = debounce(() => {
    readSettingsForm();
    saveSettings();
    if (state.doc) {
      analyzeNow();
      render();
    }
  }, 300);
  $('#settings-form').addEventListener('input', onSettings);
  $('#settings-form').addEventListener('submit', (e) => e.preventDefault());
  $('#btn-settings-reset').addEventListener('click', () => {
    state.settings = { ...core.DEFAULT_SETTINGS, glossaryText: '' };
    saveSettings();
    fillSettingsForm();
    if (state.doc) {
      analyzeNow();
      render();
    }
  });

  // Daftar masalah
  $('#issue-tabs').addEventListener('click', (e) => {
    const btn = e.target.closest('[data-filter]');
    if (!btn) return;
    state.filter = btn.dataset.filter;
    state.issueLimit = PAGE_SIZE;
    renderIssues();
  });
  $('#cue-filter').addEventListener('click', (e) => {
    if (!e.target.closest('[data-action="clear-cue-filter"]')) return;
    state.cueFilter = null;
    renderIssues();
    $$('#cue-list .cue.is-selected').forEach((n) => n.classList.remove('is-selected'));
  });
  $('#issue-list').addEventListener('click', (e) => {
    const btn = e.target.closest('[data-action]');
    if (!btn) return;
    if (btn.dataset.action === 'apply') applyIssue(btn.dataset.issueId);
    if (btn.dataset.action === 'show') focusCue(Number(btn.dataset.cueId));
    if (btn.dataset.action === 'more') {
      state.issueLimit += PAGE_SIZE;
      renderIssues();
    }
  });

  // Daftar subtitle
  const cueList = $('#cue-list');
  cueList.addEventListener('click', (e) => {
    if (e.target.closest('.cue-edit') && !e.target.closest('button')) return;
    const btn = e.target.closest('[data-action]');
    if (!btn) return;
    const action = btn.dataset.action;
    const cueId = Number(btn.dataset.cueId);
    if (action === 'edit') startEdit(cueId);
    else if (action === 'cancel') {
      stopEdit();
      renderCues();
    } else if (action === 'delete') deleteCue(cueId);
    else if (action === 'select') {
      state.cueFilter = state.cueFilter === cueId ? null : cueId;
      $$('#cue-list .cue').forEach((n) =>
        n.classList.toggle('is-selected', Number(n.dataset.cueId) === state.cueFilter),
      );
      renderIssues();
    }
  });
  cueList.addEventListener('submit', (e) => {
    e.preventDefault();
    saveEdit(e.target);
  });
}

// ================= Mulai =================

/**
 * @param {{ aiProvider: object }} options
 */
export function startApp({ aiProvider }) {
  state.ai.provider = aiProvider;
  translateStatic();
  updateLangButtons();
  fillSettingsForm();
  bindEvents();

  onLanguageChange(() => {
    translateStatic();
    updateLangButtons();
    if (state.doc) {
      stashEditDraft();
      render();
    }
  });
}

function updateLangButtons() {
  $$('[data-lang]').forEach((btn) => btn.setAttribute('aria-pressed', String(btn.dataset.lang === getLanguage())));
}
