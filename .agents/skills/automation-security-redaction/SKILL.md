---
name: automation-security-redaction
description: >-
  Threat-model browser discovery and automation systems and prevent credentials, session material, personal data and payment data from leaking into artifacts or logs.
license: MIT
metadata:
  type: specialist-capability
  category: engineering
  version: "1.0.0"
---

# Automation Security and Redaction

## Purpose
Protect users and systems throughout browser recording, workflow analysis, execution, storage and diagnostics.

## Activation
Use when handling HAR files, browser traces, screenshots, authentication, OTP, cookies, applicant/customer data, payment flows, logs or artifact retention.

## Inputs
Data flows; artifact formats; threat model; identity and permission model; storage destinations; retention requirements; applicable policy and law.

## Procedure
1. Classify data handled by each capture and execution component.
2. Identify credentials, passwords, OTPs, authorization headers, cookies, tokens, personal identifiers and payment data.
3. Apply allowlist-based collection where possible and format-aware redaction before export, logging or sharing.
4. Keep raw evidence separate from sanitized artifacts; encrypt and restrict raw access with explicit retention and deletion controls.
5. Ensure screenshots, DOM snapshots, URLs, query strings, request bodies and response bodies are covered, not just headers.
6. Add redaction tests using synthetic secrets and adversarial encodings; fail closed when sanitization cannot be verified.
7. Record redaction actions and omissions without retaining the sensitive values themselves.
8. Review permissions, tenant isolation, access logging, export authorization and incident response.
9. Treat payment pages as sensitive checkpoints and avoid collecting cardholder data.

## Outputs
Threat model; data classification; redaction policy; sanitizer implementation; synthetic test fixtures; retention/access controls; security findings.

## Quality checks
- [ ] Synthetic secrets do not appear in exported artifacts or logs.
- [ ] Sanitization covers all artifact types and common encoding variations.
- [ ] Raw artifacts have restricted access and documented retention.
- [ ] Failure to sanitize blocks export rather than silently passing through.

## Boundaries
Never commit raw recordings, credentials, OTPs, cookies, payment data or real applicant/customer data. Do not claim complete anonymization without testing. Follow applicable privacy requirements and explicit user authorization.
