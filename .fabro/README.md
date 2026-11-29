# Gutterlight software factory

Fabro 0.254.0 executes these graphs. The repository supplies task and evidence
schemas, project adapters, deterministic checks, and stage-specific agent
prompts. Fabro owns transitions, model sessions, interviews, and the run
record.

## Run locally

Use Fabro 0.254.0 client and server, Git, uv with Python 3.11 or later, and
Node 26 for the Gutterlight check profile. Fabro needs one configured API
model. Run from a fresh checkout containing the committed factory files.
The Local provider in 0.254 uses the invoking directory as its workspace.
Use a disposable branch in a separate clone. Remove its origin if the run
must stay local, since this Fabro release can try to publish the source
branch at submission. Review the candidate patch before applying it in a
different checkout.

```sh
factory_checkout=$(mktemp -d)
git clone --no-local "$PWD" "$factory_checkout"
git -C "$factory_checkout" remote remove origin
git -C "$factory_checkout" switch -c codex/fabro-candidate
cd "$factory_checkout"

.fabro/scripts/validate-workflows.sh
uv run --project .fabro --locked python -m unittest discover -s .fabro/tests
uv run --project .fabro --locked python .fabro/scripts/validate-contract.py .fabro/fixtures/inspect.json

config=$(uv run --project .fabro --locked python .fabro/scripts/prepare-run.py .fabro/fixtures/inspect.json)
fabro preflight "$config" --model gpt-5.4-mini
run=$(fabro run "$config" --model gpt-5.4-mini --detach)
fabro wait "$run"
fabro artifact list "$run"
fabro artifact cp "$run" /tmp/fabro-inspection
```

Use a fresh disposable checkout for each run. For a feature, supply
`feature.json` in place of `inspect.json`. Use `fabro events "$run"` for
stage results. A successful change produces
`.factory-run/evidence/candidate.patch` and `evaluation.json` as Fabro
artifacts. Inspect and product runs write only run evidence. Automatic
pull requests, run-branch pushes, metadata-branch pushes and merging are
disabled in the project policy.

## Contracts and evidence

| Workflow  | Input                                               | Accepted output                                                                                       |
| --------- | --------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Inspect   | Task                                                | Evidence-backed current-state assessment and independent critique                                     |
| Feature   | Task                                                | Scoped change set, deterministic evidence and independent reviews                                     |
| Bugfix    | Task with a reproduction suite and exact test title | Original failing and corrected passing test logs, minimal change set and reviews                      |
| Refactor  | Task with explicit scope                            | Baseline tests rerun against the candidate, public export checks and architectural improvement review |
| Asset     | Asset request wrapping a task                       | Validated asset, provenance, visual review and manifest                                               |
| Milestone | Milestone wrapping tasks and dependency IDs         | Accepted task artifacts, integrated checks, review and candidate patch                                |
| Product   | Task                                                | Reviewed milestone contract in `proposal.json`                                                        |

`prepare-run.py` validates and snapshots the contract in the native run
configuration. The first command independently validates it again before
model stages can access the workspace. Project policies also add mandatory
checks to those listed in a task. Worker tools can edit only the exact files
in the validated plan and task scope. Each investigator or reviewer can write
its assigned evidence file. Reproduction, policy, scope and review files
remain guarded by blocking Fabro hooks.

Bugfix contracts can name a pinned project suite or set
`"suite": "authored"`. For the latter, an agent writes an isolated
reproduction test before implementation. The factory verifies that the exact
case fails on the baseline and reruns the same pinned test against the
candidate. Failure to establish the original assertion is a blocked result.

Acceptance verifies the candidate fingerprint, successful required checks,
valid reviews, every approved criterion and supporting evidence. Findings
marked blocking prevent acceptance. Refactors also rerun the baseline test
sources against the candidate. Architectural import, export and branch checks
are targeted heuristics. The independent reviewer evaluates architectural
improvement and any behavior outside automated test coverage.

The contract and policy can allow at most two substantive corrections. A
feature, bugfix or refactor correction reruns all required checks and both
independent reviews. Fabro stage retries and structured-output retries are
disabled. Each stage has a timeout and visit limit. The runtime budget starts
at contract validation and uses a monotonic clock. Hooks enforce it at stage
and tool boundaries, and project subprocesses use the remaining time.
Fabro 0.254 lacks a contract-specific wall-clock timeout for an already
in-flight model request. Its node timeout bounds that request, and the
deadline still prevents over-budget acceptance.

