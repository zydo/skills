import { pgTable, text, timestamp } from "drizzle-orm/pg-core";

// Every worker sending for this team shares one pacing and cooldown record.
export const emailThrottle = pgTable("email_throttle", {
  team: text("team").primaryKey(),
  nextAt: timestamp("next_at", { withTimezone: true }).notNull(),
});
