import type { RecordingSessionState } from "../recording/types.js";

const statusBadge = document.getElementById("status-badge") as HTMLSpanElement;
const consentCheckbox = document.getElementById("consent-checkbox") as HTMLInputElement;
const tagsInput = document.getElementById("tags-input") as HTMLInputElement;
const consentBox = document.getElementById("consent-box") as HTMLElement;
const statActions = document.getElementById("stat-actions") as HTMLElement;
const statNetwork = document.getElementById("stat-network") as HTMLElement;
const statRedacted = document.getElementById("stat-redacted") as HTMLElement;

const btnStart = document.getElementById("btn-start") as HTMLButtonElement;
const btnPause = document.getElementById("btn-pause") as HTMLButtonElement;
const btnResume = document.getElementById("btn-resume") as HTMLButtonElement;
const btnStop = document.getElementById("btn-stop") as HTMLButtonElement;

const checkpointSection = document.getElementById("checkpoint-section") as HTMLElement;
const customNoteInput = document.getElementById("custom-note") as HTMLInputElement;
const btnAddNote = document.getElementById("btn-add-note") as HTMLButtonElement;

const exportSection = document.getElementById("export-section") as HTMLElement;
const btnExportPkg = document.getElementById("btn-export-pkg") as HTMLButtonElement;
const btnExportHar = document.getElementById("btn-export-har") as HTMLButtonElement;
const btnReset = document.getElementById("btn-reset") as HTMLButtonElement;
const messageBar = document.getElementById("message-bar") as HTMLElement;

function showMessage(text: string, isError = false): void {
  messageBar.textContent = text;
  messageBar.classList.remove("hidden", "error");
  if (isError) messageBar.classList.add("error");
}

function render(state: RecordingSessionState): void {
  statusBadge.textContent = state.status;
  statusBadge.className = `badge badge-${state.status.toLowerCase()}`;

  statActions.textContent = String(state.actions.length);
  statNetwork.textContent = String(state.network_events.length);
  statRedacted.textContent = String(state.redacted_fields_count);

  const isIdle = state.status === "IDLE";
  const isRecording = state.status === "RECORDING";
  const isPaused = state.status === "PAUSED";
  const isFinished = state.status === "STOPPED" || state.status === "INTERRUPTED";

  consentBox.classList.toggle("hidden", !isIdle);
  btnStart.disabled = !isIdle;
  btnPause.disabled = !isRecording;
  btnPause.classList.toggle("hidden", isPaused);
  btnResume.classList.toggle("hidden", !isPaused);
  btnStop.disabled = !(isRecording || isPaused);

  checkpointSection.classList.toggle("hidden", !(isRecording || isPaused));
  exportSection.classList.toggle("hidden", !isFinished);

  if (state.interruption_reason) {
    showMessage(state.interruption_reason, true);
  }
}

async function send(msg: Record<string, unknown>): Promise<Record<string, unknown>> {
  return (await chrome.runtime.sendMessage(msg)) as Record<string, unknown>;
}

async function refresh(): Promise<void> {
  const res = await send({ kind: "GET_STATE" });
  if (res?.ok && res.state) {
    render(res.state as RecordingSessionState);
  }
}

btnStart.addEventListener("click", async () => {
  if (!consentCheckbox.checked) {
    showMessage("Please confirm operator consent before attaching debugger.", true);
    return;
  }
  const tags = tagsInput.value
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

  const res = await send({ kind: "START_RECORDING", consentConfirmed: true, tags });
  if (!res?.ok) {
    showMessage(String(res?.error || "Failed to start recording."), true);
    return;
  }
  showMessage("Recording started with CDP instrumentation active.");
  render(res.state as RecordingSessionState);
});

btnPause.addEventListener("click", async () => {
  const res = await send({ kind: "PAUSE_RECORDING" });
  if (res?.ok) {
    showMessage("Recording paused.");
    render(res.state as RecordingSessionState);
  }
});

btnResume.addEventListener("click", async () => {
  const res = await send({ kind: "RESUME_RECORDING" });
  if (res?.ok) {
    showMessage("Recording resumed.");
    render(res.state as RecordingSessionState);
  }
});

btnStop.addEventListener("click", async () => {
  const res = await send({ kind: "STOP_RECORDING" });
  if (res?.ok) {
    showMessage("Recording stopped. Ready for sanitized export.");
    render(res.state as RecordingSessionState);
  }
});

document.querySelectorAll<HTMLButtonElement>(".chip").forEach((chip) => {
  chip.addEventListener("click", async () => {
    const note = chip.dataset.note || chip.textContent || "Checkpoint";
    const res = await send({ kind: "ADD_CHECKPOINT", note });
    if (res?.ok) {
      showMessage(`Checkpoint logged: ${note}`);
      render(res.state as RecordingSessionState);
    }
  });
});

btnAddNote.addEventListener("click", async () => {
  const note = customNoteInput.value.trim();
  if (!note) return;
  const res = await send({ kind: "ADD_CHECKPOINT", note });
  if (res?.ok) {
    customNoteInput.value = "";
    showMessage(`Annotation logged: ${note}`);
    render(res.state as RecordingSessionState);
  }
});

btnExportPkg.addEventListener("click", async () => {
  const res = await send({ kind: "EXPORT_PACKAGE" });
  if (!res?.ok) {
    showMessage(String(res?.error || "Export blocked or failed."), true);
    return;
  }
  showMessage(`Exported sanitized DiscoveryPackage: ${String(res.filename)}`);
});

btnExportHar.addEventListener("click", async () => {
  const res = await send({ kind: "EXPORT_HAR" });
  if (!res?.ok) {
    showMessage(String(res?.error || "HAR export blocked or failed."), true);
    return;
  }
  showMessage(`Exported redacted HAR: ${String(res.filename)}`);
});

btnReset.addEventListener("click", async () => {
  const res = await send({ kind: "RESET_SESSION" });
  if (res?.ok) {
    messageBar.classList.add("hidden");
    render(res.state as RecordingSessionState);
  }
});

refresh();
setInterval(refresh, 1500);
