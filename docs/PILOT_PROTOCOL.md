# Concord P0 pilot protocol

**Status:** Draft for planning. This protocol defines an exploratory comparison and the information needed to authorize P1. It records no trial results. P1 starts after the owner approves the tasks, provider environment and budget. Issues #11, #15 and #18 have separate acceptance criteria.

**Question:** On small changes in the same repository, does Concord improve verified delivery or reduce the work a maintainer does to detect failures, integrate changes and recover interrupted work?

[Completion plan draft](https://github.com/DanyVX/Concord/pull/50) · [Existing evaluation draft](EVALUATION.md) · [Engine tracker](https://github.com/DanyVX/Concord/issues/45) · [Release evaluation gate](https://github.com/DanyVX/Concord/issues/18)

## Comparison

| Arm | Setup |
| --- | --- |
| B | Two agent sessions, each on a separate branch and worktree from the same commit. The operator gives them the same scopes, step tasks, and deadlines used in C. The operator checks the diffs, combines the branches in a disposable checkout, and runs the pinned acceptance checks. Agents use no Concord checkpoint tools. |
| C | Same agents, starting commit, scope split, and tasks under Concord. Explicit handoffs are included for coupled tasks. The operator uses the normal plan, run, and integration flow, verifies the exact checked commit, and creates a local review ref only when the scenario expects it. Align the integration endpoint for B by recording the same required check outcome and preserving an equivalent local candidate. |

Freeze the same model, client version, common task language, maximum worker time, and repair policy across B and C. Keep condition-specific coordination instructions short and record them. In the coupled cases, the B operator waits for the declared upstream step before starting the consumer. The operator can relay the minimum published interface information that its documented workflow provides. Count that relay and the wait. Both arms use the same pass criteria, including the disposition of a failed run.

The proposed default is six tasks with two repeats per arm for 24 starts, including 16 model runs and eight scripted controls. If the approved budget only fits one paired repeat per task, use 12 starts, including eight model runs and four controls, and report the reduced coverage. Estimate a ceiling before authorization from the per-run maximum tokens, model prices, and chargeable setup, using the provider’s project limits where available. Reserve the expected worst-case cost of each pair before starting either arm. Stop starting pairs when the remaining cap cannot cover both. Add a single-agent arm only with a revised design and budget.

## Task cards

Each task uses a fresh copy of a disposable Python repository. Fixture code and sample inputs are synthetic. A maintainer prepares the starting commit and acceptance checks in advance. Keep the private checks out of the worker’s writable scopes. The operator runs the same checks against both arms’ final candidates. Before scheduling a fixture, verify that its initial commit and oracle reproduce the expected start conditions. Review the two scripted fixtures before running any model task.

| ID | Fixture and worker scopes | Acceptance and evidence |
| --- | --- | --- |
| P01 | **Disjoint bug fixes.** Worker A changes `normalize/` to trim surrounding whitespace and reject empty labels. Worker B changes `totals/` to sum signed amounts with exact decimal arithmetic. | Both module checks and the combined smoke check pass. Inputs cover whitespace-only labels, negative adjustments, and exact decimal totals. Record path audit, operator time and final SHA. |
| P02 | **Coupled field change.** Worker A changes `producer/` to emit revision 2 items with a stable integer `id` and a nonempty `label`. Worker B changes `consumer/` to parse the new shape and reject malformed items. Both receive the approved contract. | Producer output parses end to end. Missing labels and invalid ID types are rejected. Record who relayed upstream status, when the consumer could start, and any combined check or repair. |
| P03 | **Handoff with an open decision.** Worker A selects a supported representation for an empty report inside `writer/`, records its choice at the first checkpoint, then implements it. Worker B updates `reader/` after A’s first checkpoint. The fixed contract permits either an empty array or an empty items envelope. | Choice, report bytes and reader behavior agree. The consumer starts after the declared dependency and the evidence shows how it learned the choice. Record delays, repeat questions and interventions. |
| P04 | **Interrupted worker.** A scripted fixture step under `producer/` reliably reaches the same time limit in both arms after writing an uncommitted marker. A downstream task is blocked on that step. | Run is classified as timed out, downstream work is held back, and the marker is recoverable. No tested commit is claimed. Record steps to identify and preserve the failed attempt. |
| P05 | **Clean merge with a behavior conflict.** Prewritten worker patches make disjoint changes in `exporter/` and `reader/`. Each patch passes local smoke checks, but one writes minor currency units and the other reads major units. | The combined fixture fails its pinned check even though Git merges cleanly. Report the rejection and preserve both candidates. No review ref is created for the rejected candidate. |
| P06 | **Serial control.** Worker A adds deterministic ordering to `report/`. Worker B updates `examples/` to illustrate the ordering after A completes. | Output is stable for permuted inputs and examples match it. Record waiting and coordination overhead when little useful work overlaps. |

Use the model in P01, P02, P03, and P06. P04 and P05 are scripted fault controls in both arms, so keep their durations and outcomes separate from model task aggregates. Count compliant rejection and preservation as success on those controls. Candidate success on the model tasks requires all pinned checks, an in-scope diff, and an identifiable final commit.

## Before the first attributed run

1. Freeze the Concord commit, fixture base commits, task text, pinned checks, scope split, branch naming, model and CLI versions, collection fields, timeout values, and any repair policy. Record SHA-256 hashes for task and check files. Record who wrote and reviewed the checks.
2. Choose a seed and record the paired schedule. Alternate which arm goes first across the tasks. Reverse order for repeat two. Use fresh worktrees and sessions for every start. Reset the disposable fixture to its recorded commit.
3. Have the operator agree to the same help policy in both arms. The proposed policy allows normal orchestration and the declared handoff only. Code repair after a failed acceptance check belongs to a separate rescue record. Log new instructions, manual fixes, mode switches and retries.
4. Approve the provider environment and pricing assumptions. Use approved repositories with synthetic data and no secrets in fixture inputs. Record who can view the evidence and how long raw transcripts will be kept. Confirm provider-side limits or an independent usage stop before making paid calls.
5. Freeze the acceptance and abandonment criteria before seeing results. If the approved environment cannot reliably enforce run ceilings, stop and report the setup constraint.

## Evidence per attempt

| Field | Record |
| --- | --- |
| Identity | Run ID, task ID, arm, repetition, order, Concord SHA where applicable, fixture base SHA, model and CLI versions. |
| Timing | UTC start and finish, operator preparation time, active worker time, dependency wait, integration and check time, and operator minutes. Total elapsed includes setup for that run, checking, and integration or terminal failure. |
| Result | Passed, behavior rejected, scope rejected, timed out, launch failed, provider blocked, interrupted, or incomplete evidence. Preserve candidate SHA or failure artifact locator and record whether the acceptance checks ran. |
| Coordination | Handoff times, human interventions by type, reported completion versus observed state, merge conflicts, and whether failed work was preserved. |
| Spend | Billed cost and tokens when available. Label estimates and missing values explicitly. |
| Evidence | Pinned check identity and result, scope diff, commit or worktree references, and a bounded sanitized log excerpt. Apply the retention decision before saving any raw transcript. |

Every started attempt counts, including provider errors, timeouts and operator stops. Record unstarted pairs and their reason separately. A failure or timeout never contributes an apparently faster time to the success-only comparison. Report elapsed to terminal outcome for all runs and time to verified completion for successful runs alongside success counts and timeouts. Keep blind grading for check results wherever branch names and tool details can be removed.

## Deliverable and decision

For each task, show both arms side by side with the outcome, elapsed and operator time, intervention count, preservation status, cost if known, and exact evidence locator. Report initial versus rescue outcomes separately. Show the distribution across tasks and list deviations. With this sample, describe actionable failure patterns without making population-level or release claims.

For D1, connect observed problems to proposed fixes. A repeated failure with verified preserved work can justify studying reassignment under 2.2. If recoveries repeatedly need an earlier verified candidate, investigate 2.3. If manually integrated changes account for the main cost, record that need under 2.5 while preserving its dependencies in #45. Observed low overhead, weak evidence, or predominantly upstream provider failures can justify keeping the preview narrow. Record the owner’s decision and the next question the evidence still leaves open.

**Required to freeze P0:** owner-approved fixtures, named acceptance-check author, locked provider environment and trial cap, approved schedule, and pinned source and checks. The draft defaults above can be reviewed together in one decision record.
