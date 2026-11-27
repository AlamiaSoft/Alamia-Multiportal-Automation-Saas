---
name: chrome-browser-discovery
description: >-
  Build and operate Chrome Manifest V3 discovery tooling using content scripts and DevTools Protocol instrumentation for authorized browser workflows.
license: MIT
metadata:
  type: specialist-capability
  category: engineering
  version: "1.0.0"
---

# Chrome Browser Discovery

## Purpose
Capture evidence from authorized, human-operated browser workflows so they can be analyzed and converted into reliable workflow specifications.

## Activation
Use when designing or implementing Chrome MV3 recording, CDP instrumentation, semantic action capture, browser evidence collection or discovery exports.

## Inputs
Discovery goals; supported Chrome versions; target workflow; permission model; recording lifecycle; data-retention and redaction policy.

## Procedure
1. Inspect current extension architecture and Chrome API constraints before selecting instrumentation.
2. Define explicit start, pause, resume and stop states with visible recording status and operator control.
3. Use the least-privilege APIs that meet the capture requirement; use `chrome.debugger`/CDP only with clear user consent and explain its elevated access.
4. Separate service-worker orchestration, content-script observations, debugger events, persistence and export.
5. Capture navigation, redirects, semantic user actions, relevant DOM evidence, screenshots and network request/response metadata.
6. Correlate browser events using timestamps, tab/frame/request identifiers and initiator data where available.
7. Mark evidence as observed, inferred or unavailable; do not imply HAR alone is a complete execution trace.
8. Test SPA navigation, iframes, service-worker suspension, debugger detach, tab closure, downloads and interrupted recordings.
9. Keep recording local by default unless an explicitly configured destination is approved.

## Outputs
Extension implementation; permission rationale; recording format; capture timeline; sanitized network artifacts; browser compatibility and test report.

## Quality checks
- [ ] Recording is visibly active and can be stopped immediately.
- [ ] Permission requests are proportionate and explained.
- [ ] Capture survives or safely reports common lifecycle interruptions.
- [ ] Evidence records source, timestamp and correlation confidence.

## Boundaries
Only inspect sessions the operator is authorized to access. Never bypass authentication, CAPTCHA, access controls, rate limits or anti-bot protections. Do not collect secrets or personal data beyond the approved discovery purpose.
