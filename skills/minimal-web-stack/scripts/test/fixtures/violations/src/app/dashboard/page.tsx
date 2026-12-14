// VIOLATIONS: app imports lib/db (R10); revalidate (R6); secret in NEXT_PUBLIC_ (R7).
import { db } from "@/lib/db";

export const revalidate = 60;

export default async function Dashboard() {
  await db.execute("select 1");
  return <p>{process.env.NEXT_PUBLIC_STRIPE_SECRET_KEY}</p>;
}
