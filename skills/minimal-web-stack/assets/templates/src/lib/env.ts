import { z } from "zod";
const schema = z.object({
  APP_ROLE: z.enum(["web","worker"]).default("web"),
// if db
  DATABASE_URL: z.url({protocol: /^postgres(ql)?$/}),
  DB_POOL_MAX: z.coerce.number().int().positive().optional(),
// endif
// if sentry
  SENTRY_DSN: z.url().optional(),
// endif
});
export function validateEnv(input: NodeJS.ProcessEnv) {
  const env = schema.parse(input);
// if email
  if (env.APP_ROLE === "worker") z.object({RESEND_API_KEY:z.string().min(1), EMAIL_FROM:z.string().min(1)}).parse(input);
// endif
  return env;
}
