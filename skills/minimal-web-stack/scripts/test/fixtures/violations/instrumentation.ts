// VIOLATION: runs pg-boss inside the Next.js process (§3.4).
import PgBoss from "pg-boss";

export async function register() {
  const boss = new PgBoss({ connectionString: process.env.DATABASE_URL });
  await boss.start();
  await boss.work("email.send", {}, async () => {});
}
