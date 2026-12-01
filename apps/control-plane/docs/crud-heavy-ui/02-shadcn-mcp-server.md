Add the official/appropriate shadcn MCP integration to the development-agent tooling and configure it for this project.

The UI agents MUST use the shadcn MCP when implementing customer-facing UI to inspect available components, APIs, variants, usage patterns and relevant documentation rather than relying on memory or inventing implementations.

Establish an implementation hierarchy:

1. Use an existing Alamia shared component/pattern if one exists.
2. Otherwise use/compose an appropriate shadcn/ui component discovered through the shadcn MCP.
3. Extend/configure the shadcn component when the required behavior is a variation of an existing pattern.
4. Create a new reusable Alamia component only when the requirement cannot reasonably be satisfied by the existing system.
5. Avoid one-off UI implementations inside individual modules.

Document this hierarchy and the shadcn MCP workflow in the UI agent skills.

The objective is to make future UI implementation largely deterministic: agents should consult the Alamia UI guidelines and skills, inspect the available shadcn components through MCP, select the appropriate established pattern, implement it, and validate it against the UI checklist. They should not spend large amounts of context reinventing UI/UX decisions that have already been standardized.

Also identify whether the current coding-agent environment supports additional useful UI tooling/MCP integrations (where appropriate) and configure only those that materially improve implementation accuracy or reduce unnecessary context/reasoning.
