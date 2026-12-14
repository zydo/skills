// VIOLATIONS: edge runtime (R6) and use cache (R6).
export const runtime = "edge";

export async function GET() {
  "use cache";
  return Response.json({ ok: true });
}
