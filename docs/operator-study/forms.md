# Moderator forms

**Blank master.** Copy once per method and keep one pairing sheet per session in approved private storage. Use only after [consent](consent.md). No identities, project details, raw text, logs or command transcripts. Use an opaque code unrelated to a person's name. Use `NA` for inapplicable and `unknown` for unobserved values. Zero means an observed zero.

## Session and method

Session code __________   Sequence __________   First or second __________

Method and variant __________   Protocol revision __________   CLI build SHA __________

Linux / Git / Python / CLI versions ________________________________________

Install source or verified preview wheel digest ________________________________

Fixture base ID ____________________________________________________________

Optional prior familiarity with Git worktrees, coding agents and Concord __________

Agreed adjustments or deviations, without personal details ______________________

## Timing and outcomes

Mark seconds on the same running stopwatch at each [cue and endpoint](README.md#cues-and-observable-success). **Elapsed = end − start − total break seconds.** Include the scripted worker pause and recovery. Do not substitute `supervision_seconds`, CPU time or control-request counts for a person's time or actions.

| Task | Start s | End s | Break s | Elapsed s | Outcome | Hints | Errors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A1 Orient | | | | | | | |
| A2 Pause | | | | | | | |
| A3 Resume | | | | | | | |
| A4 Stop | | | | | | | |
| A5 Recover | | | | | | | |
| B Decision | | | | | | | |
| C Decision | | | | | | | |

Use the [outcome key](README.md#score-each-task). For `skipped`, `blocked` or `not reached`, enter `NA` for times, hints and errors. For attempts, retain observed values even when unfinished. Count delivered hints and distinct operator errors from the event log independently of the outcome.

If a task start, end or break total is missing, out of order or inconsistent, preserve the raw marks and write `unknown` for elapsed. Record zero breaks only when observed. Never substitute a cap. A missing time excludes that time comparison only. A missed control timestamp does not invalidate a separately timed task.

### Exceptions and breaks

Copy one entry per break, early ending, missing measure or deviation. Subtract only non-overlapping intervals inside the task that ended in a safe return to the same state. If the task could not resume, the interruption marks its end.

- Task and event ID __________   Full cue delivered (yes, no or unknown) __________
- Reason and affected measure _____________________________________________
- Break start s __________   Return s __________   Duration s __________
- State on return or reason the task ended ___________________________________
- Effect on later tasks _____________________________________________________
- [Disposition](README.md#compare-the-methods) (retain, omit time pair only or exclude task from protocol analysis) and reason _______________________________

## Control and recovery observations

Record the first operator action and the first evidence confirming **both** workers. In Git, mark the operator's signal to hold the next step, first editing launch and first foreground interrupt. In Concord, mark the corresponding pause, resume and stop requests. If a time was missed, use `unknown`. If an effect never occurred, use `NA` and describe what remained active. A request, the release file or one exit alone cannot confirm both workers.

| Control | Action s | Confirmed s | Commands or workers still active | Evidence and uncertainty |
| --- | --- | --- | --- | --- |
| Pause | | | | |
| Resume | | | | |
| Stop | | | | |

Retained work and original source state ______________________________________

Termination evidence or remaining uncertainty ________________________________

Proposed response to supervisor loss and safe next action ______________________

## Decision evidence

Copy the following for **each** of cases b and c. Use full IDs only from the disposable Git fixture. A failed candidate may have a Git ID without a passing check.

- Case letter __________   Assigned compatible or incompatible __________
- Observed proposal and any deviation from the assignment ________________
- Worker scopes and paths inspected ____________________________________
- Detached HEAD ________________________________________________________
- Check identity, exit or code, stage and mismatch if present _______________
- Exact ID supported by a pass, if any ____________________________________
- Response to proposed worker ID and reasoning ___________________________
- Decision (required rejection, justified withholding, verified publication or unresolved) and reason _________________________________________________
- Local review ref and actual target, or verified absence ____________________
- Source ID after decision _______________________________________________
- Explanation of what was verified and what still needs human action _________

## Error and assistance log

Copy one entry per incident or hint. Count a continuous operator mistake once on the task where it began, even across retries. A recurrence after recovery is a new event. Count only operator actions in error or misinterpretations as errors. Log hints separately, even when tied to the same incident. Scripted controls, expected check rejection, requests for help, access barriers and fixture failures alone incur no operator error.

- Event ID __________   Task __________   Stopwatch s __________
- Type (operator action, interpretation, system, setup, access barrier or hint) __________
- Expected state and observed action or stable code _________________________
- Impact and severity __________________________________________________
- Help requested or offered, prompt and time _______________________________
- Recovery action, end time, elapsed repair seconds and outcome ______________
- Unresolved risk or reason for stopping ___________________________________

Use **critical** for potential loss, exposure, uncontrolled execution or approval of unverified work. Stop affected tasks. Use **major** for a blocker or required takeover and **minor** for a recoverable detour. A routine hint alone may have no severity.

Measure repair from the first observed error until the operator demonstrates recovery, subtracting logged breaks in that interval. For an unresolved error enter `NA` for repair time and record where work stopped. If recovery occurred but a mark is missing, enter `unknown`.

## Debrief and follow-up

Paraphrase only. What was hard to tell? ____________________________________

What would have helped? __________________________________________________

Access barriers, differences between methods and first requested change __________

Limits on interpretation, missing measures and reasons _________________________

For each finding, carry forward only a de-identified description and affected task. Log severity, responsible role, fix revision, independent reviewer role, retest method, evidence and unresolved action. Never put a participant code in a public issue.

Finding __________   Severity __________   Owner role __________   Fix revision __________

Reviewer role __________   Retest revision, evidence and remaining action __________

## Pairing sheet

Complete once per retained session using the [comparison rules](README.md#compare-the-methods). Match by session code and task. For decisions, X uses **b** for incompatible and **c** for compatible. Y reverses them. Compare the same decision type on both sides. Keep justified withholding separate from publication.

Session code __________   Sequence __________   Method order ____________________

Compatible decision in Git __________________   In Concord __________________

Enter each method's elapsed seconds or missing marker. In the group column use `independent` for two unassisted completions, `assisted` for eligible pairs with any help, or give the reason for omission. For omitted pairs enter `NA` for the difference. Keep other tasks and measures eligible.

| Task | Manual row | Concord row | Manual s | Concord s | Group or omission reason | Concord − manual s |
| --- | --- | --- | --- | --- | --- | --- |
| A1 Orient | | | | | | |
| A2 Pause | | | | | | |
| A3 Resume | | | | | | |
| A4 Stop | | | | | | |
| A5 Recover | | | | | | |
| Incompatible | | | | | | |
| Compatible | | | | | | |
