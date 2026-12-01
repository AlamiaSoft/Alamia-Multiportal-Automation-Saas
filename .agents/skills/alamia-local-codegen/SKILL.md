---
name: alamia-local-codegen
description: Delegate boilerplate code generation to the local qwen2.5-coder model via Ollama using scripts/ai/qwen-gen.mjs, then review and verify the draft. Use when generating new PHP/TSX files (controllers, actions, queries, pages, tests) in the Alamia SaaS Platform Starter.
---

# Alamia Local Codegen Skill (Qwen via Ollama)

Offload first drafts of new files to a local model, then review, fix and verify them yourself.
The local model writes drafts. The agent that calls it is still responsible for whether the code is correct.

## 1. Preconditions

```powershell
ollama list            # must include qwen2.5-coder:7b (14b is available for harder files)
```

If Ollama is not running, start it with `ollama serve`.

## 2. Workflow

1. **Gather exact context first** (CodeGraph / schema): real column names, routes, imports, helpers.
   The 7B model invents columns and helpers when it has no context to follow.
2. **Write a task prompt** to `scratch/` (or the conversation scratch dir) that states:
   - target file path, namespace, class/component name
   - exact DB columns, route URLs, prop shapes
   - which existing files to mirror (pass them via `--context`)
3. **Generate**:
   ```powershell
   node scripts/ai/qwen-gen.mjs --prompt scratch/task.md --out modules/X/src/Foo.php `
       --context modules/X/src/Existing.php,resources/js/lib/currency.ts
   ```
   Options: `--model qwen2.5-coder:14b`, `--temperature 0.1`, `--ctx 32768`, `--dry-run`, `--raw`.
4. **Review & fix** every draft. Common 7B defects:
   - invented columns or relations, wrong namespaces, missing `declare(strict_types=1)`
   - React: default vs named export mismatch, imports from non-existent `@/components/ui/*`
   - missing tenant scoping / authorization checks
5. **Verify**: `php -l`, `npx tsc --noEmit`, `vendor/bin/phpstan analyse`, `php artisan test`.

## 3. Rules

- One file per generation call. Keep prompts focused (< ~8k tokens of context).
- Never commit generated code that hasn't been reviewed and checked by the steps in section 2.5.
- Prefer hand-editing for small changes to existing files; use Qwen for new files.
- If the model returns no code block, the raw reply is saved as `<out>.qwen-raw.txt`.
