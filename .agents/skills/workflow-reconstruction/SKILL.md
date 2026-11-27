---
name: workflow-reconstruction
description: >-
  Reconstruct evidence-backed business and browser workflows from action timelines, network traces, page evidence and operator annotations.
license: MIT
metadata:
  type: specialist-capability
  category: engineering
  version: "1.0.0"
---

# Workflow Reconstruction

## Purpose
Turn observed interactions and technical evidence into a structured, reviewable workflow specification.

## Activation
Use when analyzing browser recordings, HAR files, screenshots, action logs, API traces or manual process documentation.

## Inputs
Discovery package; action timeline; network events; DOM/page evidence; operator annotations; known workflow goals and constraints.

## Procedure
1. Inventory artifacts and verify their integrity, timestamps, coverage and redaction status.
2. Build a chronological event timeline and group events into candidate workflow steps.
3. Correlate user actions with navigation and network activity; record confidence and alternative explanations.
4. Identify states, transitions, prerequisites, inputs, outputs, validation rules and failure paths.
5. Separate observed facts, inferred behavior, operator claims and unresolved questions.
6. Identify authentication, OTP, human approval, CAPTCHA, payment and other irreversible checkpoints.
7. Inventory endpoints and request/response shapes without assuming observed endpoints are stable public APIs.
8. Produce a state graph and machine-readable workflow specification with evidence references.
9. Have a domain expert review the reconstruction before treating it as executable automation.

## Outputs
WorkflowSpec; state/transition graph; endpoint inventory; field/input map; evidence matrix; confidence ratings; unresolved questions; review checklist.

## Quality checks
- [ ] Every material step links to supporting evidence or is explicitly marked inferred.
- [ ] Alternate paths, errors and human-intervention points are represented.
- [ ] Sensitive values are redacted from outputs.
- [ ] The specification is reviewed before execution is authorized.

## Boundaries
Do not invent missing steps or infer business rules from a single request. Do not treat network replay as permission to automate a service or as proof that an endpoint is stable or supported.
