# Alamia SaaS Platform Starter

<p align="center">
  <strong>Enterprise Multi-Tenant Modular SaaS Platform & Vertical Starter Engine</strong>
</p>

---

## 🌟 Overview

**Alamia SaaS Platform Starter** is a production-grade, multi-tenant modular SaaS starter kit designed for launching scalable vertical SaaS products. It features an isolated platform kernel (`packages/alamia-core`), a decoupled tenant provisioning engine, dynamic module discovery, full DDD 24-folder domain structuring, and out-of-the-box business verticals including **TravelOS** and **CRM**.

---

## 🏛️ System Architecture

```
Alamia SaaS Platform
│
├── packages/alamia-core/         <-- Platform Kernel (Platform API, Auth, Tenancy, Billing, Audit)
│
├── modules/                      <-- Pluggable Business Modules
│   ├── TravelOS/                 <-- Travel Agency & Vertical SaaS Engine
│   │   ├── Branches              <-- Multi-branch / office scoping layer
│   │   ├── Customers & Leads     <-- Traveler profiles, passports, lead conversion
│   │   ├── Appointments          <-- Consultation & visa scheduling
│   │   ├── Packages & Bookings   <-- Tour packages, bookings, passenger rosters
│   │   ├── Tickets & Visas       <-- Flight ticket issuance, visa tracking
│   │   ├── Hajj & Umrah          <-- Group pilgrimage operations, hotel & transport
│   │   ├── Payments              <-- Multi-currency receipts, installment plans
│   │   ├── Suppliers             <-- Airline & hotel partner invoices
│   │   ├── Reports               <-- Real-time sales, revenue & agent analytics
│   │   └── Copilot (AI)          <-- MCP Tools for AI agents & automated workflows
│   │
│   └── CRM/                      <-- Contact management & sales pipeline
│
└── app/                          <-- Host Platform Entry Points
    ├── Filament/                 <-- Back-office panels (Admin & Tenant Workspace)
    └── Models/Marketing/         <-- Dynamic CMS & Marketing Engine
```

---

## 🚀 Quick Start & Local Execution

### Prerequisites
- **PHP 8.3+** with extensions (`pdo`, `mbstring`, `openssl`, `tokenizer`, `json`)
- **Composer 2.7+**
- **SQLite** (default for local development) or **PostgreSQL / MySQL**

### Installation

```bash
# 1. Clone the repository
git clone <repo-url> alamia-saas
cd alamia-saas

# 2. Install dependencies
composer install

# 3. Environment configuration
copy .env.example .env
php artisan key:generate

# 4. Database setup & migrations
touch database/database.sqlite
php artisan migrate --seed

# 5. Verify system health
php artisan alamia:doctor

# 6. Start the local server
php artisan serve --port=8080
```

---

## 🌐 Application URLs

| Service | Local URL | Description |
| :--- | :--- | :--- |
| **Public Marketing Site** | [http://127.0.0.1:8080](http://127.0.0.1:8080) | Dynamic marketing landing page, features, pricing, contact |
| **Developer Center & Admin** | [http://127.0.0.1:8080/admin](http://127.0.0.1:8080/admin) | Super Admin platform panel, module management, system health |
| **Tenant Workspace Panel** | [http://127.0.0.1:8080/app/{tenant}](http://127.0.0.1:8080/app/{tenant}) | Multi-tenant operational panel (TravelOS, CRM, Workspace Settings) |
| **Tenant REST APIs** | `http://127.0.0.1:8080/{tenant}/api/v1/` | Sanctum-authenticated JSON:API endpoints |

---

## 🔐 Testing Accounts & Credentials

The database seeder provisions standard test accounts for both central administration and tenant workspaces:

| Role | Email | Password | Target URL / Scope |
| :--- | :--- | :--- | :--- |
| **Platform Super Admin** | `admin@alamia.io` | `password` | [http://127.0.0.1:8080/admin](http://127.0.0.1:8080/admin) (Central Platform) |
| **Tenant Admin (`acme`)** | `admin@acme.com` | `password` | [http://127.0.0.1:8080/app/acme](http://127.0.0.1:8080/app/acme) (Acme Inc Workspace) |
| **Tenant Admin (`demo`)** | `admin@demo.com` | `password` | [http://127.0.0.1:8080/app/demo](http://127.0.0.1:8080/app/demo) |

---

## 🛠️ CLI Management Tooling

Alamia comes with 13 built-in enterprise CLI commands:

```bash
# Run full system diagnostics and self-healing
php artisan alamia:doctor

# Provision a new multi-tenant organization
php artisan alamia:tenant:create

# Scaffold a new 24-folder DDD business module
php artisan alamia:make-module <ModuleName>

# View installed modules and their status
php artisan alamia:modules

# Visualize module dependency graph
php artisan alamia:deps

# Validate module manifests and schemas
php artisan alamia:validate-module <ModuleName>
```

---

## ✈️ TravelOS Module Architecture

TravelOS provides a full-featured travel agency management suite operating with dual entry points (**Filament Back-Office UI** + **REST JSON APIs**):

### Key Capabilities:
- **Branch & Office Scoping**: Complete data isolation across agency head offices and branch locations via `BelongsToBranch`.
- **Traveler & Lead Pipeline**: Customer passport registry, document attachments, VIP tags, and one-click Lead-to-Customer conversion.
- **Tour Packages & Bookings**: Fixed departure and custom tour packages, passenger rosters, automated reference generator (`BK-YYYYMM-XXXXX`).
- **Ticketing & Visa Operations**: Flight PNR tracking, embassy visa document checklists, and status pipelines.
- **Hajj & Umrah Pilgrimage Operations**: Group rosters, pilgrim badges, room allocations, and transport fleet scheduling.
- **Financial & Payment Ledger**: Milestone installments, multi-currency receipts, refund tracking, and overdue reminders.
- **Supplier & Partner Invoicing**: Airline, hotel, and local operator expense management.
- **AI Copilot & MCP Tools**: Integration-ready MCP tool suite for AI assistants (`travelos_search_customer`, `travelos_get_booking`, `travelos_create_lead`, etc.).

---

## 🧪 Testing & Verification

Run the test suite using Pest:

```bash
# Run full test suite
php -d memory_limit=1G ./vendor/bin/pest

# Run module boundary architecture tests
php vendor/bin/deptrac analyze
```

---

## 📄 License
Proprietary software. All rights reserved.