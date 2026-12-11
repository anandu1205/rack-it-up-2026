# Rack It Up 2026 status

Solo entry for an online 48-hour hackathon. The objective is to maximize the chance of winning or reaching the finals. The idea, theme, demo scope, architecture, and stack await approval.

## Deadlines and milestones

All times are IST in December 2026. Develop project code within the official window, from **11 Dec, 6 PM** to **13 Dec, 6 PM**. The first commit must be after **11 Dec, 6 PM**. [Participant guidelines](https://rackitup.karmaenterprises.tech/RackItUp-2026-Participant-Guidelines.pdf)

| Milestone | Target | Exit evidence | Status |
| --- | --- | --- | --- |
| 0. Agentic workflow setup | Before implementation | Workspace, Git, GitHub CLI, and native read-only delegation checked. Operating rules and project status documented. Repository settings proposed. | Approved |
| 1. Repository setup | Before first commit | Verify the empty public remote, local `main` and `origin`, and ignore rules. Prepare the OxCode handoff. | Setup verified. OxCode handoff pending participant approval. |
| Direction | Before implementation | Participant approves one problem, theme, demo flow, architecture, and stack. Record measurable checks for the core flow. | Pending |
| 2. Public MVP | 12 Dec, 6 PM | Public URL opens and the approved main flow works end to end. Record the tested revision and smoke-test results. | Pending |
| 3. Submission | Reserve 13 Dec, 2–6 PM | Final testing, presentation, demo recording, and submission. Verify links and attachments, and record the Unstop submission confirmation before 6 PM. | Pending |

If shortlisted, the top 10 per theme are announced **16 Dec at 10 AM** and refined entries are due **17 Dec at 10 PM**. Finalists are announced **18 Dec at 8 PM**. Demo Day is **20 Dec**. [Participant guidelines](https://rackitup.karmaenterprises.tech/RackItUp-2026-Participant-Guidelines.pdf)

## Judging criteria

The official sources agree on the criteria and their order of importance. They publish different exact weights for the demo and presentation. Confirm the applicable weights from the organizer's latest announcement when available.

| Criterion | Event site and Unstop | Participant guidelines |
| --- | ---: | ---: |
| Working, deployed demo | 30% | 31.25% |
| Impact | 25% | 25% |
| Technical depth | 25% | 25% |
| Presentation | 20% | 18.75% |

[Event site](https://rackitup.karmaenterprises.tech/) · [Unstop listing](https://api.unstop.com/hackathons/rack-it-up-2026-48-hour-online-hackathon-by-rackem-karma-enterprises-1777639) · [Participant guidelines](https://rackitup.karmaenterprises.tech/RackItUp-2026-Participant-Guidelines.pdf)

## Submission checklist

Submit on Unstop by **13 Dec, 6 PM IST**. The organizer requires a live deployment and a public code repository. [Participant guidelines](https://rackitup.karmaenterprises.tech/RackItUp-2026-Participant-Guidelines.pdf)

- [ ] Project name and theme.
- [ ] Working public deployment URL. Keep it live through Demo Day on 20 Dec.
- [ ] Public repository URL and README covering what it does, who it serves, the stack, and how to run it.
- [ ] Demo video showing the main flow, at most three minutes.
- [ ] Presentation in PPT or PDF, at most ten slides, made using the [official Rack It Up 2026 template](https://rackitup.karmaenterprises.tech/RackItUp-2026-PPT-Template.pptx). The guide also identifies the Unstop round attachment as a source.
- [ ] Unstop submission confirmation.

The Best Build with OxCode track requires commits made with the OxCode agent. Capture usage evidence as work happens. [Participant guidelines](https://rackitup.karmaenterprises.tech/RackItUp-2026-Participant-Guidelines.pdf)

## Decisions and evidence

- Approved on 11 Dec: on-demand native delegation, up to two writers including the lead, explicit path ownership and interface contracts, read-only independent review, and OxCode-only commits and pushes. See `AGENTS.md` for the delegation briefs.
- Approved on 11 Dec: public MVP by 12 Dec at 6 PM, final four-hour submission block, official presentation template, and continuous evidence capture. For each completed task, record the screenshot or artifact link when applicable, metric and method, check and outcome, tested revision, and relevant OxCode activity. The lead maintains this log.
- Milestone 0 verification: the checkout initially contained only `.git`. Git 2.49.0.windows.1 reported an unborn `master`; `HEAD` had no commit and `git remote` returned no names. A native QA subagent independently reproduced all three results read-only.
- GitHub CLI 2.106.1 is installed outside this shell's `PATH`. The sandboxed auth check failed during DNS resolution. With network access, the read-only account lookup succeeded and `gh auth status` reported the configured account active with state `success`. Git transport and OxCode checkout access and push credentials remain unverified.
- The organizer lists the presentation template and links to it. Download and opening remain to be verified during presentation preparation.

## Repository setup

- Approved and created the public repository after an authenticated lookup returned HTTP 404 for the proposed name. GitHub reports `main` as the default and lists zero branches. The remote was initialized without starter files. [GitHub repository](https://github.com/anandu1205/rack-it-up-2026)
- The local branch is unborn `main`. Both fetch and push use `https://github.com/anandu1205/rack-it-up-2026.git` as `origin`. A read-only `git ls-remote origin` succeeded with zero refs. The only working-tree changes are the untracked `.gitignore`, `AGENTS.md`, and `STATUS.md`. The index is empty.
- The local `.gitignore` excludes common credential files, private keys, and local environment files. `git check-ignore` passed for eight paths that should be ignored and five that should remain trackable. Commit only example environment files with placeholders.
- Next gate: participant approval for the OxCode handoff. OxCode should verify access, review and stage the three setup files, make the first commit within the official window, and push `main` to `origin`. Record its commit SHA, branch, and sanitized usage evidence here afterward. OxCode access and push credentials are pending verification.
