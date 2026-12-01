I think this should become the **largest feature after the Platform Manager**, because once this exists, every future SaaS (CRM, AgencyOS, OTT, RestaurantOS, ClinicFlow, etc.) immediately inherits a polished customer portal.

I also wouldn't build this as "one dashboard." I'd build it as a **Tenant Experience Framework**.

---

# PRD — Phase 5: Tenant Experience Framework

## Vision

Build a production-ready Tenant Panel that automatically becomes the customer-facing administration portal for every SaaS built on Alamia.

The Tenant Panel must be:

* Multi-tenant aware
* Module-driven
* Event-driven
* Extensible
* Zero business-specific assumptions
* White-label
* Marketplace-ready

Business modules should only contribute functionality—not build dashboards, layouts, settings, navigation, or common management screens.

---

# Architecture

```
Starter Kit
│
├── Public Website
│
├── Platform Panel
│      (Developer)
│
├── Tenant Panel
│      (Customer)
│
└── Business Modules
       CRM
       Agency
       Booking
       OTT
       HR
       ...
```

---

# Goals

The Tenant Panel should provide:

* workspace management
* team management
* billing
* settings
* developer portal
* notifications
* audit
* integrations
* module management

while allowing every module to extend:

* navigation
* dashboard widgets
* settings
* permissions
* widgets
* reports
* menu items
* quick actions

---

# Success Criteria

A freshly cloned Starter Kit should provide:

✅ Marketing Website

✅ Platform Panel

✅ Tenant Panel

without writing a single line of application code.

Then a CRM module simply injects CRM functionality.

---

# Sprint 5.1 — Tenant Panel Foundation

Goal

Create the shell.

## Deliverables

```
Tenant Filament Panel

Tenant Authentication

Tenant Layout

Navigation

Dashboard

Profile

Workspace Context

Tenant Middleware

Tenant Menu Builder
```

### New

```
TenantPanelProvider

TenantDashboard

TenantNavigationBuilder

TenantLayout

TenantMiddleware
```

---

## Features

Tenant Panel

```
Dashboard

Workspace

Users

Billing

Settings

Developer

Modules

Notifications

Audit

Help
```

No business modules yet.

---

## Verification

```
Tenant login

Tenant logout

Tenant dashboard

Tenant context switching

No cross-tenant leakage
```

---

# Sprint 5.2 — Workspace Management

Goal

Everything related to the company itself.

## Workspace

```
General

Logo

Brand

Timezone

Language

Currency

Business Hours
```

## Domains

```
Subdomains

Custom Domains

SSL

DNS Status
```

## Tenant Metadata

```
Company

Industry

Website

Phone

Address
```

---

# Sprint 5.3 — User & Identity Center

Goal

Everything about people.

## Pages

```
Users

Teams

Invitations

Roles

Permissions

Groups

Sessions

Devices
```

## Integrates

Identity Domain

Authorization Domain

Administration Domain

---

# Sprint 5.4 — Billing Center

Uses Billing Domain.

Pages

```
Current Plan

Invoices

Usage

Subscription

Upgrade

Downgrade

Payment Methods

Credits
```

Widgets

```
Storage

Users

API Usage

AI Credits

Quota
```

---

# Sprint 5.5 — Settings Framework

This is extremely important.

Do NOT hardcode settings.

Build a Settings Registry.

Example

Core contributes

```
General

Brand

Localization

Security

Notifications
```

CRM contributes

```
CRM

Pipeline

Statuses

Automation
```

Agency contributes

```
Agency

Projects

Time Tracking
```

Everything merges automatically.

---

## New Components

```
SettingsRegistry

SettingsSection

SettingsPageProvider
```

---

# Sprint 5.6 — Notifications Center

Pages

```
Inbox

Announcements

Preferences

Channels

History
```

Supports

```
Email

SMS

Push

Slack

Teams

Discord

WhatsApp

Webhook
```

---

# Sprint 5.7 — Audit Center

Uses Audit Domain.

Pages

```
Activity

Authentication

Security

Exports

API

Changes
```

Widgets

```
Latest Activity

Failed Logins

Recent Actions
```

---

# Sprint 5.8 — Integrations Center

Pages

```
Connected Apps

OAuth

API Keys

Webhooks

AI Providers

Payments

Storage

Email

SMS
```

Future

```
Google

Microsoft

GitHub

OpenAI

Anthropic

Gemini

Stripe

Twilio

Mailgun

Cloudflare
```

