# HCI and human-AI interaction — release requirements

HCI is a product requirement, not a visual styling exercise. These are proposed acceptance criteria, not achieved conformance.

## User journey
Select repository -> define objective -> assign scopes -> review plan and permissions -> run -> monitor/intervene -> inspect results -> accept/reject.

## Nielsen heuristic traceability
| Heuristic | Required behavior / acceptance check |
|---|---|
| Visibility | Show observed state, last update and stale/unknown status; no invented percentages. |
| Real-world match | Familiar Git/task terminology; define unfamiliar terms. |
| Control and freedom | Pause at checkpoint, emergency stop, reject and recover; explain limits. |
| Consistency | Stable command names, labels and state vocabulary. |
| Error prevention | Validate scopes, dependencies and configuration before dispatch. |
| Recognition | Show current task, ownership and contract without relying on memory. |
| Flexibility | Guided examples and concise expert commands; structured output. |
| Minimalism | Actionable summary first, detailed logs on request. |
| Recovery | Errors state what happened, impact, preserved work and next action. |
| Help | Contextual help and tested onboarding instructions. |

## Human-AI requirements
State capabilities and limitations; distinguish reported from verified status; keep updates relevant and checkpoint-based; allow dismissal/correction; explain decisions with evidence; retain relevant history; preview consequences; expose global budgets and permission settings. Assess all 18 Microsoft guidelines for applicability; adaptive learning is deferred.

## Additional design principles
Review Shneiderman's eight golden rules, Norman's signifiers and feedback, Gestalt grouping, Hick's law and Fitts's law. Avoid unnecessary choices and misleading controls. Normal pause must show requested vs actually paused. Emergency stop may interrupt work; preserve recoverable artifacts and explain consequences.

## Accessibility
CLI: non-color status labels, plain text, consistent help, no mandatory interactive prompts for automation.
Future web UI: target WCAG 2.2 AA; keyboard navigation, accessible names, visible focus, contrast, target size, reduced motion and manual assistive-technology testing. No conformance claim without an audit.

## Evaluation
Recruit approximately five consenting Git users for formative think-aloud testing; record completion, errors, recovery, workload and qualitative feedback. Test onboarding, blocker diagnosis, pause/stop, recovery and verified-result interpretation. Use SUS and NASA-TLX where appropriate; do not generalize from a small sample. Fix critical issues and retest.

## Sources
- https://www.nngroup.com/articles/ten-usability-heuristics/
- https://www.cs.umd.edu/users/ben/goldenrules.html
- https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/
- https://www.w3.org/TR/WCAG22/

## Phase 6A author-side review (not user-study evidence)

The current supported interface is a plain-text/JSON CLI, not a graphical dashboard. The demo command prepares a new disposable repository without executing workers. The plan view displays the committed base, scopes, contract versions and hashes, check hashes, timeouts, provider use and approval fingerprint. The run command can require that exact fingerprint. Status displays the observed worker state, checkpoint count, timestamp, contract and recorded integration evidence, with a next action. Activity defaults to event metadata; optional details are escaped JSON and explicitly unverified. No percentage, autonomous merge or false acceptance label is displayed.

| Nielsen principle | Implementation and review |
|---|---|
| Visibility | Observed time, last state change, active supervisor, checkpoint counts, candidate SHA and publication state. Not a heartbeat or progress estimate. |
| Match | Familiar repository, worktree, branch, commit and check terminology; onboarding explains scope checks vs acceptance. |
| Control | Separate plan/run/integrate/publish; pause, resume, emergency stop, recover; exact SHA approval and no automatic destructive cleanup. |
| Consistency | Stable command vocabulary, JSON and plain text, UTC times, same recovery actions. |
| Prevention | Input and real repository validation, immutable pins, duplicate worker ID rejection, optional exact-plan fingerprint, separate execution consent. |
| Recognition | Status exposes scope, workspace, pinned contract, and next action; no need to remember the state machine. |
| Flexibility | Guided demo and terse expert commands, JSON for automation. |
| Minimalism | Activity details opt-in; default status summarizes evidence and next action. |
| Recovery | Specific errors, retained work, no stale PID signaling, no silent retry. |
| Help | Help per command, walkthrough and deliberate failure exercise. |

### Microsoft human-AI interaction guidelines: applicability

1. Capabilities clear: demo is scripted; real providers experimental.
2. Limitations clear: scope checking is not correctness, no live interoperability or sandbox claim.
3. Timing: checkpoint-only updates; explicit polling by the human.
4. Context: show assigned scopes, base and current state.
5. Social norms: neutral feedback, no anthropomorphic confidence claims.
6. Bias: no model/user demographic inference; no fairness claim from this CLI.
7. Invocation: named commands and help.
8. Dismissal: pause/stop with explicit semantics.
9. Correction: review and revise the plan; no in-place automatic takeover.
10. Scope service when uncertain: failed or unverified evidence blocks publication.
11. Explain why: error codes, pin and commit identities, event evidence.
12. Remember recent interactions: retained run records and paginated events.
13. Learn from user behavior: not applicable; no adaptive profiling.
14. Update cautiously: explicit plan versions and fingerprints; no adaptive changes.
15. Granular feedback: reports and individual checks; no model learning from user ratings.
16. Consequences: execution/charge/check/publication approvals; stop may interrupt writes.
17. Global controls: pause/resume/stop, timeouts, explicit provider opt-in; no spending-cap guarantee.
18. Notify changes: observable state transitions and versioned release notes; no unsolicited notifications.

Shneiderman's rules map to consistent labels, non-color/JSON output, informative state feedback, explicit closure, error prevention, reversible pause, human publication control, and reduced memory load via status. Norman signifiers are command names and help; feedback is the observed state and next action. Grouping, Fitts and Hick are relevant to a future visual interface, not evidence of web accessibility here. The text interface is keyboard-operable by design but screen-reader and human task performance remain untested. WCAG 2.2 AA is a future web target, not a claim about this CLI.

### Deferred external study (6B)
Recruit consenting Git users, compare manual two-worktree supervision with Concord on counterbalanced tasks, include onboarding, diagnosis, pause/stop/recover and exact-SHA review. Record completion, errors, time, perceived workload, SUS and qualitative feedback without collecting credentials or identifiable code. Independent reviewers should check the threat model, accessibility and HCI traceability. Fix critical findings and retest. No participant data or ratings have been fabricated.

## Sector 07 — diagnostic feedback
Worker failures retain stable codes and now have a plain-language reason and next action in text and JSON. Integration records the failed stage and pinned check identity without raw output; status labels it attempt_unverified and never implies acceptance. Missing or malformed evidence is not a pass. A create-only record preserves the first failure. Nielsen visibility/error recovery, Shneiderman feedback/closure, Norman feedback and Microsoft explanation/uncertainty apply. No GUI or color dependency. Raw provider/check output remains discarded by design; this reduces disclosure risk but limits deep debugging. Formal accessibility and human evaluation remain #15.

## Sector 10 — browser onboarding
The fixed-case Actions walkthrough reduces setup and gives a text summary plus bounded JSON evidence for both success and expected rejection. Explicit provider-call count, unchanged fixture main, review-only publication and absence of human acceptance avoid misleading success claims. Approvals are scripted only for generated examples. This is not a human usability study or an accessibility audit of GitHub's interface.
