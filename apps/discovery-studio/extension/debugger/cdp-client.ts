import type { RawNetworkCapture } from "../recording/types.js";

interface PendingRequest {
  tabId: number;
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
  onNavigation: (tabId: number, url: string, timestamp: string) => void;
  onDetached: (tabId: number, reason: string) => void;
}

const RELEVANT_RESOURCE_TYPES = new Set(["document", "xhr", "fetch", "websocket"]);
const WRITE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export class CdpDebuggerClient {
  private attachedTabs = new Set<number>();
  private pending = new Map<string, PendingRequest>();
  private callbacks: CdpClientCallbacks;
  private paused = false;

  constructor(callbacks: CdpClientCallbacks) {
    this.callbacks = callbacks;
    chrome.debugger.onEvent.addListener(this.handleEvent);
    chrome.debugger.onDetach.addListener(this.handleDetach);
  }

  public isAttached(tabId: number): boolean {
    return this.attachedTabs.has(tabId);
  }

  public getAttachedTabs(): number[] {
    return Array.from(this.attachedTabs);
  }

  public setPaused(paused: boolean): void {
    this.paused = paused;
  }

  public async attach(tabId: number): Promise<void> {
    if (this.attachedTabs.has(tabId)) return;
    await chrome.debugger.attach({ tabId }, "1.3");
    this.attachedTabs.add(tabId);
    this.paused = false;

    await chrome.debugger.sendCommand({ tabId }, "Network.enable", {
      maxResourceBufferSize: 1024 * 1024 * 2,
      maxTotalBufferSize: 1024 * 1024 * 10
    });
    await chrome.debugger.sendCommand({ tabId }, "Page.enable");
  }

  public async detachTab(tabId: number): Promise<void> {
    if (!this.attachedTabs.has(tabId)) return;
    this.attachedTabs.delete(tabId);
    for (const [key, req] of this.pending.entries()) {
      if (req.tabId === tabId) this.pending.delete(key);
    }
    try {
      await chrome.debugger.detach({ tabId });
    } catch {
      // Tab may already be closed or detached
    }
  }

  public async detachAll(): Promise<void> {
    const tabs = Array.from(this.attachedTabs);
    this.attachedTabs.clear();
    this.pending.clear();
    await Promise.all(
      tabs.map(async (tabId) => {
        try {
          await chrome.debugger.detach({ tabId });
        } catch {
          // Ignore already-closed tabs
        }
      })
    );
  }

  private handleDetach = (source: chrome.debugger.Debuggee, reason: string): void => {
    if (source.tabId !== undefined && this.attachedTabs.has(source.tabId)) {
      const tabId = source.tabId;
      this.attachedTabs.delete(tabId);
      for (const [key, req] of this.pending.entries()) {
        if (req.tabId === tabId) this.pending.delete(key);
      }
      this.callbacks.onDetached(tabId, reason);
    }
  };

  private handleEvent = (
    source: chrome.debugger.Debuggee,
    method: string,
    rawParams?: object
  ): void => {
    const tabId = source.tabId;
    if (tabId === undefined || !this.attachedTabs.has(tabId) || this.paused) {
      return;
    }
    if (!rawParams) return;
    const params = rawParams as Record<string, unknown>;

    if (method === "Page.frameNavigated") {
      const frame = params.frame as { parentId?: string; url?: string } | undefined;
      if (frame && !frame.parentId && frame.url && frame.url.startsWith("http")) {
        this.callbacks.onNavigation(tabId, frame.url, new Date().toISOString());
      }
      return;
    }

    if (method === "Network.requestWillBeSent") {
      const rawReqId = String(params.requestId || "");
      const key = `${tabId}:${rawReqId}`;
      const type = String(params.type || "Other");
      const req = params.request as {
        url?: string;
        method?: string;
        headers?: Record<string, string>;
        postData?: string;
      };
      if (!req?.url || !req.url.startsWith("http")) return;
      const reqMethod = (req.method || "GET").toUpperCase();
      if (!RELEVANT_RESOURCE_TYPES.has(type.toLowerCase()) && !WRITE_METHODS.has(reqMethod)) {
        return;
      }

      const initiator = params.initiator as { type?: string } | undefined;
      this.pending.set(key, {
        tabId,
        requestId: rawReqId,
        timestamp: new Date().toISOString(),
        startMonoTime: Number(params.timestamp || 0),
        method: reqMethod,
        url: req.url,
        resourceType: type,
        requestHeaders: req.headers || {},
        requestBodyText: req.postData,
        initiatorType: initiator?.type
      });
      return;
    }

    if (method === "Network.responseReceived") {
      const key = `${tabId}:${String(params.requestId || "")}`;
      const record = this.pending.get(key);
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
      const rawReqId = String(params.requestId || "");
      const key = `${tabId}:${rawReqId}`;
      const record = this.pending.get(key);
      if (!record) return;
      this.pending.delete(key);

      const endMono = Number(params.timestamp || 0);
      const durationMs =
        record.startMonoTime > 0 && endMono >= record.startMonoTime
          ? (endMono - record.startMonoTime) * 1000
          : 0;

      const lowerType = record.resourceType.toLowerCase();
      const shouldFetchBody =
        (lowerType === "xhr" || lowerType === "fetch" || WRITE_METHODS.has(record.method)) &&
        (record.mimeType?.includes("json") || record.mimeType?.includes("text"));

      if (shouldFetchBody && this.attachedTabs.has(tabId)) {
        chrome.debugger
          .sendCommand({ tabId }, "Network.getResponseBody", { requestId: rawReqId })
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
      const key = `${tabId}:${String(params.requestId || "")}`;
      const record = this.pending.get(key);
      if (!record) return;
      this.pending.delete(key);
      this.emitCapture(record, 0, undefined);
    }
  };

  private emitCapture(record: PendingRequest, durationMs: number, responseBody?: string): void {
    this.callbacks.onNetworkCapture({
      request_id: `req_${record.tabId}_${record.requestId}`,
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