---

# Sprint 5.9 — Developer Center (Tenant)

Different from Platform Manager.

Tenant Developers need

```
API Keys

Tokens

OAuth Apps

Webhooks

Queues

Logs

Events

SDK

Documentation
```

Exactly like GitHub.

---

# Sprint 5.10 — Installed Modules

Tenant controls licensed modules.

Example

```
CRM

enabled

Agency

enabled

HR

disabled

AI

enabled
```

Unlike Platform Manager:

Platform Manager

Developer enables modules globally.

Installed Modules

Tenant enables licensed modules.

Two completely different concepts.

---

# Sprint 5.11 — Dashboard Widget Framework

Instead of building dashboards manually...

Build a Widget Registry.

Core widgets

```
Workspace

Users

Usage

Notifications

Audit

Billing
```

CRM module adds

```
Sales Funnel

Revenue

Deals

Tasks
```

Agency module adds

```
Projects

Hours

Invoices
```

Widgets appear automatically.

---

# Sprint 5.12 — Navigation Injection Framework

Perhaps the single most important sprint.

Every module contributes

```
Navigation

Settings

Permissions

Widgets

Quick Actions

Reports
```

Example

CRM

```
CRM

Customers

Deals

Pipeline

Reports
```

Agency

```
Agency

Clients

Projects

Invoices
```

Platform merges them automatically.

No manual registration.

---

# Sprint 5.13 — Tenant Marketplace

Future.

```
Marketplace

Browse

Install

Purchase

Update

License

Reviews
```

Eventually backed by Alamia Marketplace.

---

# New Platform Registries

This is the architectural piece I'd prioritize because it keeps the platform extensible.

```
NavigationRegistry

DashboardRegistry

SettingsRegistry

WidgetRegistry

PermissionRegistry

ReportRegistry

QuickActionRegistry

IntegrationRegistry

NotificationRegistry

MenuRegistry
```

Each module simply registers contributions during boot.

---

# DAG / Dependency Order

```text
Sprint 5.1  Tenant Panel Foundation
        │
        ▼
Sprint 5.2  Workspace
        │
        ▼
Sprint 5.3  Identity
        │
        ▼
Sprint 5.4  Billing
        │
        ▼
Sprint 5.5  Settings Registry
        │
        ▼
Sprint 5.6  Notifications
        │
        ▼
Sprint 5.7  Audit
        │
        ▼
Sprint 5.8  Integrations
        │
        ▼
Sprint 5.9  Developer Center
        │
        ▼
Sprint 5.10 Installed Modules
        │
        ▼
Sprint 5.11 Widget Registry
        │
        ▼
Sprint 5.12 Navigation & Extension Framework
        │
        ▼
Sprint 5.13 Marketplace
```

## Architectural Rule for the Dev Agent

Every feature added during Phase 5 must answer these questions before implementation:

1. **Is this a platform capability that every SaaS would need?** If yes, implement it in `alamia-core`.
2. **Can business modules extend it without modifying core code?** If not, introduce or enhance a registry/extension point rather than hardcoding behavior.
3. **Does it belong to the Platform Panel or the Tenant Panel?** Developer-only capabilities belong in the Platform Panel; customer-facing workspace capabilities belong in the Tenant Panel.
4. **Can a future module contribute to navigation, settings, widgets, permissions, reports, or quick actions through a public API?** If not, redesign the feature before implementation.

Following these principles ensures the Starter Kit remains a reusable SaaS platform rather than evolving into a single application with embedded business logic.


I would avoid treating the Tenant Area as "just another dashboard."

This is where the value of Alamia as a platform really shows. Every SaaS you build (CRM, AgencyOS, OTT, RestaurantOS, ClinicFlow, etc.) should inherit a **complete tenant portal** automatically, and the only thing you add is the business-specific functionality.

I would structure it like this.

# Layer 1 — Platform Dashboard (built into Alamia Core)

Every tenant gets this automatically.

```
Tenant Portal
│
├── Home
├── Workspace
├── Users
├── Security
├── Billing
├── Settings
├── Notifications
├── Audit
├── Integrations
├── Developer
└── Installed Modules
```

This entire section belongs to **alamia-core**.

---

# Home Dashboard

Think "Workspace Overview", not charts everywhere.

Widgets:

* Welcome
* Current Plan
* Usage
* Team Members
* Notifications
* Recent Activity
* Pending Tasks
* Billing Status
* Installed Modules
* Health Status

