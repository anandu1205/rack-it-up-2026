"use client";

import { useEffect, useState } from "react";

type Session = { marker: string; csrfToken: string; checkCount: number };
type CheckResult = Pick<Session, "marker" | "checkCount">;
type Ready = { ready: boolean; revision?: string | null };
type Phase = "checking" | "ready" | "unavailable";

const API_PREFIX = "/api/v1";

async function request(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`${API_PREFIX}${path}`, {
    ...init,
    credentials: init?.credentials ?? "same-origin",
    cache: "no-store",
    headers: { Accept: "application/json", ...init?.headers },
  });
}

async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) {
    throw new Error(`API response unavailable (${response.status}).`);
  }
  return response.json() as Promise<T>;
}

export function DeploymentProbe({ revision }: { revision: string }) {
  const [attempt, setAttempt] = useState(0);
  const [phase, setPhase] = useState<Phase>("checking");
  const [readyMs, setReadyMs] = useState<number>();
  const [apiRevision, setApiRevision] = useState<string>();
  const [session, setSession] = useState<Session>();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [plan, setPlan] = useState<unknown>();

  useEffect(() => {
    const cancellation = new AbortController();
    const started = performance.now();
    const deadline = started + 90_000;

    async function probeReadiness() {
      while (!cancellation.signal.aborted && performance.now() < deadline) {
        try {
          const response = await request("/health/ready", {
            credentials: "omit",
            signal: AbortSignal.any([
              cancellation.signal,
              AbortSignal.timeout(Math.min(8_000, Math.max(1, Math.ceil(deadline - performance.now())))),
            ]),
          });
          const readiness = await readJson<Ready>(response);
          if (cancellation.signal.aborted) return;
          if (readiness.ready === true) {
            setApiRevision(readiness.revision ?? undefined);
            setReadyMs(Math.round(performance.now() - started));
            setPhase("ready");
            return;
          }
        } catch {
          // A sleeping host can return HTML, a proxy timeout, or no response.
        }

        if (cancellation.signal.aborted) return;
        const delay = Math.min(4_000, Math.max(0, deadline - performance.now()));
        await new Promise((resolve) => setTimeout(resolve, delay));
      }

      if (!cancellation.signal.aborted) setPhase("unavailable");
    }

    void probeReadiness();
    return () => cancellation.abort();
  }, [attempt]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setNotice("");
    try {
      await action();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "The API request failed.");
    } finally {
      setBusy(false);
    }
  }

  async function startSession() {
    const headers = { "Content-Type": "application/json" };
    const current = await request("/demo/session");
    const response = current.status === 401
      ? await request("/demo/session", { method: "POST", headers, body: "{}" })
      : current;
    const initial = await readJson<Session>(response);
    const forwarded = await readJson<Session>(await request("/demo/session"));
    if (initial.marker !== forwarded.marker || !forwarded.csrfToken) {
      throw new Error("The session could not be verified through the same-origin proxy.");
    }
    setSession(forwarded);
    setNotice("Session verified through the proxy.");
  }

  async function checkSession(current: Session) {
    const posted = await readJson<CheckResult>(await request("/demo/check", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": current.csrfToken },
      body: "{}",
    }));
    const updated = await readJson<Session>(await request("/demo/session"));
    if (posted.marker !== current.marker || updated.marker !== current.marker ||
        posted.checkCount !== 1 || updated.checkCount !== posted.checkCount) {
      throw new Error("The session check did not persist as expected.");
    }
    setSession(updated);
    setNotice("Protected session check passed.");
  }

  async function checkPlanner(current: Session) {
    const start = performance.now();
    const result = await readJson(await request("/purchase-plans", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": current.csrfToken },
      body: JSON.stringify({ budgetPaise: 100_000 }),
    }));
    setPlan(result);
    setNotice(`Synthetic planner round trip: ${Math.round(performance.now() - start)} ms.`);
  }

  return (
    <section aria-label="Deployment checks">
      <div role="status">
        {phase === "checking" && <p>Checking the API. A sleeping service may take about one minute to wake.</p>}
        {phase === "ready" && <p>API ready after {readyMs} ms.</p>}
        {phase === "unavailable" && <p>The API did not become ready within the startup window.</p>}
      </div>
      <dl>
        <div><dt>Frontend revision</dt><dd>{revision}</dd></div>
        <div><dt>API revision</dt><dd>{apiRevision ?? "Unverified"}</dd></div>
        {session && <div><dt>Session marker</dt><dd>{session.marker}</dd></div>}
      </dl>
      <div className="actions">
        {phase === "unavailable" && <button onClick={() => { setPhase("checking"); setAttempt(attempt + 1); }}>Retry API</button>}
        <button disabled={phase !== "ready" || busy} onClick={() => void run(startSession)}>Verify session</button>
        <button disabled={!session || busy} onClick={() => session && void run(() => checkSession(session))}>Run protected check</button>
        <button disabled={!session || busy} onClick={() => session && void run(() => checkPlanner(session))}>Run synthetic planner</button>
      </div>
      <p role="status" className="notice">{notice}</p>
      {plan !== undefined && <pre aria-label="Synthetic planner output">{JSON.stringify(plan, null, 2)}</pre>}
    </section>
  );
}