Use isolated worker environments for untrusted repositories and changes. The
Local provider shares the host filesystem. Automated Gutterlight tests run
in a disposable copy with a reduced environment and Node filesystem
permissions. On macOS, the HTTP check uses a loopback-only network sandbox.
Apply the equivalent network restriction in other worker environments.

## Project adapters and Linear

Select the adapter with `prepare-run.py --project gutterlight` or
`--project zaun`. Gutterlight paths and checks reflect this repository.
Zaun's separate adapter records the supplied game boundaries, art direction
and Linear queries. Its commands expect the actual Zaun checkout to provide
`npm run build`, `npm test` and `npm run test:behavior`. Verify those commands
in that checkout before running production work there.

Use `--linear-mcp` with a Fabro-managed `LINEAR_MCP_TOKEN` for the existing
Linear MCP. The factory allows read calls only from the design-context
stage. If the existing connection lives in Codex, read it there and supply
a compact JSON snapshot with `--design-context path.json`. Keep source URLs
and distinguish approved decisions from proposals. The Zaun design ledger is
available at [Zaun — Design ledger](https://linear.app/chaochaoqi/document/zaun-design-ledger-bf38e9d95675).
For product planning, pass one `--previous-outcome path/to/evaluation.json`
per prior run to review.

## Existing asset generation skill

The asset graph inspects the current library and checks a suitable reuse
candidate before offering a generation interview. At that interview, use the
existing Codex `imagegen` skill for one image against
`.factory-run/evidence/generation-request.md`. Fabro and Codex have separate
tool sessions in this installation, so the interview hands off generation to
the operator. Upload one candidate and its provenance, then choose
**Uploaded candidate and provenance**. Each new interview consumes a
generation attempt.

```sh
fabro sandbox cp "$run:.factory-run/evidence/generation-request.md" /tmp/generation-request.md
fabro sandbox cp /path/to/generated.png "$run:.factory-run/evidence/raw-image"
fabro sandbox cp /path/to/provenance.json "$run:.factory-run/evidence/provenance.json"
```

The provenance object has `kind: "generated"`, `skill: "imagegen"`,
`model`, `job_id`, `prompt`, `attempt`, and the file's hex `sha256`.
Pillow checks the format, dimensions, alpha and optional sprite gutters.

After technical validation, the visual interview asks an independent
reviewer to inspect the actual `preview.png`, `preview.jpg` or
`preview.webp`. This version of Fabro exposes binary files to model tools
as text only. The reviewer uploads `visual-observations.json` into
`.factory-run/evidence/` with `artifact` copied from `candidate.json`, an
`observer` name and an `observations` array of concrete visual findings.
Choose **Uploaded visual observations**. A separate Fabro agent applies
the art-direction and usability criteria to the bound observations.
Approved processing is copy or resize. Asset outputs cannot replace
differing files already in the library.

## Milestone and product execution

Pass an approved milestone contract to `prepare-run.py`. It validates the
DAG, sorts tasks by their dependencies and assembles a static native Fabro
graph using imports. The versioned task graphs run sequentially in one
isolated worktree. Each must produce an accepted artifact before the next
starts. Accepted Git trees pin inter-task snapshots. Tasks that overlap
already accepted paths are rejected. Put changes that touch the same files
into one contract.

This version uses sequential imports for modification tasks because this
installation has no configured isolated child workspaces and automatic
fan-in for candidate changes. The compiler runs before submission, and
Fabro executes the resulting graph. Product planning publishes a schema-
compatible proposal for separate approval and submission.

## Migration

The earlier local `software-factory` package provides diff and import
checks, naming and responsibility judgments, and Codex editor hooks. Its
Facet repository rules and advisory hook protocol remain in that project.
This factory carries over the scoped diff, boundary, complexity and
independent review patterns using the Gutterlight and Zaun adapters. The
earlier factory and the existing Fabro hello example were preserved. No
legacy autonomous workflow, recurring automation or Codex hook is launched
by these graphs.

This checkout sets `software-factory.semantic=false` in its local Git
config. The existing Codex Stop hook still runs deterministic checks, with
semantic review handled by Fabro for Gutterlight workflows.

[Fabro 0.254.0 source](https://github.com/fabro-sh/fabro/tree/497aaba6f)

## Verification on Fabro 0.254.0

The seven graphs and the expanded milestone passed `validate-workflows.sh`.
Fabro warns that terminal goal gates have no retry target. Those gates
intentionally end the run after the configured corrections are used.
The factory suite passed 17 tests, Gutterlight passed 30 tests, and Prettier
reported a clean format check. Live runs used disposable Gutterlight
checkouts and a configured OpenAI model.

| Probe                 | Fabro run ID                 | Observed result                                                                                                                                                                        |
| --------------------- | ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Read-only inspection  | `01M8M4D5XBDWA9D02S5MGB9QK4` | Accepted assessment and critique. Working-tree diff was empty.                                                                                                                         |
| Feature recovery      | `01M8M4R18DMRK1FHS4JC69FYCS` | Artifact validation failed on the initial draft. One repair was followed by all eight passing checks and both reviews. The accepted patch applies cleanly and adds only the checklist. |
| Exhausted corrections | `01M8M4R14GVC1YYGE99GT3H1G2` | The same artifact defect persisted after two repairs. Fabro ended the run as failed and emitted no accepted patch.                                                                     |
| Invalid contract      | `01M8M555EDCJNZAMD2M0T42RMH` | A contract with three allowed corrections was rejected in the first command. No agent session started.                                                                                 |
| Unreproduced bugfix   | `01M8M4D68W5KCPX317DS6R3JGC` | The existing test passed on the unchanged baseline, so the result was blocked before implementation.                                                                                   |
| Milestone execution   | `01M8M4D6CTY1C0H4N9BPCH076G` | The imported feature was accepted, its candidate was collected, and integrated checks and independent review passed.                                                                   |
| Refactor              | `01M8M5GJ72VZ3JJQ8SW3TDVMQ8` | The escaping-table refactor passed the pinned baseline comparison, public-export checks and independent architecture and behavior reviews.                                             |
| Asset reuse           | `01M8M4X81SVD7JQQD3EM873SK4` | The existing Foundry Lanes image passed visual and technical review, was reused byte-for-byte, and produced a provenance manifest. Generation budget used was zero.                    |
| Product planning      | `01M8M5MWCKV1C2MN850E2NDB8F` | Accepted a read-only milestone proposal using a prior evaluation. The proposal validated as milestone input and compiled to a valid Fabro graph.                                       |

For the correction probes, the isolated check copies intentionally rejected
an initial invalid draft and, in the exhaustion case, rejected every later
attempt. Retrieve a probe with `fabro events RUN_ID` and
`fabro artifact list RUN_ID`. For example:

```sh
fabro artifact cp 01M8M4R18DMRK1FHS4JC69FYCS:.factory-run/evidence/candidate.patch /tmp/fabro-feature
```

## Review scope

Give each PR one reviewable outcome and keep its direct tests with it. Plan
for roughly 100–200 changed lines and one to three modules. For this factory,
flag changes above 500 added-plus-deleted lines or five changed files for
splitting. Changed files are the initial measurable proxy for modules.
Google's guidelines treat about 100 lines as a reasonable size and recommend
keeping each intermediate change working. A controlled decomposition study
found fewer false positives and no statistically significant increase in
detected defects. The numeric limits are working defaults for this project.
[Google's small-change guide](https://google.github.io/eng-practices/review/developer/small-cls.html),
[controlled decomposition study](https://pmc.ncbi.nlm.nih.gov/articles/PMC7924728/).

```sh
python3 .fabro/scripts/review_scope.py <immediate-pr-base> <head>
```

This advisory command reports `within_budget`, `split`, or `needs_review`
with pinned commit IDs, counts, and paths. It uses the merge base of the PR's
own target. Binary changes require direct review. Renames appear as one
changed file with both paths. Follow the
[review-scope prompt](prompts/design/review-scope.md) before editing and
compare its proposed groupings with the actual diff. Passing the size check
still requires a reviewer to judge whether the change has one coherent
outcome.
