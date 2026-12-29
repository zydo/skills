// if sentry
import * as Sentry from "@sentry/node";
// endif

import { logger, initWorkerSentry, wrapJob } from "./lib/errors.js";
// if email
import { handleEmailJob, EMAIL_QUEUE } from "./lib/email.js";
// endif
import { getBoss } from "./lib/queue.js";
import {
  EXAMPLE_QUEUE,
  QUEUE_SPECS,
  handleExampleJob,
} from "./modules/_example/jobs.js";
import { closePool } from "./lib/db.js";

const SHUTDOWN_BUDGET_MS = 105_000; // Reserve 15s for pool shutdown

async function main(): Promise<void> {
  await initWorkerSentry();
  const boss = await getBoss();

  // Register every module's jobs (R10 rule 5). Add new modules here.
  // pg-boss 12 delivers batches (default batchSize 1); wrapJob loops them.
  await boss.work(
    EXAMPLE_QUEUE,
    { includeMetadata:true, batchSize: 1, localConcurrency: 1 },
    wrapJob(EXAMPLE_QUEUE, handleExampleJob),
  );
// if email
  await boss.work(
    EMAIL_QUEUE,
    { includeMetadata:true, batchSize: 1, localConcurrency: 2 }, // The shared database gate enforces R13.
    wrapJob(EMAIL_QUEUE, handleEmailJob),
  );

// endif
  // R8: the Background Worker has no HTTP health check. A cron heartbeat that
  // checks into a Sentry Cron Monitor is its ONLY liveness signal; missing 5
  // consecutive minutes alerts. Configure the monitor in Sentry (1-min
  // interval, 2-min margin).
  await boss.schedule("worker-heartbeat", "*/1 * * * *", {}, { expireInSeconds: 55 });
  await boss.work("worker-heartbeat", { batchSize: 10 }, async (jobs) => {
// if sentry
    for (let i=0;i<jobs.length;i++) {
      Sentry.captureCheckIn({ monitorSlug: "worker-heartbeat", status: "ok" });
    }
// endif
    logger.info({ heartbeat: jobs.length });
  });

  logger.info("worker: started");

  // R4: on SIGTERM, stop fetching new jobs and wait for in-flight work within
  // the shutdown budget. Jobs that can exceed the budget must checkpoint to
  // the database and rely on the heartbeat to get reclaimed quickly.
  process.on("SIGTERM", () => {
    logger.info("worker: SIGTERM, draining");
    void (async () => {
      try {
        await boss.stop({ graceful: true, timeout: SHUTDOWN_BUDGET_MS });
        await closePool();
        logger.info("worker: drained, exiting");
        process.exit(0);
      } catch (err) {
        logger.error({ err });
        process.exit(1);
      }
    })();
  });
}

main().catch((err) => {
  logger.error(err);
  process.exit(1);
});

// Keep the queue specs importable from migrate.ts without a runtime cycle.
void QUEUE_SPECS;
