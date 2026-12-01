---
name: alamia-cli-tooling
description: Guide to using and extending the 13 built-in enterprise CLI commands in the Alamia SaaS Platform Starter.
---

# Alamia CLI Tooling Skill

This skill documents the 13 enterprise Artisan CLI commands provided by `alamia-core` for platform management, developer workflows, diagnostics, and scaffolding.

---

## 1. Complete Command Catalog

| Command | Purpose | Example Usage |
| :--- | :--- | :--- |
| `alamia:doctor` | Diagnoses platform health, DB connections, Redis, and offers self-healing `--fix` | `php artisan alamia:doctor` |
| `alamia:make-module` | Scaffolds a new 24-folder DDD business module with manifest, providers, routes, and tests | `php artisan alamia:make-module HRM` |
| `alamia:tenant:create` | Creates a new tenant workspace using the decoupled provisioning pipeline | `php artisan alamia:tenant:create --id=globex --name="Globex Corp"` |
| `alamia:context` | Generates a complete AI SDK context snapshot (`.ai/context-snapshot.md`) | `php artisan alamia:context` |
| `alamia:stubs:publish` | Publishes customizable DDD stubs into `stubs/alamia-stubs/` | `php artisan alamia:stubs:publish` |
| `alamia:deps` | Renders an ASCII dependency graph of all platform domains and modules | `php artisan alamia:deps` |
| `alamia:modules` | Interactive terminal browser for all installed business modules and their statuses | `php artisan alamia:modules` |
| `alamia:release` | Runs pre-flight checks, bumps version numbers, and updates the changelog | `php artisan alamia:release --type=minor` |
| `alamia:upgrade:check`| Analyzes installed modules for breaking changes against a new kernel version | `php artisan alamia:upgrade:check 2.0.0` |
| `alamia:market` | Browses the official Alamia SaaS catalog (CRM, Booking, AgencyOS, OTT, etc.) | `php artisan alamia:market` |
| `alamia:make-artifact`| Generates individual DDD classes (service, action, dto, contract) inside modules | `php artisan alamia:make-artifact TravelOS Action ConfirmBookingAction` |
| `alamia:validate-module`| Validates a module's `module.json` manifest schema and service providers | `php artisan alamia:validate-module TravelOS` |
| `alamia:install` | Interactive onboarding wizard for fresh platform installations | `php artisan alamia:install` |

---

## 2. Common Scenarios

### Diagnosing and Repairing the Platform
```bash
# Run read-only diagnostic
php artisan alamia:doctor

# Run automatic self-healing repair
php artisan alamia:doctor --fix
```

### Refreshing AI Context Snapshot
When major architectural changes are made, update `.ai/context-snapshot.md` for AI agent context:
```bash
php artisan alamia:context
```

### Validating a Business Module
```bash
php artisan alamia:validate-module TravelOS
```
