import type { RawNetworkCapture } from "../recording/types.js";

interface PendingRequest {
  requestId: string;
  timestamp: string;
  startMonoTime: number;
  method: string;
  url: string;
  resourceType: string;
  requestHeaders: Record<string, string>;
  requestBodyText?: string;
  statusCode?: number;
  responseHeaders?: Record<string, string>;
  mimeType?: string;
  initiatorType?: string;
}

export interface CdpClientCallbacks {
  onNetworkCapture: (capture: RawNetworkCapture) => void;
  onNavigation: (url: string, timestamp: string) => void;
  onDetached: (reason: string) => void;
}

const RELEVANT_RESOURCE_TYPES = new Set(["Document", "XHR", "Fetch", "WebSocket"]);

export class CdpDebuggerClient {
  private attachedTabId: number | null = null;
  private pending = new Map<string, PendingRequest>();
  private callbacks: CdpClientCallbacks;
  private paused = false;

  constructor(callbacks: CdpClientCallbacks) {
    this.callbacks = callbacks;
    chrome.debugger.onEvent.addListener(this.handleEvent);
    chrome.debugger.onDetach.addListener(this.handleDetach);
  }

  public isAttached(tabId: number): boolean {
    return this.attachedTabId === tabId;
  }

  public setPaused(paused: boolean): void {
    this.paused = paused;
  }

  public async attach(tabId: number): Promise<void> {
    if (this.attachedTabId !== null && this.attachedTabId !== tabId) {
      await this.detach();
    }
    await chrome.debugger.attach({ tabId }, "1.3");
    this.attachedTabId = tabId;
    this.pending.clear();
    this.paused = false;

    await chrome.debugger.sendCommand({ tabId }, "Network.enable", {
      maxResourceBufferSize: 1024 * 1024 * 2,
      maxTotalBufferSize: 1024 * 1024 * 10
    });
    await chrome.debugger.sendCommand({ tabId }, "Page.enable");
  }

  public async detach(): Promise<void> {
    if (this.attachedTabId === null) return;
    const tabId = this.attachedTabId;
    this.attachedTabId = null;
    this.pending.clear();
    try {
      await chrome.debugger.detach({ tabId });
    } catch {
      // Tab may already be closed or detached by user
    }
  }

  private handleDetach = (source: chrome.debugger.Debuggee, reason: string): void => {
    if (source.tabId !== undefined && source.tabId === this.attachedTabId) {
      this.attachedTabId = null;
      this.pending.clear();
      this.callbacks.onDetached(reason);
    }
  };

  private handleEvent = (
    source: chrome.debugger.Debuggee,
    method: string,
    rawParams?: object
  ): void => {
    if (source.tabId === undefined || source.tabId !== this.attachedTabId || this.paused) {
      return;
    }
    if (!rawParams) return;
    const params = rawParams as Record<string, unknown>;

    if (method === "Page.frameNavigated") {
      const frame = params.frame as { parentId?: string; url?: string } | undefined;
      if (frame && !frame.parentId && frame.url && frame.url.startsWith("http")) {
        this.callbacks.onNavigation(frame.url, new Date().toISOString());
      }
      return;
    }

    if (method === "Network.requestWillBeSent") {
      const requestId = String(params.requestId || "");
      const type = String(params.type || "Other");
      const req = params.request as {
        url?: string;
        method?: string;
        headers?: Record<string, string>;
        postData?: string;
      };
      if (!req?.url || !req.url.startsWith("http")) return;
      if (!RELEVANT_RESOURCE_TYPES.has(type)) return;

      const initiator = params.initiator as { type?: string } | undefined;
      this.pending.set(requestId, {
        requestId,
        timestamp: new Date().toISOString(),
        startMonoTime: Number(params.timestamp || 0),
        method: req.method || "GET",
        url: req.url,
        resourceType: type,
        requestHeaders: req.headers || {},
        requestBodyText: req.postData,
        initiatorType: initiator?.type
      });
      return;
    }

    if (method === "Network.responseReceived") {
      const requestId = String(params.requestId || "");
      const record = this.pending.get(requestId);
      if (!record) return;
      const response = params.response as {
        status?: number;
        headers?: Record<string, string>;
        mimeType?: string;
      };
      record.statusCode = response?.status ?? 0;
      record.responseHeaders = response?.headers || {};
      record.mimeType = response?.mimeType || "";
      return;
    }

    if (method === "Network.loadingFinished") {
      const requestId = String(params.requestId || "");
      const record = this.pending.get(requestId);
      if (!record) return;
      this.pending.delete(requestId);

      const endMono = Number(params.timestamp || 0);
      const durationMs =
        record.startMonoTime > 0 && endMono >= record.startMonoTime
          ? (endMono - record.startMonoTime) * 1000
          : 0;

      const shouldFetchBody =
        (record.resourceType === "XHR" || record.resourceType === "Fetch") &&
        (record.mimeType?.includes("json") || record.mimeType?.includes("text"));

      if (shouldFetchBody && this.attachedTabId !== null) {
        chrome.debugger
          .sendCommand({ tabId: this.attachedTabId }, "Network.getResponseBody", { requestId })
          .then((res) => {
            const bodyObj = res as { body?: string; base64Encoded?: boolean } | undefined;
            const bodyText = bodyObj && !bodyObj.base64Encoded ? bodyObj.body : undefined;
            this.emitCapture(record, durationMs, bodyText);
          })
          .catch(() => {
            this.emitCapture(record, durationMs, undefined);
          });
      } else {
        this.emitCapture(record, durationMs, undefined);
      }
      return;
    }

    if (method === "Network.loadingFailed") {
      const requestId = String(params.requestId || "");
      const record = this.pending.get(requestId);
      if (!record) return;
      this.pending.delete(requestId);
      this.emitCapture(record, 0, undefined);
    }
  };

  private emitCapture(record: PendingRequest, durationMs: number, responseBody?: string): void {
    this.callbacks.onNetworkCapture({
      request_id: `req_${record.requestId}`,
      timestamp: record.timestamp,
      method: record.method,
      url: record.url,
      resource_type: record.resourceType,
      status_code: record.statusCode ?? 0,
      duration_ms: durationMs,
      request_headers: record.requestHeaders,
      response_headers: record.responseHeaders,
      request_body_text: record.requestBodyText,
      response_body_text: responseBody,
      initiator_type: record.initiatorType
    });
  }
}
