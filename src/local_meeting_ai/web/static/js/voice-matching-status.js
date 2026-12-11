(() => {
  "use strict";
  const { t } = window.Meet2Notes;
  function renderVoiceMatching(jobs, transcriptionId, processing) {
    const output = document.getElementById("speaker-voice-match-status");
    if (!output) return;
    const latest = jobs.filter(job =>
      Number(job.payload?.transcription_id) === Number(transcriptionId) &&
      ["diarize", "transcribe"].includes(job.job_type))
      .sort((a, b) => Number(b.id || 0) - Number(a.id || 0))[0];
    const match = latest?.result?.voice_matching;
    output.hidden = Boolean(processing) || !match;
    output.textContent = "";
    if (output.hidden) return;
    if (match.status === "error") {
      output.textContent = t("voice_match.error");
    } else if (match.status === "skipped") {
      output.textContent = t(`voice_match.${match.reason}`);
    } else if (match.status === "no_usable_profiles") {
      output.textContent = t("voice_match.no_usable_profiles");
    } else {
      const decisions = match.decisions || [];
      const below = decisions.filter(item => item.reason === "below_threshold").length;
      const short = decisions.filter(item => item.reason === "no_usable_fragments").length;
      output.textContent = t("voice_match.summary", {
        matched: match.matched || 0, speakers: match.speakers || 0,
        profiles: match.profiles_usable || match.profiles_requested || 0, below, short,
      });
      if (match.selected && match.speakers > match.selected) {
        output.textContent += " " + t("voice_match.roster_hint");
      }
    }
  }
  window.Meet2Notes.renderVoiceMatching = renderVoiceMatching;
})();
