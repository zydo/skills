// Module-private helper (R10).
export function slugify(s: string): string {
  return s.toLowerCase().replace(/\s+/g, "-");
}
