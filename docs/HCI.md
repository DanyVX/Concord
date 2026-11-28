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
