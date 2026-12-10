# Project context
Concord coordinates parallel coding agents contributing toward a common repository. Four core principles: parallel work, shared awareness, no unsolicited interruption, model independence. Prioritize demonstrable usefulness over feature parity; no novelty or superiority claim without comparative evidence. Engine before GUI. Human control, evidence provenance, recovery and constrained scopes are fundamental.

## Current architecture (as documented at 2bc0c9c)
- Python standard-library core, local SQLite, Git worktrees, Linux/POSIX trusted cooperative subprocesses; optional MCP SDK and experimental provider adapters.
- planning.py: manifest validation and reviewed fingerprint; board.py: scope reservations, tokens and events; supervisor.py: observed lifecycle and human intent; checkpoint.py: immutable bounded snapshot, buffered reports and seal/discard; workspaces.py: Git identities and path audits; contracts.py: pinned base, roster, checks and contracts.
- integration.py: quiescent histories, detached integration, trusted checks and exact-SHA review publication; inspection.py: read-only state; evidence.py: structured failures; benchmark.py: scripted evidence, not model performance.
- Git owns code/ref identity; Board owns reservations; runtime DB owns observed lifecycle. They are not a distributed atomic transaction. Worktrees are cooperative separation, not a security sandbox.
- Worker MCP exposes only get_checkpoint and publish_report; peer text never grants authority. Checkpoint completion proves command exit, not a tested commit. No live context injection or automatic takeover. Human approval precedes local review publication; product workers never push or merge.
- 2–8 workers, disjoint writable scopes, legacy fingerprints/descriptor compatibility, exact roster validation, frozen inbox capacity 8192 with 100-event pages. No second scheduler or new dependency introduced by 2.1.

## Governing records
Read root AGENTS.md, DEVELOPMENT_STATUS.md, SECURITY.md, docs/REVAMP.md, AUDIT.md, DECISIONS.md, REQUIREMENTS.md, ARCHITECTURE.md, SUPERVISION.md, AGENT_MCP.md, INTEGRATION.md, HCI.md, RESEARCH.md, ROADMAP.md, MILESTONE_2.md and tracker #45. Canonical docs and owner-approved scope take precedence over this summary. Resolve disagreement explicitly.

## Product boundaries
Engineering preview v0.1.0a2, not production-ready. Actual authenticated interoperability #11, independent human HCI/security/accessibility review #15, real comparative evaluation/license/stable release #18 remain open. Branch protection A-001 is owner-only; main observed unprotected. No paid calls, credentials, automatic takeover, hostile-worker sandbox claims, GUI or release claims without authorization and evidence. GUI direction is deferred; Apple system fonts only within license, approved fallbacks elsewhere; do not bundle proprietary fonts. HCI requires visible observed state, control, feedback, recovery and accessibility, not just polish.