Example:

```
-------------------------------------------------
Welcome back Ali

Professional Plan

9 Users

CRM + Agency + AI enabled

Storage: 31%

API Calls: 12%

Invoices

Recent Activity

Announcements
-------------------------------------------------
```

No SaaS-specific widgets.

Only platform widgets.

---

# Workspace

The company itself.

```
Workspace

General

Logo

Brand

Timezone

Locale

Currency

Business Hours

Domains

Custom Domain

Subdomains

Tenant Metadata
```

---

# Users

Everything related to users.

```
Users

Invitations

Groups

Teams

Roles

Permissions

API Tokens

Sessions

Devices

```

---

# Security

```
Password Policy

2FA

SSO

OAuth

IP Restrictions

Trusted Devices

Sessions

Audit
```

---

# Billing

```
Current Plan

Invoices

Payment Methods

Usage

Quotas

Upgrade

Downgrade

Subscription History
```

---

# Notifications

```
Email

SMS

Push

Webhooks

Slack

Discord

Teams

Preferences
```

---

# Audit

```
Activity

Logins

API Activity

Exports

Security Events

Admin Actions
```

---

# Integrations

Instead of hiding OAuth.

Give a nice integrations page.

```
Google

Microsoft

Slack

GitHub

Stripe

OpenAI

Anthropic

Gemini

Twilio

WhatsApp

Zapier

Webhook

...
```

---

# Developer

This is huge.

Every SaaS eventually wants this.

```
Developer

API Keys

OAuth Apps

Personal Tokens

Webhooks

Logs

Queues

Jobs

Events

Rate Limits

Documentation
```

Exactly like GitHub.

---

# Installed Modules

This is where tenant admins enable/disable modules they have licensed.

Example

```
CRM

enabled

Agency

enabled

Bookings

disabled

AI Assistant

enabled

Support Desk

disabled
```

Notice...

Platform Manager
= Developer

Installed Modules
= Tenant

Completely different purposes.

---

# Layer 2 — Business Modules

Below Platform Dashboard comes business functionality.

Example:

```
Tenant Portal

Home

Workspace

Users

Billing

Developer

Modules

-------------------

CRM

Customers

Contacts

Deals

Pipeline

-------------------

Agency

Clients

Projects

Invoices

Time Tracking

-------------------

Support

Tickets

Knowledge Base

Live Chat
```

These menus are injected by modules.

Not hardcoded.

---

# Module Injection

Every module should declare:

```json
{
    "navigation": {
        "group": "CRM",
        "label": "Customers",
        "icon": "heroicon-o-users",
        "sort": 10
    }
}
```

Platform loads these automatically.

No manual registration.

---

# Future Marketplace

Imagine installing

```
AI Chat

HR

CRM

Booking

Support

Inventory
```

Immediately

```
Tenant Dashboard

CRM

HR

Inventory

Booking

Support
```

appears automatically.

---

# Tenant Settings Architecture

I would split settings.

```
Settings

General

Brand

Localization

Billing

Security

Developer

Modules

Notifications

Advanced
```

Each module can contribute settings.

Example

CRM module adds

```
CRM

Lead Pipeline

Statuses

Scoring

Automation
```

Agency module adds

```
Agency

Project Statuses

Client Portal

Time Tracking
```

Again, automatic.

---

# Filament Panel Separation

I would define three distinct Filament panels from the outset:

```
Platform Panel
```

For you (developer/SaaS owner).

* Platform Manager
* Marketplace
* Diagnostics
* Module Generator
* Doctor
* Monitoring
* Tenants
* Billing
* Licensing

```
Tenant Panel
```

For customer administrators.

* Workspace
* Users
* Billing
* Security
* Installed Modules
* Business Modules

```
Public Site
```

Marketing website + authentication.

---

## Recommendation

I would make **Tenant Experience** the next major milestone after Platform Manager.

Specifically:

1. Build the **Tenant Panel shell** (navigation, layout, dashboard).
2. Implement all **core platform pages** (Workspace, Users, Billing, Security, Developer, Installed Modules).
3. Add a **navigation injection system** so business modules can register menus, dashboards, widgets, settings pages, permissions, and dashboard cards.
4. Only then start building business modules (CRM, AgencyOS, OTT, etc.).

That sequence ensures every future SaaS automatically inherits a polished, production-ready tenant experience, and each new module only needs to contribute its own domain-specific features instead of rebuilding common administration capabilities.
