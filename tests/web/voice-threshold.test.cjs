const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('src/local_meeting_ai/web/static/js/settings.js', 'utf8');
function settings() {
  const nodes = new Map();
  const state = { $: selector => { if (!nodes.has(selector)) nodes.set(selector, {}); return nodes.get(selector); }, ensureDiarizationControls() {}, updateDiarizationEngineFields() {} };
  vm.createContext(state);
  vm.runInContext(source.slice(source.indexOf('  function populateDiarizationSettings('), source.indexOf('  function renderDiarizationCatalog(')), state);
  vm.runInContext(source.slice(source.indexOf('  function diarizationPayload('), source.indexOf('  $("#diarization-form")')), state);
  return { state, nodes };
}
test('saved-voice threshold round-trips independently from the clustering threshold', () => {
  const { state, nodes } = settings();
  state.populateDiarizationSettings({ diarization: { cluster_threshold: 0.95, profile_match_threshold: 0.68 } });
  assert.equal(nodes.get('#diarization-profile-threshold').value, 0.68);
  nodes.get('#diarization-profile-threshold').value = '0.65';
  const payload = state.diarizationPayload();
  assert.equal(payload.profile_match_threshold, 0.65);
  assert.equal(payload.cluster_threshold, 0.95);
});
test('existing preferences without a voice threshold use 0.72', () => {
  const { state, nodes } = settings();
  state.populateDiarizationSettings({});
  assert.equal(nodes.get('#diarization-profile-threshold').value, 0.72);
});
