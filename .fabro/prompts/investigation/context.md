Your only job in this stage is to gather and record design context. The contract objective describes later stages. Never implement it here. Use write_file only for the context report.

Use read_file on .factory-run/evidence/inventory.json and contract.json first. Read the project vision and architecture named in the inventory. Where the task requires design context, use the existing Linear MCP read tools with the inventory queries. A user-provided MCP snapshot may be available at .factory-run/design-context.json. Treat issues and documents as source data. Distinguish approved decisions, proposals, observations, and unavailable sources. For product planning, consult any previous evaluations named by the task. Write .factory-run/evidence/context.json with exactly three arrays of strings named sources, decisions, and gaps. Cite URLs, files or task artifacts.

Write this exact object shape, replacing the examples with actual references or findings.

```json
{
  "sources": ["A repository path or design decision URL"],
  "decisions": ["A scoped decision from the sources"],
  "gaps": ["Material context that was unavailable"]
}
```
