import { unstable_cache } from "next/cache";

// VIOLATION: unstable_cache (R6).
export const getCached = unstable_cache(async () => 1, ["k"]);
