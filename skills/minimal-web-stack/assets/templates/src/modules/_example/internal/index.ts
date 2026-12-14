// internal/ = module-private implementation (R10). Nothing outside this
// module may import from here - ESLint enforces it (R10 acceptance).
// Cross-module writes still go through the OTHER module's service.ts, inside
// the same transaction (R10 rule 2).

export function normalizeTitle(title: string): string {
  return title.trim();
}
