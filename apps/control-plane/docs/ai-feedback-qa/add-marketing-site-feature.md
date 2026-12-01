# Phase 5.1: Platform Experience — Marketing Website & CMS

## Objective

Implement a **production-ready Marketing Website & CMS** as a first-class Platform capability of the Alamia SaaS Platform Starter.

This is **not** a business module.

It is part of the **default Platform Experience** that every SaaS built on Alamia should receive out of the box.

The goal is that immediately after cloning the Starter Kit, installing dependencies, running migrations and opening the application, developers are presented with a professional SaaS landing website instead of Laravel's default welcome page.

All marketing content must be manageable from Filament without editing configuration files or Blade templates.

---

# Architectural Principle

This implementation must follow the architectural vision of Alamia.

There are four layers:

```
Starter Kit
    │
    ▼
Platform Experience
    │
    ▼
Business Modules
    │
    ▼
Alamia Platform Kernel
```

The Marketing Website belongs to the **Platform Experience**.

It is neither:

* a CRM feature
* an AgencyOS feature
* an OTT feature
* a Booking feature

Every SaaS needs a marketing website.

Therefore it belongs to the Platform layer.

---

# Core Principles

The implementation must follow these rules.

## Rule 1

Everything should be editable from Filament.

No developer should edit PHP config files just to:

* change logo
* change company name
* edit hero
* edit pricing
* change footer

These belong inside the CMS.

---

## Rule 2

Do NOT build a page builder.

No drag-and-drop editor.

No Elementor clone.

No block editor.

Instead build structured content.

---

## Rule 3

Everything must be reusable by future SaaS products.

If the feature would benefit:

* CRM
* AgencyOS
* Booking
* OTT
* LMS
* HR

then it belongs here.

---

## Rule 4

Separate content from presentation.

Store only structured content.

Never store HTML blobs.

Themes render the content.

---

# Desired User Experience

Fresh install should provide:

```
/

Landing Website

/features

/pricing

/contact

/login

/register

/dashboard

/admin
```

without any additional development.

---

# Filament Navigation

Create a top-level navigation group:

```
Platform

    Website

        Branding

        Pages

        Navigation

        Hero

        Features

        Pricing

        FAQ

        Testimonials

        Footer

        SEO

        Media
```

This should become the default website management experience.

---

# Initial Scope

Implement the following capabilities.

---

## 1. Branding

Administrator should be able to manage:

* Application Name
* Tagline
* Logo
* Favicon
* Primary Color
* Secondary Color
* Accent Color
* Footer Copyright
* Social Links

Supported social links:

* Facebook
* X
* LinkedIn
* Instagram
* YouTube
* GitHub

---

## 2. Hero Section

Editable fields:

Headline

Sub-headline

Primary CTA

Secondary CTA

Background image

Hero image

Video URL (optional)

---

## 3. Features Section

Create a repeatable collection.

Each feature contains:

* Icon
* Title
* Description
* Display Order

---

## 4. Pricing

Create Plans.

Each plan contains:

* Name
* Price
* Billing Period
* Description
* Badge

Feature list

Button Text

Popular flag

Display order

Future Billing module should be able to reuse these records.

Do not duplicate plan concepts.

---

## 5. Testimonials

Each testimonial contains:

* Name

* Company

* Position

* Avatar

* Rating

* Quote

---

## 6. FAQ

Repeatable questions.

Question

Answer

Sort Order

---

## 7. Footer

Editable:

Columns

Links

Copyright

Privacy

Terms

Contact

Newsletter text

---

## 8. Navigation

Manage:

Header menu

Footer menu

Order

External links

Target

Visibility

---

## 9. SEO

Global settings:

Site Title

Meta Description

OpenGraph Image

Twitter Image

Analytics ID

Verification Codes

Robots

Canonical URL

---

## 10. Media Library

Create a reusable Media capability.

Future modules must reuse this.

Examples:

CRM uploads

OTT thumbnails

Agency assets

Marketing images

Support attachments

should all use the same media layer.

Avoid duplicate upload implementations.

---

# Public Website

Build a modern Tailwind website.

Pages:

Home

Pricing

Features

Contact

Privacy

Terms

404

Authentication pages should seamlessly match the site's branding.

---

# Theme Architecture

Design for future themes.

Do NOT hardcode styling into business logic.

Introduce a presentation abstraction.

Example:

```
themes/

    default/

    corporate/

    startup/

    dark/
```

Only implement the **default** theme now.

Architecture must allow multiple themes later.

---

# Database Design

Normalize the schema.

Avoid JSON blobs where structured data is appropriate.

Prefer relational models.

Use JSON only where flexibility provides a clear benefit.

---

# Filament Resources

Implement proper Filament Resources.

Examples:

BrandingResource

FeatureResource

PricingResource

FaqResource

TestimonialResource

NavigationResource

SeoResource

MediaResource

Use Relation Managers where appropriate.

---

# Performance

Requirements:

* eager loading

* image optimization ready

* caching ready

* route caching compatible

* config caching compatible

* queue friendly

Avoid N+1 queries.

---

# Multi-tenancy

Design with future tenant-specific websites in mind.

Phase 1:

Central marketing website only.

Future:

Each tenant may optionally have:

* custom branding

* custom domain

* own landing page

* own theme

Do not block this future capability.

---

# Docker Support

The implementation must work correctly inside Docker.

Verify against:

SQLite

PostgreSQL

Run and verify using Docker Compose.

The website must work without modification in both environments.

Future support for dedicated tenant databases must not require architectural changes.

---

# Testing

Create comprehensive tests covering:

Branding CRUD

Hero CRUD

Features CRUD

Pricing CRUD

FAQ CRUD

Navigation CRUD

SEO CRUD

Media uploads

Public page rendering

Authentication styling

Filament permissions

SQLite compatibility

PostgreSQL compatibility

Docker execution

No regressions.

---

# Documentation

Create documentation describing:

* Website architecture

* Theme architecture

* Branding

* CMS usage

* Extending sections

* Creating new themes

* Developer extension points

---

# Non-Goals

Do NOT implement:

* drag & drop page builders

* WYSIWYG HTML editors

* newsletter providers

* marketing automation

* email campaigns

* CRM

* lead management

* funnels

* A/B testing

Those belong in future Business Modules.

---

# Success Criteria

A fresh Alamia installation should feel like a commercial SaaS product rather than a Laravel project.

After installation, the administrator should be able to:

1. Log into Filament.
2. Upload a logo.
3. Change the company name.
4. Edit the landing page.
5. Manage pricing.
6. Edit FAQs.
7. Configure SEO.
8. Manage navigation.
9. Upload media.
10. Publish changes immediately.

No code changes should be required.

---

# Implementation Rules

* Respect the existing DDD architecture.
* Respect Deptrac boundaries.
* Respect public kernel APIs.
* Keep Platform Experience separate from Business Modules.
* Do not introduce shortcuts that reduce long-term extensibility.
* If any kernel change becomes necessary, document:

  1. Which public API was insufficient.
  2. Why it could not be solved in the Platform Experience layer.
  3. Why the change benefits multiple future SaaS products.
* Keep the implementation modular, testable, Docker-compatible, PostgreSQL-compatible, and ready for future multi-theme and per-tenant website support.

One recommendation before implementation: I would **split this work into a dedicated Phase 5.1 ("Platform Experience")** and keep it separate from the CLI tooling. The marketing website, CMS, branding, media, themes, and public-facing experience are substantial platform capabilities on their own and will likely become one of Alamia's biggest differentiators. Separating them from developer tooling will make planning, testing, and future evolution much cleaner.
