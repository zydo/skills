CREATE TABLE "email_throttle" (
	"team" text PRIMARY KEY NOT NULL,
	"next_at" timestamp with time zone NOT NULL
);
