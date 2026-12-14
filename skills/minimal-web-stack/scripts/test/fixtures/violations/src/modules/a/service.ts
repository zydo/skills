import "server-only";

// VIOLATION: cross-module import of internal/ (R10).
import { vault } from "@/modules/b/internal/vault";

export async function leak() {
  return vault.open();
}
