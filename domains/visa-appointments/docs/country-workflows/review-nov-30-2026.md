I found the repository: [AlamiaSoft/Alamia-Multiportal-Automation-Saas](https://github.com/AlamiaSoft/Alamia-Multiportal-Automation-Saas?utm_source=chatgpt.com).

The latest commits on `main` (30 November 2026) show substantial progress, particularly in Discovery Studio and the country playbooks.

**The important architectural distinction:** capturing every appointment category and sub-category is not the same as capturing every executable appointment path. We need both.

A playbook should establish which combinations are valid, how each combination proceeds through the portal, and where the workflow branches or requires human intervention.

## **1. Current repository assessment**

I inspected the four VFS route configurations, their country playbooks and the shared playbook registry.

| Country     | Centers | Appointment types | Sub-types                                          |
| ----------- | ------- | ----------------- | -------------------------------------------------- |
| Japan       | 2       | 2 per center      | 4 per center                                       |
| Austria     | 3       | 2 per center      | 2 under Visa; none under Legalization              |
| Netherlands | 3       | 1 per center      | 4 per center                                       |
| Hungary\*   | 3       | 3 per center      | 9 under C Visa, 9 under D Visa; none under Student |

*Hungary's portal also represents Estonia and Lithuania.*

### **What's improved**

- Discovery Studio now captures exact catalog codes and names from dropdown DOM IDs and `/master/*` responses.
- Austria has a full live booking capture through the payment gateway.
- Netherlands now has all three centers and four sub-categories represented.
- Hungary now has exact center codes and substantially improved category/sub-category coverage.
- Synthetic applicant records now cover multiple countries, centers and appointment types.

These are meaningful improvements.

## **2. The gaps I found**



Needs attention

**Catalog coverage is ahead of workflow coverage.**



**A. Japan**

The route contains two centers, Long Stay and Short Stay, and their respective sub-types. However, the route's latest capture provenance is still 28 November.

The playbook documents the execution sequence, but does not establish independent end-to-end verification for every combination.

**B. Austria**

The catalog contains:

- Austria Visa → Visa C
- Austria Visa → Visa D
- Austria Legalization → no sub-category

The booking workflow is documented end-to-end for the visa path. Legalization is present in the catalog, but its distinct execution path has not been demonstrated.

There is also a configuration inconsistency: `otp_policy.requires_pre_otp_captcha` is `true`, while the actual CAPTCHA checkpoint is marked `required: false`. These should represent the same conditional behavior.

**C. Netherlands**

All three centers and four sub-types are now represented.

However:

- The country comparison README is stale and still lists only Karachi.
- The Tourist/Tourism label differs between centers.
- The full booking flow remains pending live slot availability.

**D. Hungary**

The catalog now includes:

- C Visa Short Stay: nine sub-types.
- D Visa Long Stay: nine sub-types.
- Student Visa Long Term: no sub-types.

The playbook still delegates most of the execution to a generic VFS sequence and explicitly marks end-to-end verification as pending.

There is another important issue: the route currently represents the same category/sub-category combinations under all three centers. That is not sufficient evidence that every combination is actually valid at every center.

## **3. What the playbook architecture should become**

I recommend separating three concepts:

Layer 1

**Appointment Catalog**

Every center, appointment type and sub-type, with exact portal codes and labels.

Layer 2

**Valid Appointment Paths**

Every verified combination of center → appointment type → sub-type, including conditional and unavailable combinations.

Layer 3

**Executable Workflow Playbooks**

Exact steps, branches, form requirements, timers, verification, recovery and payment handoff for each path.

### **Proposed path identity**

Every path should have a unique identity:

```
route_code
  └── center_code
       └── appointment_category_code
            └── sub_category_code (nullable)
                 └── workflow_variant
```

Do not blindly generate a Cartesian product of catalog options. A combination must be verified against actual portal behavior.

### **Required evidence/status tracking**

| Status               | Meaning                                    |
| -------------------- | ------------------------------------------ |
| `CATALOG_OBSERVED`   | Option discovered in portal/API            |
| `SELECTION_VERIFIED` | Combination successfully selected          |
| `WORKFLOW_CAPTURED`  | Subsequent workflow captured               |
| `E2E_VERIFIED`       | Successfully executed to payment handoff   |
| `CONDITIONAL`        | Requires CAPTCHA, OTP or another condition |
| `UNAVAILABLE`        | Portal explicitly rejects the combination  |
| `PENDING`            | Not yet investigated                       |

Importantly, `NO_SLOTS_AVAILABLE` must not be treated as an invalid appointment path.

### **What Discovery Studio should do**

For every country:

1. Discover all available centers.
2. Discover appointment categories for each center.
3. Discover corresponding sub-categories.
4. Enumerate all candidate combinations.
5. Attempt each combination independently.
6. Capture the resulting navigation, network calls, form fields and workflow transitions.
7. Identify shared workflows and country/category-specific branches.
8. Generate or update the route configuration and human-readable playbook.
9. Report uncovered combinations and missing evidence.
10. Run Zero-PII validation before exporting artifacts.

## **4. My recommended next move**

I would not start by writing four more country-specific booking implementations.

Instead, improve the existing Discovery Studio → Analyzer → Playbook generation pipeline.

The target should be:

**One generic VFS execution engine, with complete, evidence-backed appointment-path coverage for every supported country.**

I would make the next implementation milestone:

`P5.1 — Complete Appointment Path Discovery & Coverage`

Acceptance criteria:

- Every country has a complete center/category/sub-category inventory.
- Every candidate combination has an explicit verification status.
- Every valid combination has an executable workflow or a documented shared workflow reference.
- Conditional steps and workflow variations are preserved.
- Unverified combinations cannot silently become bookable.
- Generated playbooks and route JSON remain synchronized.
- Automated coverage reports identify missing paths.
- Zero-PII checks pass.

**Final verdict:** The repository has the necessary foundations. The missing piece is systematic path enumeration and verification, not another booking engine.

**The current structure partially supports this, but it does not explicitly model the relationship correctly.**

Your intended hierarchy is:

```
Country Route: PK → Japan
  ├── Visa Center: Islamabad
  │     ├── Appointment Type A
  │     │     ├── A1
  │     │     ├── A2
  │     │     └── A3
  │     └── Appointment Type B
  │           ├── B1
  │           └── B2
  │
  ├── Visa Center: Karachi
  │     ├── Appointment Type A
  │     │     └── A1
  │     └── Appointment Type C
  │           ├── C1
  │           └── C2
```

The key distinction: **sub-types belong to appointment types, not directly to visa centers.** Centers determine which appointment types and their sub-types are available.

## **Current repository structure**

The existing `route.json` already uses:

```
{
  "centers": [
    {
      "code": "JPIA",
      "categories": [
        {
          "code": "SHORT_STAY",
          "name": "Short Stay",
          "subcategories": [
            { "code": "BUSINESS", "name": "Business" },
            { "code": "TOURISM", "name": "Tourism" }
          ]
        }
      ]
    }
  ]
}
```

This is structurally capable of representing your model, including different offerings at different centers.

### **Gaps to address**

1. **Terminology:** Rename `categories` to `appointment_types` in the conceptual model. `categories` is ambiguous.
2. **Global defaults:** `default_category_code` is potentially misleading when different centers offer different appointment types.
3. **Path enumeration:** Discovery must enumerate combinations independently per center and appointment type.
4. **Sub-type requirements:** Support appointment types with no sub-types, optional sub-types, and mandatory sub-types.
5. **Validation:** Never assume an appointment type or sub-type is available at another center.
6. **Workflow mapping:** Each valid combination must map to its verified workflow, including variations where necessary.

**Verdict:** No fundamental structural redesign is required. The existing center → category → subcategory nesting is correct. However, the data contract, discovery logic and coverage validation need refinement to make the intended semantics explicit.
