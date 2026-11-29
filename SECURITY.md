# Security and trust boundaries

Concord 0.1.0a1 is an experimental cooperative-worker alpha, not a sandbox. Do not run hostile agents, arbitrary repositories or untrusted commands on a valuable machine. Git worktrees share Git metadata; Linux process groups do not prevent escaped descendants; a shared OS account can access files, local state and credentials. Advisory ownership checks validate committed paths, not every filesystem write. Trusted supervisors must quiesce workers and serialize administrative actions across Git and SQLite.

Use disposable repositories, minimal privileges and approved commands/check scripts. Do not disable provider sandboxes, permissions or explicit approval. Never place credentials in plans, prompts, Git, public issue text or transcripts. Provider calls are experimental and require explicit opt-in and an authorized restricted execution environment. No paid calls are authorized by this revamp. Do not treat a scope check, successful merge or agent report as security or correctness evidence. After supervisor loss, inspect preserved state and confirm process termination manually; never signal a recorded PID solely from saved state.

The baseline has known limitations and findings in docs/AUDIT.md; independent security review remains issue #15. Repository main protection is an open governance finding, not an enforced guarantee. No security conformance or production-readiness claim.

For suspected vulnerabilities, use GitHub private vulnerability reporting if enabled, or arrange a private disclosure channel with the repository owner. Do not publish exploit details, credentials, private logs or sensitive code in public issues. There is no guaranteed response SLA for this alpha.
