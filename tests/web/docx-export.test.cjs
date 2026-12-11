const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('src/local_meeting_ai/web/static/js/transcript.js', 'utf8');
function setup(fetch) {
  const button = { disabled: false };
  const calls = [], failures = [];
  const state = {
    pendingExport: { source: 'notes', format: 'word' }, draftTitle: 'Meeting',
    aiNotesForExport: () => '# Notes\n\n**Draft**',
    document: { querySelector: () => button }, fetch,
    exportFilename: extension => `meeting.${extension}`,
    downloadFile: (...args) => calls.push(args), toast: (...args) => failures.push(args),
    exportDialog: { close() { this.closed = true; } },
  };
  vm.createContext(state);
  vm.runInContext(source.slice(source.indexOf('  async function exportPendingContent('), source.indexOf('  function downloadFile(')), state);
  return { state, button, calls, failures };
}
test('Word export downloads a DOCX blob using the unsaved notes and correct MIME type', async () => {
  const blob = new Blob(['PK test']);
  const requests = [];
  const { state, calls, button } = setup(async (url, options) => {
    requests.push([url, JSON.parse(options.body)]);
    return { ok: true, blob: async () => blob };
  });
  await state.exportPendingContent();
  assert.equal(requests[0][0], '/api/exports/docx');
  assert.equal(requests[0][1].content, '# Notes\n\n**Draft**');
  assert.equal(requests[0][1].markdown, true);
  assert.equal(calls[0][0], 'meeting.docx');
  assert.equal(calls[0][1], blob);
  assert.equal(calls[0][2], 'application/vnd.openxmlformats-officedocument.wordprocessingml.document');
  assert.equal(state.exportDialog.closed, true);
  assert.equal(button.disabled, false);
});
test('a failed DOCX export leaves the dialog available for retry without downloading HTML', async () => {
  const { state, calls, failures, button } = setup(async () => ({ ok: false, status: 401, json: async () => ({ detail: 'Sign in again' }) }));
  await state.exportPendingContent();
  assert.equal(calls.length, 0);
  assert.equal(failures[0][0], 'Sign in again');
  assert.equal(button.disabled, false);
  assert.equal(state.exportDialog.closed, undefined);
});
