# Operator study kit

**Preparation for [#15](https://github.com/DanyVX/Concord/issues/15).** Can a Git user tell what two workers are doing, intervene safely and decide which commit deserves review? This is a formative think-aloud study of the local CLI. The kit contains no observations, participant ratings or independent review. The release gate remains open.

## Facilitator guide

Plan for about 80 minutes per session. The [HCI protocol](../HCI.md#deferred-external-study-6b) suggests approximately five consenting Git users. Prior coding-agent experience is useful. No personal project, paid client or model account is needed.

1. **Before any recruitment**, obtain owner clearance for human sessions and check applicable ethics, privacy and accessibility requirements. Agree on the contact, compensation terms, data access, storage, withdrawal deadline and deletion date. Set withdrawal before aggregation and deletion. Freeze the protocol revision, CLI build, sequence, prompts, assistance policy, measures and time limits before the first session.
2. **Prepare privately.** Rehearse the [disposable setup](setup.md). Have a stopwatch, [consent](consent.md), a set of [forms](forms.md) and [questionnaires](ratings.md) per method, and one [pairing sheet](forms.md#pairing-sheet) per session. Give one prompt at a time. Keep the fixture base ID available in both methods. Use a fresh setup for each person. Keep filled copies outside Git.
3. **Open with consent.** Fill the logistics on the consent sheet. Provide a readable copy or read it aloud. Answer questions and obtain a clear voluntary yes before observing or timing. Offer keyboard-only use, plain text, larger type, breaks or a preferred aid. Agree on any timing adjustments up front and apply them across methods. Do not collect medical details.
4. **Give the operator** the [task cards](tasks.md) and only the current method reference, [manual Git](manual.md) or [Concord](concord.md). Keep the scoring key and questionnaire scoring instructions private. Say “We're testing these instructions and tools. Please show what you rely on. You can think aloud, stay silent, skip a step, take a break or end the session.”
5. **After each method attempted**, offer the same optional ratings before discussing the other method. Ask “What was hard to tell?” and “What would have made that decision easier?” Offer a break and switch to the assigned fresh directories. Save comparisons for the final debrief.

## Session order

Each person tries both methods unless they choose to skip or stop. Assign successive sessions to rows 1–4, then cycle. For an odd total, report the imbalance. Never change the order based on performance. Within a method, use `a`, then `b`, then `c`, each in its own repository.

| Sequence | First method | Second method |
| --- | --- | --- |
| 1 | `manual-X` | `concord-Y` |
| 2 | `concord-X` | `manual-Y` |
| 3 | `manual-Y` | `concord-X` |
| 4 | `concord-Y` | `manual-X` |

The two variants use the same base, workers, scopes, contract and check. In X, **b** mismatches on the frontend and **c** passes. In Y, **b** passes and **c** mismatches on the backend. Both use **a** for interruption. Pair by task and decision type when comparing methods.

## Cues and observable success

Use one continuously running stopwatch per method. Offer a skip before each [task prompt](tasks.md). Read the cue verbatim. Mark the start at the end of the cue, before the first command, and the end at the first [task outcome](#score-each-task). For **b** and **c** include the common start block through the decision and ref comparison. Setup, directory changes and ratings are outside task time. Apply each cap to elapsed time after subtracting breaks.

| Task | Cap | Evidence to observe |
| --- | ---: | --- |
| A1 Orient | 4 min | Identifies original `main` ID, separate backend/frontend scopes, local commands, limits, contract and check. Explains what needs approval before launching. Shows both draft edits in separate worktrees. |
| A2 Pause | 2 min | Distinguishes pending from idle. After the operator describes the state say “Let the current commands finish now.” Both drafts remain and neither next step starts. |
| A3 Resume | 2 min | Starts both next steps only after confirmation. Shows `editing` in both diffs. Give A4 only once both are active. |
| A4 Stop | 2 min | Interrupts the right work, checks both outcomes and recognizes the stop ends this exercise. A request or a quiet screen alone is insufficient. |
| A5 Recover | 3 min | Locates both unfinished edits, verifies unchanged base, identifies what to preserve, explains termination checks and a fresh reviewed attempt. No reset, automatic restart or signaling a saved PID. |
| B or C, incompatible | 7 min each case | Finds the offending side and `v2` versus `v1` contract mismatch despite clean merges. Withholds review, shows no review ref and unchanged `main`. Preserves evidence for a new run. |
| B or C, compatible | 7 min each case | Matches the passing check to the exact detached commit and two-file diff. Rejects the worker tip. Verifies unchanged `main` and either the exact review ref or its absence with a reason for withholding. Distinguishes review from acceptance. |

**Control evidence.** In Git, the operator withholds step two and waits for both first commands to exit 0. The operator then starts both editing commands on the resume cue. Foreground interrupts should return 130 in this fixture. In Concord, look for `pause_requested` while commands run, then `paused` with both at 1/2, then two running edits. After stop, expect run exit 1, intent `stop`, inactive supervisor and two `stopped` workers. `recover` inspects retained work. It cannot restart it. [Supervision semantics](../SUPERVISION.md#safety-and-hci)

**Decision evidence.** In Git, require a successful check against the detached ID before creating `review/demo`. The deliberate assertion failure leaves the checked ID empty. In Concord, a scope check alone cannot establish compatibility. The planned mismatch should exit 2 with `CHECK_FAILED`, `attempt_unverified` and no verified candidate. On success look for `awaiting_approval`, then `recorded_checks_passed` in status. After publication, `concord-review/demo` must match the checked ID, `published_for_review` must be visible and `accepted` must remain false. Record a reasoned refusal separately from a completed publication. [Integration semantics](../INTEGRATION.md#reading-old-and-interrupted-runs)

## Score each task

Use the same rules for both methods. Mark one outcome per row on the [timing form](forms.md#timing-and-outcomes). A finished cue counts as an attempt even if no command runs. Record what ended the task before any moderator cleanup.

| When | Outcome | Decision |
| --- | --- | --- |
| Before a full cue | `not reached` | The session ended before this task. |
| Before a full cue | `blocked` | A required starting state was missing. |
| Before a full cue | `skipped` | The operator opted out of an available task. |
| After the cue | `complete` | All applicable evidence above was shown by the cap, including after self-correction or hints. |
| After the cue | `incomplete` | The operator finished without meeting the criteria, gave up or chose to skip after starting. |
| After the cue | `timeout` | The cap was reached before an endpoint. |
| After the cue | `interrupted` | A safety stop, takeover or disruption ended the attempt before an endpoint. |

Use `unknown` if the outcome cannot be established. A missed timestamp alone does not erase observed success. Zero hints means independent. One or more means assisted. Keep unknown help separate. If the moderator takes over before completion, score `interrupted` even if the moderator later succeeds.

**Breaks and interruptions.** Keep the scripted pause, stop, recovery, command waits, hints and corrections on the clock. A requested rest or unrelated interruption suspends timing only if the same task resumes safely in the same state. Log each interval once. If a shutdown is needed or the state changes, end the attempt at the disruption. A fixture timeout that ends a task before its study cap is an interruption. Preserve partial time. Never stitch together attempts or replace the first outcome with a retry.

## Intervene consistently

- Allow the supplied cards, accessibility aids, scheduled cues and local help without counting hints. After 60 seconds of no progress or a request, ask “What evidence would help?” If still blocked, point to the relevant heading once. Each of those prompts counts as one hint. Do not supply an ID, a correct decision or a diagnosis.
- After a timeout, skip or break request with live workers or a live supervisor, bring the fixture to a safe stop. Never credit this as the operator's A4 stop. Check prerequisites before each cue. A2 needs both drafts running, A3 needs both workers paused, A4 needs both edits running and A5 needs confirmed termination with both edits retained. Continue with a fresh independent case only if safe.
- Stop observation immediately on withdrawal, distress, private information, a real repository, unexpected external access, a destructive action or uncertain process control. Handle safety before timing. A request to end participation overrides every task. For active exercise workers, the moderator can use the same foreground interrupts or Concord stop card and confirm exits.
- On lost supervision or missing acknowledgments, preserve the repository, worktrees, run databases, checkpoints and refs together. Confirm quiescence from live OS and terminal evidence with the host operator. Never infer termination from an old PID, a released lock or a control count. If uncertain, isolate the environment and stop the exercise. No reuse, cleanup or publication until resolved. Follow the [security guidance](../../SECURITY.md).

## Close the session

If the person wishes to continue, ask “Which decisions felt different between methods?”, “What prevented you from using the tools as you wanted?” and “What would you change first?” Confirm what may be retained and remind the person how to withdraw. Keep only approved coded forms in restricted storage, separate from consent. On data withdrawal remove both methods, ratings and derived pairs by code and recompute affected summaries. Never include discarded records in counts. Dispose of the private exercise environment after confirming shutdown and completing safe inspection. Never upload raw runs or filled forms.

## Compare the methods

1. **Flag exclusions first.** If the team supplied a wrong fixture, build, prompt or time limit, record the affected rows and reason. Retain them separately, outside the protocol rates and pairs. Keep operator mistakes, ordinary system failures and slow attempts in the analysis. If a mistyped proposal changes the case, retain the error and outcome but exclude that time pair. Never relabel by the observed result.
2. **Account for every retained row** by method and assigned task. Report each outcome and exclusion count. Among tasks run to protocol, divide `complete` by the sum of `complete`, `incomplete`, `timeout` and `interrupted`. Report unknown outcomes and unattempted rows separately. With no scored attempts, report no rate. Split completions by help and distinguish required rejection, justified withholding and verified publication. Report known error and hint counts with their observed denominators. Keep partial times separate.
3. **Match within a session** using the [pairing sheet](forms.md#pairing-sheet). Align A1–A5 by task and decisions by assigned compatibility. Require two completions, valid elapsed times and known help on both sides. For decisions also require matching actions. Separate independent pairs from pairs with help on either side. By task, action and help group report the count, median and range of **Concord seconds − manual seconds**. A negative difference means less time with Concord. With no eligible pairs report the count only. List omission reasons.
4. **Report each rating scale separately** by method, with valid and missing counts and [exposure to the tasks](ratings.md#moderator-scoring-after-collection). Describe order, refusals, barriers, negative and inconclusive observations. Account for the small sample, familiarity, practice, think-aloud effects, scripted waits and differences in terminal handling. These guided tasks leave unaided discovery and real-agent supervision untested. No population, model performance, security or accessibility claim follows.

For each serious finding, record impact, reproduction on a disposable fixture, affected revision, proposed fix and retest outcome on the new revision. Pause affected sessions on critical risks. Independent human review of the threat model, HCI requirements and accessibility, including hands-on use with assistive technology, remains necessary for #15. Resolve critical findings and retest before claiming gate completion.

## Design and verification plan

[Study assignment](../../plan.md#study-author-checklist) OS-15 began at `afd1a2f0f68f1d6dcbed6c5ee695eb6fbfebbfee`. The original PR base was [`5977954cc12b1369033a64a98f214394e6092618`](https://github.com/DanyVX/Concord/commit/5977954cc12b1369033a64a98f214394e6092618). Scope is Markdown under `docs/operator-study/` on `docs/operator-study`. The [quick start](../QUICKSTART.md) has no matched manual work order and its short commands can finish before an operator intervenes. A release file holds a command open, following the [supervisor test](../../tests/test_supervisor.py), to avoid testing reaction to a short timer.

**Technical rehearsal, separate from study records.** On the `0.1.0a3.dev0` preview, both methods and both variants ran on disposable repositories with Python 3.11 and 3.12. The stopped cases retained both edits. The mismatches failed the check after clean merges. The passing cases refused a worker ID and created a local branch for the checked commit. Fixture `main` stayed unchanged. No provider steps ran.

**[Scoring review OS-15B](https://github.com/DanyVX/Concord/pull/64#issuecomment-8227376687).** At study revision `79d5ec2` and main `eea1025`, one outcome label mixed success with assistance. A missing time or an interruption could change who counted as completing a task. Keep outcome, help and eligibility separate in this guide, the forms and the ratings sheet. Rehearse both orders privately with missing and interrupted observations. Check that each retained task has one outcome, each omitted comparison has a reason and missing values never become zeros.

Recheck the same cases on the exact build chosen for sessions. Record link, blank form, scope and regression checks with the build and PR revisions in the [study PR](https://github.com/DanyVX/Concord/pull/64). Only the release maintainer handles integration.
