# TravelOS AI Copilot & MCP Tools Technical Reference

This document provides the technical specification and developer reference for the TravelOS Model Context Protocol (MCP) server, AI Copilot tools, domain query layer, and Acme test seed data.

---

## 1. Architectural Principles

### "Compute at the source, reason at the edge"
- **Deterministic Domain Layer**: Business calculations (e.g. overdue balances, days until departure, passport validity thresholds, and action blockers) are executed in PHP query objects and SQL.
- **Minimal, Structured Payloads**: Tools return bounded, compact JSON structures rather than unrestricted database tables or raw Eloquent models.
- **LLM Reasoning**: The LLM agent receives structured facts and synthesizes clear, conversational answers for end users.

### Multi-Tenancy & Authorization Invariants
- **Automatic Tenancy Resolution**: Multi-tenancy is enforced via path-based routing (`InitializeTenancyByPath`), `check_tenant_status`, and `user_belongs_to_tenant`.
- **Zero Tenant Spoofing**: Tool schemas **never** accept `tenant_id`. Unauthenticated or cross-tenant data access is impossible by design.

---

## 2. MCP Endpoint & Protocol

### Endpoint Specification
- **URL**: `POST {tenant}/api/v1/travelos/copilot/mcp`
- **Authentication**: Bearer Token (`auth:sanctum`) or Session Cookie
- **Protocol**: JSON-RPC 2.0 (Model Context Protocol standard)

### Supported JSON-RPC Methods

#### `tools/list`
Lists all 9 registered semantic tools with their descriptions and JSON schemas.
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list"
}
```

#### `tools/call`
Executes a specific tool within the authenticated tenant context.
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "travel.booking.attention",
    "arguments": {
      "limit": 5
    }
  }
}
```

---

## 3. The 9 Semantic Tools Catalog

### 1. `travel.customer.summary`
- **Class**: [`CustomerSummaryQuery`](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/modules/TravelOS/src/Queries/CustomerSummaryQuery.php)
- **Description**: Retrieve comprehensive customer profile, passport validity status (6-month travel rule), lifetime spending, outstanding balance, active bookings, recent leads, and upcoming appointments.
- **Input Schema**:
  ```json
  {
    "customer_id": "integer (optional)",
    "query": "string (optional - matches name, email, phone, or passport)"
  }
  ```
- **Example Response**:
  ```json
  {
    "found": true,
    "customer": {
      "id": 1,
      "name": "Ahmed Al-Mansoor",
      "email": "ahmed.mansoor@example.com",
      "phone": "+971 50 123 4567",
      "passport_number": "N98765432",
      "passport_status": "valid",
      "passport_valid_for_travel": true,
      "is_vip": true
    },
    "financial_summary": {
      "total_bookings_count": 3,
      "total_spent": 16300.00,
      "total_paid": 16300.00,
      "outstanding_balance": 0.00,
      "has_overdue_balance": false
    },
    "active_bookings": [...]
  }
  ```

---

### 2. `travel.booking.summary`
- **Class**: [`BookingSummaryQuery`](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/modules/TravelOS/src/Queries/BookingSummaryQuery.php)
- **Description**: Retrieve detailed booking status, package information, passenger roster, financial summary (total, paid, balance), ticketing status, visa status, and computed action blockers.
- **Input Schema**:
  ```json
  {
    "reference_no": "string (optional - e.g. BK-202609-ATTN01)",
    "booking_id": "integer (optional)"
  }
  ```
- **Action Blockers Computed**:
  - Unissued tickets for departures within 7 days.
  - Pending visas for trips departing within 14 days.
  - Outstanding unpaid balances.

---

### 3. `travel.booking.attention`
- **Class**: [`BookingAttentionQuery`](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/modules/TravelOS/src/Queries/BookingAttentionQuery.php)
- **Description**: Identify critical operational attention items requiring staff action today sorted by severity (`critical` > `high` > `medium`).
- **Input Schema**:
  ```json
  {
    "branch_id": "integer (optional)",
    "limit": "integer (optional, default 10)"
  }
  ```
- **Attention Categories**:
  - `unissued_tickets_urgent`: Departures in $\le 7$ days with missing flight tickets.
  - `pending_visa_near_departure`: Departures in $\le 14$ days with visa applications under review.
  - `overdue_receivable`: Confirmed bookings with unpaid balances.
  - `expiring_passport`: Travelers on upcoming trips with passports expiring in $< 6$ months.

---

