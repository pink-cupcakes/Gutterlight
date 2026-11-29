Your stage proposes one milestone. Read .factory-run/evidence/contract.json, context.json, investigation.json and deficiencies.json. Select a small milestone supported by the approved product vision. Identify its concrete outcomes, likely task dependencies and the observable integrated result. This stage plans; it does not modify the project.

Use write_file on .factory-run/evidence/milestone-plan.json. Use this exact JSON shape, replacing the example values with evidence-based statements.

```json
{
  "objective": "What the milestone delivers",
  "rationale": "Why this is the next priority and what evidence supports it",
  "integration": "How the integrated behavior will be verified",
  "candidate_tasks": ["A concrete deliverable and its dependencies"]
}
```
