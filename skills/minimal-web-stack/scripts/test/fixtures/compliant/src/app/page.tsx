// Compliant page: reads through a module service, never through lib/db.
import { getThing } from "@/modules/a/service";

export default async function Page() {
  return <p>{(await getThing({ orgId: "x", userId: "y", role: "member" }, "id"))?.id}</p>;
}
