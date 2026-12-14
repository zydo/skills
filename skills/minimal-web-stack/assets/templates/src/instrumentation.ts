export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs" && process.env.NEXT_PHASE !== "phase-production-build") {
    const {validateEnv} = await import("./lib/env");
    validateEnv(process.env);
// if sentry
    if (process.env.SENTRY_DSN) {
      const sentry = await import("@sentry/nextjs");
      sentry.init({dsn:process.env.SENTRY_DSN});
    }
// endif
  }
}
// if sentry
export { captureRequestError as onRequestError } from "@sentry/nextjs";
// endif
