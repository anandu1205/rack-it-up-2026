import { Workspace } from "./workspace";

export default function Home() {
  return <Workspace revision={process.env.COMMIT_REF} />;
}
