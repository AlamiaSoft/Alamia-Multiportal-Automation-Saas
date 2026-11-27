import { CdpDebuggerClient } from "../debugger/cdp-client.js";
import { buildDiscoveryPackage, buildRedactedHar } from "../export/exporter.js";
import {
  loadSessionState,
  resetSessionState,
  saveSessionState
} from "../recording/state.js";
import type { RecordedAction, RecordingSessionState } from "../recording/types.js";
import { redactUrl, sanitizeNetworkCapture } from "../redaction/sanitizer.js";

// Serialize all session state updates so concurrent CDP & content events never overwrite each other
let stateQueue: Promise<unknown> = Promise.resolve();
function withStateLock<T>(fn: (state: RecordingSessionState) => Promise<T> | T): Promise<T> {
  const next = stateQueue.then(async () => {
    const state = await loadSessionState();
    const result = await fn(state);
    await saveSessionState(state);
    return result;
  });
  stateQueue = next.catch(() => {});
  return next;
}

function nextActionId(state: RecordingSessionState): string {
  return `act_${String(state.actions.length + 1).padStart(3, "0")}`;
}

async function updateBadge(status: string): Promise<void> {
  if (status === "RECORDING") {
    await chrome.action.setBadgeText({ text: "REC" });
    await chrome.action.setBadgeBackgroundColor({ color: "#dc2626" });
  } else if (status === "PAUSED") {
    await chrome.action.setBadgeText({ text: "PAUS" });
    await chrome.action.setBadgeBackgroundColor({ color: "#d97706" });
  } else {
    await chrome.action.setBadgeText({ text: "" });
  }
}

async function syncContentObserver(tabId: number, active: boolean, paused: boolean): Promise<void> {
  try {
    await chrome.scripting.executeScript({
      target: { tabId, allFrames: true },
      files: ["content/observer.js"]
    });
    await chrome.tabs.sendMessage(tabId, { kind: "SET_OBSERVER_STATE", active, paused });
  } catch {
    // Restricted chrome:// or extension pages cannot receive content scripts
  }
}

const cdpClient = new CdpDebuggerClient({
  onNetworkCapture: (raw) => {
    void withStateLock((state) => {
      if (state.status !== "RECORDING") return;
      const sanitized = sanitizeNetworkCapture(raw);
      state.network_events.push(sanitized.value);
      state.redacted_fields_count += sanitized.redactedCount;
      for (const rule of sanitized.rulesApplied) {
        if (!state.rules_applied.includes(rule)) {
          state.rules_applied.push(rule);
        }
      }
    });
  },
  onNavigation: (tabId, url, timestamp) => {
    void withStateLock(async (state) => {
      if (state.status !== "RECORDING") return;
      const redacted = redactUrl(url);
      state.actions.push({
        action_id: nextActionId(state),
        timestamp,
        type: "navigation",
        page_url: redacted.value
      });
      state.redacted_fields_count += redacted.redactedCount;
      await syncContentObserver(tabId, true, false);
    });
  },
  onDetached: (tabId, reason) => {
    void withStateLock(async (state) => {
      if (state.status !== "RECORDING" && state.status !== "PAUSED") return;
      // Only interrupt the session if NO other tracked tabs remain attached
      if (cdpClient.getAttachedTabs().length === 0) {
        state.status = "INTERRUPTED";
        state.ended_at = new Date().toISOString();
        state.interruption_reason = `Debugger detached on tab ${tabId}: ${reason}`;
        await updateBadge("INTERRUPTED");
      }
      await syncContentObserver(tabId, false, false);
    });
  }
});

// Auto-follow child tabs opened via target="_blank" (e.g. VFS "Take Me To The Website")
chrome.tabs.onCreated.addListener((newTab) => {
  if (!newTab.id || !newTab.openerTabId) return;
  const openerId = newTab.openerTabId;
  const childId = newTab.id;

  void (async () => {
    const state = await loadSessionState();
    if (state.status !== "RECORDING") return;
    if (!cdpClient.isAttached(openerId) && state.tab_id !== openerId) return;

    try {
      await cdpClient.attach(childId);
      await syncContentObserver(childId, true, false);
    } catch {
      // Tab may not be ready yet; onUpdated below will retry once it navigates to http(s)
    }
  })();
});

// Re-attach content observer & debugger on child/tracked tabs after navigation completes
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status !== "complete" || !tab.url || !tab.url.startsWith("http")) return;
  void (async () => {
    const state = await loadSessionState();
    if (state.status !== "RECORDING") return;

    const isChildOfTracked =
      tab.openerTabId !== undefined &&
      (cdpClient.isAttached(tab.openerTabId) || state.tab_id === tab.openerTabId);

    if (isChildOfTracked && !cdpClient.isAttached(tabId)) {
      try {
        await cdpClient.attach(tabId);
      } catch {
        // Ignore if already attached or restricted
      }
    }

    if (cdpClient.isAttached(tabId) || state.tab_id === tabId) {
      await syncContentObserver(tabId, true, false);
    }
  })();
});

chrome.tabs.onRemoved.addListener((tabId) => {
  void withStateLock(async (state) => {
    await cdpClient.detachTab(tabId);
    if (
      (state.status === "RECORDING" || state.status === "PAUSED") &&
      cdpClient.getAttachedTabs().length === 0
    ) {
      state.status = "INTERRUPTED";
      state.ended_at = new Date().toISOString();
      state.interruption_reason = "All recorded tabs were closed.";
      await updateBadge("INTERRUPTED");
    }
  });
});

