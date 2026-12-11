# Rack It Up 2026 status

KiranaIQ is the approved solo entry for Local Business & Commerce at Rack It Up 2026. It helps small Indian retailers decide what to buy, how much to buy, and how to allocate a limited budget. The objective is a reliable, publicly deployed demo that can reach the finals.

## Deadlines and milestones

All times are IST in December 2026. Develop project code within the official window, from **11 Dec, 6 PM** to **13 Dec, 6 PM**. The first commit must be after **11 Dec, 6 PM**. [Participant guidelines](https://rackitup.karmaenterprises.tech/RackItUp-2026-Participant-Guidelines.pdf)

| Milestone | Target | Exit evidence | Status |
| --- | --- | --- | --- |
| 0. Agentic workflow setup | Before implementation | Workspace, Git, GitHub CLI, and native read-only delegation checked. Operating rules and project status documented. Repository settings proposed. | Complete and approved |
| 1. Repository setup | Before the first implementation change | Verify the empty public remote, local `main` and `origin`, and ignore rules. Verify OxCode's initial commit and push. | Complete and approved |
| 2. Direction | Before implementation | Approve KiranaIQ, its theme, demo flow, and scope. | Complete and approved |
| 3. Architecture | Before the feasibility milestone | Approve the FastAPI monolith, public synthetic demo, hosting split, and technology choices. | Complete and approved |
| 4. External dependency and deployment feasibility | Before full implementation | Verify dependencies, Supabase, Gemini, the planner, and deployment integration within the 60–90 minute time box. | Local scaffold verified. Paused for OxCode and provider access. |
| Public MVP | 12 Dec, 6 PM | Public URL opens and the approved main flow works end to end. Record the tested revision and smoke-test results. | Pending |
| Submission | Reserve 13 Dec, 2–6 PM | Final testing, presentation, demo recording, and submission. Verify links and attachments, and record the Unstop submission confirmation before 6 PM. | Pending |

## Product and architecture decisions

- P0 covers AI invoice extraction with explicit human confirmation, transactional inventory, product matching and duplicate prevention, sales forecasts, budget-constrained recommendations, and an interactive dashboard. P1 covers the what-if budget simulator, batch expiry risk, and AI explanations grounded in computed results. Multilingual support is P2.
- The approved monorepo has a Next.js, TypeScript, Tailwind, and Recharts frontend on Netlify and a FastAPI, Pydantic, SQLAlchemy, Alembic, and Supabase PostgreSQL backend on Render. Netlify proxies same-origin API calls to FastAPI. Keep browser sessions isolated and synthetic. If the proxy fails feasibility, the approved fallback is the same static export served by FastAPI on Render.
- Pandas prepares historical sales for a seven-day forecast using a simple moving average of the last 14 completed IST days. RapidFuzz ranks compatible product suggestions. Google Gen AI extracts synthetic operator invoices. OR-Tools CP-SAT chooses integer packs within the paise budget, inventory gap, and supplier availability. It maximizes projected incremental contribution, then minimizes spend and breaks remaining ties by SKU. Report exact solver status and retain proof and timing evidence.
- Approved feasibility targets are one in-flight solve, three seconds total solver time, below 400 MB peak service memory, and below four seconds warm planner p95. A local result is recorded separately from the Render service result.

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
- GitHub CLI 2.106.1 is installed outside this shell's `PATH`. The sandboxed auth check failed during DNS resolution. With network access, the read-only account lookup succeeded and `gh auth status` reported the configured account active with state `success`.
- The organizer lists the presentation template and links to it. Download and opening remain to be verified during presentation preparation.

## Repository setup

- Approved and created the public repository after an authenticated lookup returned HTTP 404 for the proposed name. GitHub reports `main` as the default and lists zero branches. The remote was initialized without starter files. [GitHub repository](https://github.com/anandu1205/rack-it-up-2026)
- Both fetch and push use `https://github.com/anandu1205/rack-it-up-2026.git` as `origin`. Before the initial push, a read-only `git ls-remote origin` confirmed zero refs.
- The local `.gitignore` excludes common credential files, private keys, and local environment files. `git check-ignore` passed for eight paths that should be ignored and five that should remain trackable. Commit only example environment files with placeholders.
- OxCode sponsor-track evidence: OxCode reported creating and pushing the initial commit `01ab4e27cf0af7449a552deb99b0f82a30591cdb` on `main` at `2026-12-11T18:35:33+05:30`, within the official hackathon window. The commit message is `Initialize Rack It Up 2026 workflow`. OxCode reported its pre-flight and credential checks passed. [Initial commit](https://github.com/anandu1205/rack-it-up-2026/commit/01ab4e27cf0af7449a552deb99b0f82a30591cdb)
- Independent verification confirmed the commit metadata and its three files (`.gitignore`, `AGENTS.md`, and `STATUS.md`). Local `main`, local `origin/main`, and GitHub `refs/heads/main` matched exactly. The working tree and index were clean before this evidence entry. Leave this update for the next reviewed OxCode handoff.

## Milestone 4 feasibility evidence

- Scope is a fixed synthetic probe, not the product. `backend/` contains a TLS-only PostgreSQL connection, explicit Alembic migration, commit/rollback probe, protected demo session, Gemini operator CLI, and Pandas/RapidFuzz/CP-SAT planner. `frontend/` contains a static Next.js probe with readiness polling and a generated same-origin Netlify rewrite. No real invoices are accepted by the probe.
- **Gate 1, local pass, Render pending.** CPython 3.13.18 is pinned for Render. Two clean Windows CPython 3.13.2 runs resolved all 55 wheels (68,366,602 bytes), downloaded in 233.69 and 312.95 seconds, and installed offline in 160.70 and 203.29 seconds. Installed `site-packages` was about 333.1 MB on disk, including test dependencies and pip. The required imports and `pip check` passed. Linux x86-64 CPython 3.13 cross-target downloads resolved 55 wheels (83,791,199 bytes) in 246.09 and 297.72 seconds. Render has yet to install or load those native wheels.
- **Gate 2, blocked on Supabase.** Alembic locates `0001_feasibility` as the migration head. The local transaction probe reports missing database configuration. Live TLS, migration execution, commit visibility, rollback, and deployed connections remain unverified. A separate runtime DB role will need explicit schema and table grants if an admin role applies the migration.
- **Gate 3, blocked on Gemini.** The operator CLI generates a 954-byte fictional invoice PDF and validates model responses separately with Pydantic. Five offline extraction tests passed. The live probe reported missing Gemini key or model configuration, so model access, quota, extraction latency, and live accuracy remain unmeasured.
- **Gate 4, local pass, Render pending.** Two Windows runs of 30 warm FastAPI TestClient requests with mocked storage measured planner p95 of 63.35–116.57 ms and solver p95 of 48.91–83.03 ms. Peak Windows process working set was 126.7–127.2 MB. All representative solves returned `OPTIMAL`. The 10-SKU fixture spent 348,800 of 350,000 paise for 105,200 paise of modeled contribution. The greedy baseline tied on spend and contribution. RapidFuzz suggested `rice-1kg` with review required. These are synthetic results measured without network or actual DB time. Render memory, latency, and the free-tier resource targets remain unverified.
- **Gate 5, local export pass, hosted checks blocked.** No Netlify or Render deployment exists for this scaffold. The current local HEAD remains `01ab4e27cf0af7449a552deb99b0f82a30591cdb`, the workflow-only initial commit. There are no deployed URLs or deployment revisions. Same-origin proxy behavior, browser cookie forwarding, hosted isolation, warm and cold latency, and deployed Supabase connectivity await the Git-linked deployment.
- Frontend: clean pnpm 11.25.0 install on Windows Node 24.22.3 linked 28 packages in 67.01 seconds. The equivalent Next.js export and redirect build steps completed in 17.40 seconds. The `pnpm build` wrapper hit a Windows sandbox symlink permission error. The local build produced a forced status-200 proxy rewrite with an illustrative origin and rejected missing or malformed production origins. No live host URL is implied by the local test.
- Independent QA reproduced 22 passing Pytest tests and checked 30 seeded four-SKU models against a separately written exhaustive oracle, including spend and SKU ties. Local ASGI checks with mocked storage passed secure cookie flags, wrong-origin and CSRF rejection, session isolation, idempotent repeat checks, no-store, and one busy solver returning 429. A frontend repeat-check mismatch was corrected and re-reviewed. The suite has a Starlette/AnyIO test-client deprecation warning.
- **OxCode handoff.** Review and stage only `.gitignore`, `STATUS.md`, `backend/`, and `frontend/`. Confirm ignored outputs and credentials are absent from the staged diff. Commit `Add KiranaIQ deployment feasibility probes`, push `main`, and return the SHA and sanitized OxCode usage evidence. Configure Render with root `backend`, Python 3.13.18, `python -m pip install --only-binary=:all: -r requirements.txt`, `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`, and readiness `/api/v1/health/ready`. Configure Netlify with base `frontend`, build `pnpm build`, publish `out`, and `KIRANAIQ_API_ORIGIN` set to the actual public Render HTTPS origin.
- Keep `DATABASE_URL`, any `MIGRATION_DATABASE_URL` or CA file, and `SESSION_SECRET` in approved runtime configuration. Set Render `FRONTEND_ORIGIN` to the exact public Netlify origin. Apply Alembic once through an authorized admin connection before readiness checks. Run `python -m app.db` from `backend/` with the runtime role to verify commit and rollback. For the synthetic operator probe, supply `GEMINI_API_KEY` and `GEMINI_MODEL` securely, then run `python -m app.ai_probe`. Provider dashboard quota is checked separately from a successful individual request.
- Resume at the pushed feasibility revision once OxCode and the provider projects are ready. Complete the live gates before seeking approval for full P0 implementation. No architecture changes are proposed from the local evidence.
