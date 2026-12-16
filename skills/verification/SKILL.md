---
name: verification
description: Choose Concord regression checks and bind CI results to the exact reviewed candidate.
---

# Testing and CI verification

## Inputs

- Exact base and head, changed paths, expected before and after behavior, and approved test scope.
- [Test entry point](../../examples/ci_tests.py), [core workflow](../../.github/workflows/ci.yml), and applicable [regression tests](../../tests).

## Procedure

1. Identify the smallest checks that prove expected behavior and failure handling. For runtime changes, preserve the existing suite and add a focused regression when called for. For a Markdown-only change, verify claims, scoped paths, links and fragments, and say why new runtime tests do not apply.
2. Record local commands, environment, actual revision and exit status when executed. Follow the gate-specific policy for unavailable environments or tests. An exception recorded for an earlier gate does not imply permission to reuse it.
3. Read the required CI jobs and raw logs. Confirm actual checkout, Python versions, pass and skip counts and installed preview outcomes. If the run uses a synthetic merge, verify both parents and compare its tree with the reviewed candidate.
4. Report any failures, reruns, exact tested revision and residual gaps. Follow the assigned scope for post-merge verification.

## Evidence and acceptance

A reviewer can reproduce the checks and attribute each pass to the recorded content. Stop on checkout drift, unexpected skips or failures, unavailable required evidence or an unapproved substitution. Scripted demos and mocks substantiate only their scoped assertions.
