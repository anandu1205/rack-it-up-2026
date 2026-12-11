import { DeploymentProbe } from "./probe";

export default function Home() {
  return (
    <main>
      <header>
        <p className="brand">KiranaIQ</p>
        <h1>Deployment feasibility</h1>
        <p>Run connectivity, session, and planner checks using synthetic data.</p>
      </header>
      <DeploymentProbe revision={process.env.COMMIT_REF ?? "Local build"} />
    </main>
  );
}
