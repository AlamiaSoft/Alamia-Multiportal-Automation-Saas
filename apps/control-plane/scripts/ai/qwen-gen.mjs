#!/usr/bin/env node
/**
 * qwen-gen — local code generation via Ollama (default: qwen2.5-coder:7b).
 *
 * Sends a task prompt (plus optional context files) to a local Ollama model,
 * extracts the first fenced code block from the reply, and writes it to --out.
 * Generated code is a DRAFT: the calling agent must review, fix and verify it
 * (php -l, tsc, PHPStan, tests) before it is considered done.
 *
 * Usage:
 *   node scripts/ai/qwen-gen.mjs --prompt <task.md> --out <file> [options]
 *
 * Options:
 *   --prompt <file>        Task description (required)
 *   --out <file>           Destination file for the extracted code (required)
 *   --context <a,b,...>    Comma-separated files included verbatim as reference context
 *   --model <name>         Ollama model (default: $QWEN_MODEL or qwen2.5-coder:7b)
 *   --temperature <n>      Sampling temperature (default: 0.2)
 *   --ctx <n>              Context window tokens (default: 16384)
 *   --host <url>           Ollama host (default: $OLLAMA_HOST or http://localhost:11434)
 *   --raw                  Write the full reply instead of the first code block
 *   --dry-run              Print the assembled prompt and exit
 */

import fs from 'node:fs';
import path from 'node:path';

function parseArgs(argv) {
    const args = {};
    for (let i = 0; i < argv.length; i++) {
        const key = argv[i];
        if (!key.startsWith('--')) continue;
        const name = key.slice(2);
        const next = argv[i + 1];
        if (next === undefined || next.startsWith('--')) {
            args[name] = true;
        } else {
            args[name] = next;
            i++;
        }
    }
    return args;
}

function fail(message) {
    console.error(`qwen-gen: ${message}`);
    process.exit(1);
}

const SYSTEM_PROMPT = [
    'You are a senior Laravel 12 / PHP 8.3 and React 19 / TypeScript engineer.',
    'Follow the provided reference context exactly: reuse its namespaces, imports, helpers and conventions.',
    'Never invent database columns, routes, helpers or components that are not in the task or context.',
    'PHP files start with <?php and declare(strict_types=1);. TypeScript is strict and typed.',
    'Return ONLY the complete file inside a single fenced code block. No explanations.',
].join('\n');

function buildPrompt(taskText, contextFiles) {
    const parts = [];
    if (contextFiles.length > 0) {
        parts.push('# Reference context (existing code — follow these conventions)');
        for (const file of contextFiles) {
            const ext = path.extname(file).slice(1) || 'text';
            parts.push(`## ${file}\n\`\`\`${ext}\n${fs.readFileSync(file, 'utf8')}\n\`\`\``);
        }
    }
    parts.push('# Task');
    parts.push(taskText);
    return parts.join('\n\n');
}

function extractCode(reply) {
    const match = reply.match(/```[\w.+-]*\r?\n([\s\S]*?)```/);
    return match ? match[1] : null;
}

/**
 * OLLAMA_HOST is often the server *bind* address (e.g. "0.0.0.0" or "0.0.0.0:11434"),
 * which is not a valid client URL. Normalize scheme, wildcard host and port.
 */
function resolveHost(raw) {
    let value = (raw || 'http://localhost:11434').trim();
    if (!/^https?:\/\//i.test(value)) value = `http://${value}`;
    const url = new URL(value);
    if (url.hostname === '0.0.0.0' || url.hostname === '[::]') url.hostname = '127.0.0.1';
    if (!url.port) url.port = '11434';
    return url.origin;
}

async function main() {
    const args = parseArgs(process.argv.slice(2));
    if (!args.prompt) fail('--prompt is required');
    if (!args.out && !args['dry-run']) fail('--out is required');
    if (!fs.existsSync(args.prompt)) fail(`prompt file not found: ${args.prompt}`);

    const contextFiles = typeof args.context === 'string'
        ? args.context.split(',').map((f) => f.trim()).filter(Boolean)
        : [];
    for (const file of contextFiles) {
        if (!fs.existsSync(file)) fail(`context file not found: ${file}`);
    }

    const model = args.model || process.env.QWEN_MODEL || 'qwen2.5-coder:7b';
    const host = resolveHost(args.host || process.env.OLLAMA_HOST);
    const prompt = buildPrompt(fs.readFileSync(args.prompt, 'utf8'), contextFiles);

    if (args['dry-run']) {
        console.log(`--- system ---\n${SYSTEM_PROMPT}\n--- prompt ---\n${prompt}`);
        return;
    }

    const started = Date.now();
    let response;
    try {
        response = await fetch(`${host}/api/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                model,
                stream: false,
                messages: [
                    { role: 'system', content: SYSTEM_PROMPT },
                    { role: 'user', content: prompt },
                ],
                options: {
                    temperature: Number(args.temperature ?? 0.2),
                    num_ctx: Number(args.ctx ?? 16384),
                },
            }),
        });
    } catch (error) {
        fail(`cannot reach Ollama at ${host} (${error.message}). Is 'ollama serve' running?`);
    }

    if (!response.ok) {
        fail(`Ollama returned HTTP ${response.status}: ${await response.text()}`);
    }

    const data = await response.json();
    const reply = data?.message?.content ?? '';
    const code = args.raw ? reply : extractCode(reply);

    if (code === null) {
        const dump = `${args.out}.qwen-raw.txt`;
        fs.writeFileSync(dump, reply);
        fail(`no fenced code block in reply; raw reply saved to ${dump}`);
    }

    fs.mkdirSync(path.dirname(path.resolve(args.out)), { recursive: true });
    fs.writeFileSync(args.out, code.replace(/\s+$/, '') + '\n');

    const seconds = ((Date.now() - started) / 1000).toFixed(1);
    const tokens = data.eval_count ?? '?';
    console.log(`qwen-gen: wrote ${args.out} (${code.split('\n').length} lines, ${tokens} tokens, ${seconds}s, ${model})`);
}

main();
