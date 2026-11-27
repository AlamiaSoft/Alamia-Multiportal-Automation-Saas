---
name: contract-engineering
description: >-
  Design, version, validate and evolve language-neutral schemas and API contracts across independently implemented services.
license: MIT
metadata:
  type: specialist-capability
  category: engineering
  version: "1.0.0"
---

# Contract Engineering

## Purpose
Create reliable, language-neutral contracts shared by components implemented in different languages or deployed independently.

## Activation
Use when defining or changing JSON Schemas, API payloads, event formats, worker protocols, discovery exports or SDK models.

## Inputs
Consumer/provider inventory; sample payloads; compatibility requirements; schema conventions; security classification; versioning policy.

## Procedure
1. Identify contract producers, consumers, ownership and compatibility expectations.
2. Define canonical schemas using the repository's approved JSON Schema draft and conventions.
3. Specify required/optional fields, enums, formats, nullability, constraints and extension behavior explicitly.
4. Include schema versioning and compatibility rules; distinguish additive changes from breaking changes.
5. Create representative valid and invalid fixtures, including boundary and legacy cases.
6. Validate schemas and fixtures in every supported language/runtime.
7. Define unknown-field handling, deprecation policy and migration guidance.
8. Document examples and generate or verify language-specific models without allowing them to become competing sources of truth.

## Outputs
Canonical schemas; fixtures; validation tests; compatibility report; versioning policy; migration notes; generated or verified SDK models.

## Quality checks
- [ ] Every field has clear semantics and sensitivity classification.
- [ ] Producers and consumers agree on the same canonical schema.
- [ ] Backward/forward compatibility is tested, not assumed.
- [ ] Breaking changes have an explicit version and migration plan.

## Boundaries
Do not silently reinterpret existing fields, invent payload semantics or publish breaking changes as compatible. Do not put credentials, OTPs, session cookies or unnecessary personal data in general-purpose contracts.
