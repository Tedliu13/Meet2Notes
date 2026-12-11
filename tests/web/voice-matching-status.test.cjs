const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('src/local_meeting_ai/web/static/js/voice-matching-status.js', 'utf8');
function setup() {
  const output = {};
  const state = { window: { Meet2Notes: { t: (key, params) => `${key} ${JSON.stringify(params || {})}` } }, document: { getElementById: () => output } };
  vm.runInNewContext(source, state);
  return { output, render: state.window.Meet2Notes.renderVoiceMatching };
}
const job = (id, match, transcriptionId = 1) => ({ id, job_type: 'diarize', payload: { transcription_id: transcriptionId }, result: { voice_matching: match } });
test('zero voice matches expose threshold/sample reasons and do not imply missing profiles', () => {
  const { output, render } = setup();
  render([job(1, { status: 'completed', profiles_usable: 5, speakers: 51, matched: 0, selected: 5, decisions: [{ reason: 'below_threshold' }, { reason: 'no_usable_fragments' }] })], 1, false);
  assert.equal(output.hidden, false);
  assert.match(output.textContent, /"below":1/);
  assert.match(output.textContent, /"short":1/);
  assert.match(output.textContent, /voice_match.roster_hint/);
});
test('current work hides old results and another transcript cannot replace the current diagnostics', () => {
  const { output, render } = setup();
  const jobs = [job(1, { status: 'error' }), job(2, { status: 'completed' }, 2)];
  render(jobs, 1, true); assert.equal(output.hidden, true);
  render(jobs, 1, false); assert.match(output.textContent, /voice_match.error/);
  render([job(3, undefined), ...jobs], 1, false); assert.equal(output.hidden, true);
});
