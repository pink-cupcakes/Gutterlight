Independently verify that the actual refactor improves the specific architecture problem in the approved plan. Read .factory-run/evidence/contract.json, plan.json, candidate.json and checks.json and compare the current changed files with the baseline described in the plan and investigation. Verify that any measured allocation, branch, duplication or responsibility change is real and necessary. Preserve public interfaces as required in the task.

Use write_file to save .factory-run/evidence/architecture_review.json. Keep all five criteria keys below and set each to pass or fail. Copy the artifact value from candidate.json. Supply concrete evidence for the measured improvement. Findings have severity (blocking or advisory), category, file, description and required_correction.

```json
{
  "artifact": "sha256:copy the exact candidate value",
  "findings": [],
  "criteria": {
    "naming": "pass",
    "placement": "pass",
    "cohesion": "pass",
    "necessity": "pass",
    "architecture_improvement": "pass"
  },
  "evidence": ["The before and after measurement and what it improves"]
}
```
