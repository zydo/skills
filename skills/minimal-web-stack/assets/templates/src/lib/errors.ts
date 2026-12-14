import pino from "pino";
import type { JobWithMetadata, WorkWithMetadataHandler } from "pg-boss";

// R8: Sentry + pino behind thin wrappers. Web initializes Sentry via
// instrumentation.ts (@sentry/nextjs); the worker via @sentry/node here.

export const logger = pino(); // structured JSON to stdout, collected by Render

export async function initWorkerSentry(): Promise<void> {
// if sentry
  if (!process.env.SENTRY_DSN) return;
  await import("@sentry/node").then((Sentry) => {
    Sentry.init({ dsn: process.env.SENTRY_DSN });
  });
// endif
}

/**
 * R8: every job handler goes through this wrapper. Sentry reports carry
 * queue, jobId and retryCount. Re-throw so pg-boss applies its retry policy.
 *
 * pg-boss 12 delivers a BATCH of jobs per work() call (default batchSize 1);
 * this wrapper loops the batch and fails the whole batch on the first error,
 * which re-delivers the remaining jobs.
 */
export function wrapJob<ReqData>(
  queue: string,
  handler: (data: ReqData, job: JobWithMetadata<ReqData>) => Promise<void>,
): WorkWithMetadataHandler<ReqData> {
  return async (jobs) => {
    for (const job of jobs) {
      try {
        await handler(job.data, job);
      } catch (err) {
// if sentry
        const { captureException } = await import("@sentry/node");
        captureException(err, {
          tags: { queue },
          extra: { jobId: job.id, retryCount: job.retryCount },
        });
// endif
        logger.error({ queue, jobId: job.id, retryCount: job.retryCount, err });
        throw err;
      }
    }
  };
}