async function downloadJsonArtifact(filename: string, data: unknown): Promise<void> {
  const jsonText = JSON.stringify(data, null, 2);
  const dataUrl = `data:application/json;charset=utf-8,${encodeURIComponent(jsonText)}`;
  await chrome.downloads.download({
    url: dataUrl,
    filename,
    saveAs: true
  });
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  (async () => {
    try {
      if (msg?.kind === "GET_STATE") {
        const state = await loadSessionState();
        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "START_RECORDING") {
        const [activeTab] = await chrome.tabs.query({ active: true, currentWindow: true });
        if (!activeTab?.id || !activeTab.url || !activeTab.url.startsWith("http")) {
          sendResponse({
            ok: false,
            error: "Open an http/https portal tab before starting Discovery Studio."
          });
          return;
        }
        if (!msg.consentConfirmed) {
          sendResponse({
            ok: false,
            error: "Operator consent for chrome.debugger inspection is required."
          });
          return;
        }

        await cdpClient.detachAll();
        const state = await resetSessionState();
        const now = new Date().toISOString();
        const urlObj = new URL(activeTab.url);

        state.status = "RECORDING";
        state.session_id = `sess_${Date.now()}`;
        state.tab_id = activeTab.id;
        state.started_at = now;
        state.start_url = redactUrl(activeTab.url).value;
        state.origin_host = urlObj.host;
        state.operator_consent_confirmed = true;
        state.tags = Array.isArray(msg.tags) ? msg.tags : [];

        await cdpClient.attach(activeTab.id);
        await saveSessionState(state);
        await updateBadge("RECORDING");
        await syncContentObserver(activeTab.id, true, false);

        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "PAUSE_RECORDING") {
        const state = await withStateLock(async (s) => {
          if (s.status !== "RECORDING") throw new Error("Session is not actively recording.");
          s.status = "PAUSED";
          cdpClient.setPaused(true);
          await updateBadge("PAUSED");
          for (const tid of cdpClient.getAttachedTabs()) {
            await syncContentObserver(tid, true, true);
          }
          return s;
        });
        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "RESUME_RECORDING") {
        const state = await withStateLock(async (s) => {
          if (s.status !== "PAUSED") throw new Error("Session is not paused.");
          s.status = "RECORDING";
          cdpClient.setPaused(false);
          await updateBadge("RECORDING");
          for (const tid of cdpClient.getAttachedTabs()) {
            await syncContentObserver(tid, true, false);
          }
          return s;
        });
        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "STOP_RECORDING") {
        const state = await withStateLock(async (s) => {
          const tabs = cdpClient.getAttachedTabs();
          await cdpClient.detachAll();
          s.status = "STOPPED";
          s.ended_at = new Date().toISOString();
          await updateBadge("STOPPED");
          for (const tid of tabs) {
            await syncContentObserver(tid, false, false);
          }
          return s;
        });
        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "ADD_CHECKPOINT") {
        const state = await withStateLock((s) => {
          if (s.status !== "RECORDING" && s.status !== "PAUSED") {
            throw new Error("Start a recording session first.");
          }
          const pageUrl = s.start_url || "https://portal.example.test/";
          const action: RecordedAction = {
            action_id: nextActionId(s),
            timestamp: new Date().toISOString(),
            type: "human_checkpoint",
            page_url: pageUrl,
            operator_note: String(msg.note || "Operator checkpoint")
          };
          s.actions.push(action);
          return s;
        });
        sendResponse({ ok: true, state });
        return;
      }

      if (msg?.kind === "CONTENT_ACTION") {
        await withStateLock((s) => {
          if (s.status !== "RECORDING") return;
          const incoming = msg.action as Omit<RecordedAction, "action_id">;
          s.actions.push({
            ...incoming,
            action_id: nextActionId(s)
          });
          if (incoming.value_redacted) {
            s.redacted_fields_count += 1;
            if (!s.rules_applied.includes("mask_sensitive_content_inputs")) {
              s.rules_applied.push("mask_sensitive_content_inputs");
            }
          }
        });
        sendResponse({ ok: true });
        return;
      }

      if (msg?.kind === "EXPORT_PACKAGE") {
        const state = await loadSessionState();
        const pkg = buildDiscoveryPackage(state);
        const filename = `alamia-discovery-${pkg.session.session_id}.discovery-package.json`;
        await downloadJsonArtifact(filename, pkg);
        sendResponse({ ok: true, filename, package: pkg });
        return;
      }

      if (msg?.kind === "EXPORT_HAR") {
        const state = await loadSessionState();
        const pkg = buildDiscoveryPackage(state);
        const har = buildRedactedHar(pkg);
        const filename = `alamia-discovery-${pkg.session.session_id}.redacted.har`;
        await downloadJsonArtifact(filename, har);
        sendResponse({ ok: true, filename });
        return;
      }

      if (msg?.kind === "RESET_SESSION") {
        await cdpClient.detachAll();
        const fresh = await resetSessionState();
        await updateBadge("IDLE");
        sendResponse({ ok: true, state: fresh });
        return;
      }

      sendResponse({ ok: false, error: `Unknown message kind: ${String(msg?.kind)}` });
    } catch (err) {
      sendResponse({ ok: false, error: err instanceof Error ? err.message : String(err) });
    }
  })();

  return true;
});
