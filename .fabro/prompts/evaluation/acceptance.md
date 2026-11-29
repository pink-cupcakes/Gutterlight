Independently critique the deliverable. Read .factory-run/evidence/contract.json and candidate.json. For inspect, compare investigation.json with repository source and design context, then write assessment_review.json with criteria key assessment. For milestone, review milestone-tasks.json, archived evaluations, integrated changes and test logs, then write milestone_review.json with criteria key integration. For product, read all of proposal.json including the nested tasks array. Inspect the individual task objectives, file scopes, dependency IDs and acceptance criteria before comparing them with the approved vision and supporting evidence. Write product_review.json with criteria key product_scope.

Use write_file on the assigned file inside .factory-run/evidence/. Apply this exact JSON shape. Set pass or fail from observed evidence. Copy the exact artifact value from candidate.json and include each approved criterion verbatim once. Findings are objects with severity (blocking or advisory), category, file, description and required_correction.

```json
{
  "artifact": "sha256:copy the exact candidate value",
  "findings": [],
  "criteria": { "assessment": "pass" },
  "evidence": ["A concrete observation and its source"],
  "acceptance": [
    {
      "criterion": "Exact text from the contract",
      "result": "pass",
      "evidence": ["A concrete supporting source"]
    }
  ]
}
```
