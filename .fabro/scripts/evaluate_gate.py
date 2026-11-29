"""Apply acceptance policy to independently produced and revision-bound evidence."""
from common import Rejected, policy, validate


def review_errors(review, artifact, criteria, acceptance=()):
    validate("review", review)
    errors = []
    if review["artifact"] != artifact:
        errors.append("Review references a different artifact")
    for criterion in criteria:
        if review["criteria"].get(criterion) != "pass":
            errors.append(f"Mandatory review criterion did not pass: {criterion}")
    errors += [item["description"] for item in review["findings"] if item["severity"] == "blocking"]
    if acceptance:
        results = review.get("acceptance", [])
        recorded = {item["criterion"]: item for item in results}
        if len(recorded) != len(results) or set(recorded) != set(acceptance):
            errors.append("Review must include evidence for each approved criterion exactly once")
        for criterion in acceptance:
            if recorded.get(criterion, {}).get("result") != "pass":
                errors.append(f"Approved criterion did not pass: {criterion}")
    return errors


def required_checks(task):
    mandatory = policy("execution")["mandatory_checks"][task["workflow"]]
    return list(dict.fromkeys([*mandatory, *task["required_checks"]]))


def evaluate(task, artifact, checks, reviews):
    if checks["artifact"] != artifact:
        raise Rejected("Deterministic checks reference a different artifact")
    results = checks["checks"]
    for name in required_checks(task):
        result = results.get(name, {})
        if result.get("status") != "pass" or not result.get("evidence"):
            raise Rejected(f"Required check missing passing evidence: {name}")
    criteria_stage = {
        "inspect": "assessment_review",
        "feature": "behavior_review",
        "bugfix": "behavior_review",
        "refactor": "behavior_review",
        "asset": "visual_review",
        "milestone": "milestone_review",
        "product": "product_review",
    }[task["workflow"]]
    for name, criteria in policy("acceptance")[task["workflow"]].items():
        if name not in reviews:
            raise Rejected(f"Missing independent review: {name}")
        errors = review_errors(reviews[name], artifact, criteria,
                               task["acceptance_criteria"] if name == criteria_stage else ())
        if errors:
            raise Rejected("; ".join(errors))