### 4. `travel.operations.my_work`
- **Class**: [`MyWorkQuery`](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/modules/TravelOS/src/Queries/MyWorkQuery.php)
- **Description**: Retrieve operational workload for staff: today's scheduled consultations/appointments, upcoming appointments, and open leads requiring follow-up.
- **Input Schema**:
  ```json
  {
    "user_id": "integer (optional, defaults to authenticated user)"
  }
  ```

---

### 5. `travel.booking.search`
- **Class**: [`BookingSearchQuery`](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/modules/TravelOS/src/Queries/BookingSearchQuery.php)
- **Description**: Multi-attribute bounded search across bookings, customer names, passport numbers, phones, statuses, and date ranges.
- **Input Schema**:
  ```json
  {
    "query": "string (optional)",
    "status": "string (optional: draft|confirmed|completed|cancelled)",
    "branch_id": "integer (optional)",
    "date_from": "string (optional)",
    "date_to": "string (optional)",
    "limit": "integer (optional, max 20, default 10)"
  }
  ```

---

### 6. `travel.sales.summary`
- **Class**: [`SalesReportQuery`](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/modules/TravelOS/src/Queries/SalesReportQuery.php)
- **Description**: Aggregate sales and revenue metrics (total bookings, gross volume, collected revenue, outstanding receivables, branch breakdown, top packages) for a given period.
- **Input Schema**:
  ```json
  {
    "period": "string (optional: today|this_week|this_month|last_month|this_year|custom)",
    "date_from": "string (optional)",
    "date_to": "string (optional)",
    "branch_id": "integer (optional)"
  }
  ```

---

### 7. `travel.payment.summary`
- **Class**: [`PaymentSummaryQuery`](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/modules/TravelOS/src/Queries/PaymentSummaryQuery.php)
- **Description**: Retrieve detailed payment ledger breakdown, outstanding balances, and transaction history for a booking or across a customer's lifetime account.
- **Input Schema**:
  ```json
  {
    "booking_id": "integer (optional)",
    "reference_no": "string (optional)",
    "customer_id": "integer (optional)"
  }
  ```

---

### 8. `travel.visa.status`
- **Class**: [`VisaStatusQuery`](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/modules/TravelOS/src/Queries/VisaStatusQuery.php)
- **Description**: Visa application tracking, embassy reference check, and 6-month international travel passport validity compliance analysis.
- **Input Schema**:
  ```json
  {
    "passport_number": "string (optional)",
    "visa_application_id": "integer (optional)",
    "booking_id": "integer (optional)"
  }
  ```

---

### 9. `travel.booking.activity`
- **Class**: [`BookingActivityQuery`](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/modules/TravelOS/src/Queries/BookingActivityQuery.php)
- **Description**: Chronological audit timeline and lifecycle events (creation, confirmation, payments, tickets, visas, notes) for a booking.
- **Input Schema**:
  ```json
  {
    "reference_no": "string (optional)",
    "booking_id": "integer (optional)"
  }
  ```

---

## 4. Acme Test Seed Data & Verification

Run the idempotent seeder to populate realistic test scenarios:
```powershell
php artisan db:seed --class="Modules\TravelOS\Database\Seeders\TravelOSDatabaseSeeder"
```

### Seeded Scenarios for Testing
| Scenario | Data Record | Expected Tool Behavior |
| :--- | :--- | :--- |
| **Urgent Attention (No Tickets)** | Booking `BK-202609-ATTN01` | Flagged as `critical` in `travel.booking.attention` (departure in 4 days, unissued tickets). |
| **Urgent Attention (Pending Visa)** | Booking `BK-202609-ATTN02` | Flagged as `high` in `travel.booking.attention` (departure in 8 days, visa under review). |
| **Overdue Balance** | Booking `BK-202609-ATTN03` | Flagged as `medium` in `travel.booking.attention` ($2,500 overdue balance). |
| **Expiring Passport (< 6m)** | Customer `Zayd Qureshi` (`P12345678`) | `travel.customer.summary` & `travel.visa.status` alert `< 6 months validity` (expires in 70 days). |
| **Staff Workload** | User `admin@acme.com` | `travel.operations.my_work` returns today's appointments (11:00 AM & 3:00 PM) and open leads. |
| **Sales Analytics** | Multi-Month bookings | `travel.sales.summary` with `this_month` returns aggregate revenue breakdown & top packages. |

### Running Automated Feature Tests
```powershell
php artisan test modules/TravelOS/tests/Feature/CopilotMcpToolsTest.php
```
