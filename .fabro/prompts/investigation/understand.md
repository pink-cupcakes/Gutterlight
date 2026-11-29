Read .factory-run/evidence/contract.json, inventory.json and context.json. Find the smallest implementation surface and existing tests relevant to the approved objective. Cite observed behavior, integration entry points and architectural boundaries. Read the project architecture guidance when relevant.

Use write_file to save .factory-run/evidence/investigation.json. Use this exact object shape and keep every key. Each list contains strings only. Use an empty list when a category has no findings, except structure, entry_points, boundaries and evidence must each have at least one concrete item.

```json
{
  "structure": ["Describe the relevant repository layout"],
  "entry_points": ["Name the relevant entry point"],
  "working": [],
  "incomplete": [],
  "boundaries": ["Describe the relevant responsibility boundary"],
  "risks": [],
  "design_decisions": [],
  "evidence": ["Cite a repository path and the fact it supports"]
}
```
