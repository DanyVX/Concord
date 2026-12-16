# Documentation governance and evidence

[Repository instructions](../AGENTS.md) and [collaboration protocol](collaboration/COLLABORATION_PROTOCOL.md) define the engineering workflow. [Governance issue #49](https://github.com/DanyVX/Concord/issues/49) holds the scope and owner decisions. This page is the entry point for those records.

## Owner directives

| Directive | Governing record |
| --- | --- |
| Cover the material requirements, design decisions, implementation, verification, risks, limits, dependencies, operations and continuation record. Assign an owner and a measurable closure condition to evidence gaps. | [Documentation standard](https://github.com/DanyVX/Concord/issues/49#issuecomment-7587016100) |
| Build a project skills registry and reusable procedures after G0. Reuse the existing repository authority and audit overlapping instructions. | [Skills scope](https://github.com/DanyVX/Concord/issues/49#issuecomment-7586939783) |
| Retain the G0 documentation, acknowledge the procedural deviation, use the G0-only CI substitution and require independent author separation. Start G1 once G0 is formally accepted. | [G0 owner directive](https://github.com/DanyVX/Concord/issues/49#issuecomment-7587616049), [Observer verdict](https://github.com/DanyVX/Concord/pull/48#issuecomment-7765197214), [reconciliation](https://github.com/DanyVX/Concord/issues/49#issuecomment-7765211329) |

## Document control

- Keep a single canonical source for a policy or claim. Link to it from the [index](INDEX.md) and any snapshots rather than copying live status.
- Use an issue or a review comment for current scope, verdicts, and blockers. Record the repository, date, base and candidate SHAs, tree when material, CI run IDs, author/reviewer role, and applicable limitations. Use a commit or tree link for immutable content. Issue and PR comments are editable.
- Mark dated snapshots as historical. Keep earlier PRs, superseded designs, test counts and decision IDs intact. Link the later record that governs future work.
- For each claimed change, identify who maintains the document, where the implementation and evidence are, and what would close a remaining gap. For prose, check scoped paths, source claims, internal links and fragments, and applicability of CI. Record any external link or artifact left unchecked.
- A change to a candidate SHA requires a fresh review binding. Only an authorized maintainer merges. The project worker’s local review branch, a check pass, a merge, and owner acceptance each describe a different event.

## Evidence labels

| Label | Meaning |
| --- | --- |
| Observed | Directly inspected source or metadata, or a result obtained in the stated environment. Record the inspected SHA, command or record and date. |
| Recorded | A claim reported by a named earlier record that the current author has not reproduced. |
| Inferred | A conclusion drawn from listed observations, with any assumptions stated. |
| Proposed | Future design, guidance or research protocol. Cite the proposed scope and the decision needed to act. |
| Blocked | A required review, resource, decision or check is missing. Assign a responsible role and a closure criterion. |
| Accepted | The applicable exact-revision gate has been formally reconciled in the governing record. |

Use the [A–R coverage audit](DOCUMENTATION_COVERAGE.md) to locate documentation gaps. The audit classifies documentation and evidence. It carries no separate product, human-validation or release verdict.
