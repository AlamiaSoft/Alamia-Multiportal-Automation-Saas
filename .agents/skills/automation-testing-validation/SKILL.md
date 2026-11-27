---
name: automation-testing-validation
description: >-
  Validate shared automation contracts, browser discovery, adapters, workflow execution and cross-domain isolation with reproducible evidence.
license: MIT
metadata:
  type: specialist-capability
  category: engineering
  version: "1.0.0"
---

# Automation Testing and Validation

## Purpose
Establish evidence-based quality gates for a multi-domain automation platform and its independently evolving components.

## Activation
Use when planning or reviewing tests for schemas, browser extensions, workflow reconstruction, adapters, workers, routes or domain-pack integration.

## Inputs
Requirements; canonical schemas; adapter contracts; supported browsers; domain/route matrix; test environments; sanitized fixtures; acceptance criteria.

## Procedure
1. Map requirements, risks and domain/route variations to test cases.
2. Validate JSON Schemas and valid/invalid fixtures across supported language SDKs.
3. Test extension recording lifecycle, permission handling, debugger detach, SPA transitions and export sanitization.
4. Test event correlation and workflow reconstruction against reviewed, sanitized recordings with expected evidence labels.
5. Run adapter conformance tests and provider-specific regression tests.
6. Test account/tenant/route isolation, concurrent work, duplicate delivery, retries, timeouts and cancellation.
7. Use mocks and authorized test environments; isolate tests from live booking, payment or irreversible actions.
8. Record exact commands, environment, versions, counts, failures, skips and flaky behavior.
9. Verify fixes with focused tests and the relevant regression suite; report residual risks.

## Outputs
Test strategy; contract fixtures; conformance suite; regression matrix; execution report; defect and residual-risk register.

## Quality checks
- [ ] Cross-language contract compatibility is demonstrated by tests.
- [ ] Domain isolation and negative paths are tested.
- [ ] No test performs live irreversible operations without explicit authorization.
- [ ] Results are reproducible and failures/skips are reported honestly.

## Boundaries
Never fabricate passing results, hide flaky tests or use production customer data as fixtures. Do not equate a successful mock test with proof of live provider compatibility.
