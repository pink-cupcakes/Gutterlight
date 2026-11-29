Assess the current repository. Read .factory-run/evidence/contract.json, inventory.json and context.json before examining source. Distinguish code, existing test coverage, verified runtime results and unverified behavior. Cite files and symbols.

Use write_file to save .factory-run/evidence/investigation.json. Use every key below and replace the sample text with concrete observations. Lists contain only strings. Use empty lists for categories with no findings. Keep structure, entry_points, boundaries and evidence nonempty.

```json
{
  "structure": ["Describe the repository layout"],
  "entry_points": ["Name a concrete entry point"],
  "working": [],
  "incomplete": [],
  "boundaries": ["Describe an observed module boundary"],
  "risks": [],
  "design_decisions": [],
  "evidence": ["Identify a source file and the observation it supports"]
}
```
