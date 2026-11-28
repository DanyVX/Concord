# M0 — coordination core spike

This is a deliberately small executable slice of FR-02, FR-03, FR-04 and FR-09. One SQLite database represents one run. The API is trusted-supervisor-only, with immutable worker allowances, transactional reservations, release tokens and ordered reports. Workers may hold only one reservation batch at a time; release it at a safe checkpoint before acquiring another batch. No agent is connected yet.

## HCI acceptance mapping
- Conflict and scope errors include the affected scope and suggested recovery.
- Status reports observed reservations, never fabricated percentages.
- Peer reports are explicitly unverified; report types cannot grant privileges.
- Checkpoint reads have bounded pages and explicit cursors.

## Limitations
Reservations are advisory lexical paths, not filesystem locks. Linux/POSIX is the initial target. No symlink resolution, Git diff validation, task lifecycle, expiry, automatic takeover, idempotent requests, contracts, agent authentication or OS isolation yet. Case-insensitive ASCII path keys intentionally reject or conservatively collide with some valid Git paths. No real agent process is supervised. Do not expose the database or this API to untrusted workers. No external services are contacted.

## Verification
Run `python -m unittest discover -s tests -v` using Python 3.11+. CI is intended to run without provider credentials. Run the demonstration with `python -m examples.coordination_demo`. Passing this suite does not establish real-client interoperability, actual parallel coding speedup or HCI conformance.
