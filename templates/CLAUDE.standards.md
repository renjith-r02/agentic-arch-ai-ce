# Organisation standards (pulled from AAE through MCP)

The coding, security, architecture and testing standards of the organisation are managed in **AAE (Agentic Architecture Evolution)** and reach you through its **`aae` MCP server**.
Do not rely on memory or on copies of the rules: pull the **published** version with the tools below every time you write or review code.

If the `aae` tools are not available (check with `/mcp`), register the server once for your user, then restart Claude:

```bash
claude mcp add --scope user aae -- uv --directory /Users/renjithramachandran/PycharmProjects/AgenticArchEval/aae-mcp run aae-mcp
```

(AAE needs its PostgreSQL, Qdrant and FalkorDB containers running.)

## Which standards apply

Standards have a category (`coding`, `security`, `architecture`, `testing`) and may be set **per technology**. Their ids follow the pattern:

| Standard | Id |
|---|---|
| General (security, architecture, testing) | `security`, `architecture`, `testing` |
| Per technology, any category | `coding-python`, `security-python`, `testing-react`, `architecture-spring-boot` … |

Coding standards exist per technology only. For the work at hand, apply **the standards of every technology you touch, plus the general ones**; where both say something about the same thing,
the technology-specific rule is the more precise one.

## How to pull them

1. `list_standards()` (optionally `category="security"`): ids, technology, latest published version, rule count. Pick the ids that apply (technology of the code you change + the general ones).
2. `get_standard(standard_id=...)` for each: the rules of the **latest published** version, each with a level.
   Drafts are never returned; do not ask for them.
3. When the work is a requirement of an AAE project, `get_requirement_context(project_id=..., requirement_id=...)` already carries the applicable standards (those of the repositories' stacks
   and of the stacks the architect chose, plus the general ones) in its implementation brief: use that instead of picking ids yourself.

## How to use the rules

- **Required**: must hold. If the task cannot satisfy one, stop and say so rather than breaking it quietly.
- **Recommended**: follow unless there is a reason not to; mention the deviation in your summary.
- **Optional**: use judgement.
- Before you say the work is done, check it against the Required rules of each standard you pulled and list any you could not meet.
- If a standard looks wrong, missing or contradictory, say so. **Do not change standards yourself.**

## Never, unless the user explicitly asks in this conversation

`create_standard`, `import_standard_rules`, `import_standard_rules_grouped`, `delete_standard_rules`: they change the organisation's standards (they only touch drafts, but a person must review and publish them).
