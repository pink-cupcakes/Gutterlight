Read .factory-run/evidence/contract.json, candidate.json, provenance.json and visual-observations.json. Fabro 0.254 supplies the digest-bound observations of the separate reviewer who inspected the actual preview. Use them with the technical image properties and the project's visual guidance. Assess visual quality, art direction and usability, including gameplay legibility, scale and sprite registration when required. Treat gaps in those observations as missing evidence.

Use write_file to save .factory-run/evidence/visual_review.json. Keep the exact JSON shape below and copy the artifact from candidate.json. Include each approved criterion verbatim once. Findings have severity (blocking or advisory), category, file, description and required_correction.

```json
{
  "artifact": "sha256:copy the exact candidate value",
  "findings": [],
  "criteria": { "visual": "pass", "art_direction": "pass", "usability": "pass" },
  "evidence": ["A concrete observation and its source"],
  "acceptance": [
    {
      "criterion": "Exact text from the contract",
      "result": "pass",
      "evidence": ["A supporting visual observation"]
    }
  ]
}
```
