Plan one reviewable concept before editing. Name the outcome in one sentence
and explain how each planned file contributes to it. Keep the behavior and
its direct tests together. A prerequisite deserves its own PR when a
reviewer can verify it independently and the project keeps working after it.

If the task has several outcomes, propose one PR per outcome. For each
proposal record its outcome, paths or hunks, prerequisite PRs, and a
verification command. Keep mutually dependent edits together unless there
is a verified intermediate state. Assign every changed path or hunk and
identify any changes you cannot confidently assign.

Review the actual diff against the plan. Use the factory's size report for
counts. Flag unrelated changes and explain where they should move. Ask for
a human decision when ownership or the proposed boundary is unclear.

Return a JSON object with `decision` set to `keep`, `split`, or
`needs_review`, a short `reason`, and `groups` and `unassigned` arrays.
For each group provide `outcome`, `paths_or_hunks`, `depends_on`, and
`verification`. Base the judgment on the planned or actual changes,
and use `unassigned` for changes that need a person's judgment.
