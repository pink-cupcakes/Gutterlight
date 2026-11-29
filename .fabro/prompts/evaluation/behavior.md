Independently verify the actual candidate from its changed files, tests and deterministic evidence. Read .factory-run/evidence/contract.json, candidate.json, checks.json and the relevant logs. For bugfixes use both reproduction logs. For refactors compare baseline behavior and public interfaces.

Use write_file to save .factory-run/evidence/behavior_review.json. Keep the JSON keys and types below. Copy the artifact string exactly from candidate.json. Include an acceptance entry for every criterion in contract.json, with each criterion's exact text. Set pass or fail from observed evidence and include specific supporting references. Record any finding as an object with severity (blocking or advisory), category, file, description and required_correction.

```json
{
  "artifact": "sha256:copy the exact candidate value",
  "findings": [],
  "criteria": { "behavior": "pass" },
  "evidence": ["A concrete observation and its source"],
  "acceptance": [
    {
      "criterion": "Exact text copied from the contract",
      "result": "pass",
      "evidence": ["A concrete source or test result"]
    }
  ]
}
```
