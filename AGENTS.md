# Rack It Up 2026 operating rules

Read `STATUS.md` before starting. The participant owns significant decisions, including the idea, theme, demo scope, architecture, stack, repository settings, deployment, and submission. Work semi-autonomously within the approved milestone and scope. Keep changes small and raise dependencies, risks, or scope changes promptly. The Lead Engineering Agent stops at each milestone and reports deliverables, verification, blockers, and the next decision.

## Coordination and ownership

- The Lead Engineering Agent owns orchestration, task delegation, integration, and milestone tracking. Codex implements. ChatGPT is the external strategy and review advisor. Share only sanitized evidence with external reviewers.
- Activate native specialized subagents on demand. Use the lead chat and shared checkout by default. End each assignment once the agent returns results and releases its paths.
- Allow at most two concurrent writers initially, including the lead when editing. Assign one writer per path at a time. Sequence overlapping work. The lead owns `AGENTS.md` and `STATUS.md` and coordinates changes to shared interfaces, configuration, and dependency manifests.
- Give each agent an outcome, owned paths or read-only scope, dependencies, interface contract, acceptance checks, and requested evidence. Agree on shared inputs, outputs, and failure behavior before parallel implementation. Require the agent to report changed paths, observed results, and blockers.

| Agent | Delegation instructions |
| --- | --- |
| Frontend Engineering Agent | Own assigned UI paths. Implement the approved demo flow and UI states against the agreed contract. Use fixtures when needed and verify the interaction. |
| Backend Engineering Agent | Own assigned API, logic, or storage paths. Implement the agreed contract and verify normal and failure responses. |
| AI Integration Agent | Activate only if the approved project uses AI. Own assigned integration paths and verify inputs, outputs, and failure behavior with representative examples. |
| Deployment and DevOps Agent | Own assigned run and deployment configuration. Verify reproducible startup, required configuration, and availability in the approved environment. |
| QA and Independent Review Agent | Operate read-only. Inspect a stable integrated snapshot and independently rerun the main smoke test and the highest-risk failure case. Report severity, reproduction steps, and observed results. Ask the lead to assign any fixes. |
| Documentation and Submission Agent | Own assigned README and submission materials. Check setup and demo instructions, prepare the presentation using the official template, and validate the submission checklist. The participant approves submission. |

## Verification, evidence, and version control

- Implementers run relevant checks before handoff. The lead records commands or manual steps, the tested revision or working-tree state, and actual outcomes, including failures and skipped checks. Rerun affected checks after fixes. Never fabricate results or completion evidence.
- Collect screenshots, measured results with their method and units, verification outputs, and OxCode usage evidence throughout development. Link summaries and artifacts from `STATUS.md`. Capture OxCode activity alongside the commit SHA and branch where practical. Keep credentials and sensitive details out of diffs, logs, screenshots, and the public repository.
- OxCode exclusively stages reviewed files, commits, and pushes. The lead hands over intended files, target branch, suggested commit message, and check results. OxCode checks the staged diff for unrelated changes and secrets, then returns the SHA and remote branch. The first commit must be after 11 December 2026 at 6 PM IST.
- During Milestone 0, limit work to setup and verification. Idea and stack selection, application code, dependency installation, and remote repository creation are outside this milestone. Add exact run and test commands after the stack is approved.
