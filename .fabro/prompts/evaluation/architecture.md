Independently review the actual candidate. Read .factory-run/evidence/contract.json, candidate.json, plan.json and checks.json, the changed files and project architecture guidance. Assess the changed artifact's names, location, cohesion and necessity. Apply the same criteria to documentation files and their contents. For refactors, add the architecture_improvement criterion and measure it against the approved plan and baseline.

Use write_file to save .factory-run/evidence/architecture_review.json. Keep the four criteria keys below, each set to pass or fail. Copy the exact artifact value from candidate.json. Identify concrete evidence for the verdict. Findings have severity (blocking or advisory), category, file, description and required_correction.

```json
{
  "artifact": "sha256:copy the exact candidate value",
  "findings": [],
  "criteria": { "naming": "pass", "placement": "pass", "cohesion": "pass", "necessity": "pass" },
  "evidence": ["A concrete observation and its source"]
}
```
