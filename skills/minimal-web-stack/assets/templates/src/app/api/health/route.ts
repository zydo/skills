import { checkDatabase } from "@/lib/health";

// R8: deployment gate. Never cache the health response.
export const dynamic = "force-dynamic";

export async function GET(): Promise<Response> {
  const ok = await checkDatabase(1000); // SELECT 1, 1-second timeout (R8)
  return Response.json({ ok }, { status: ok ? 200 : 500 });
}
