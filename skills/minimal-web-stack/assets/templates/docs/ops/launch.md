# Production launch evidence

Record dates, evidence and owners for applicable checks. Revisit after major
changes and at least quarterly.

- [ ] Restore to an isolated database and exercise critical paths.
- [ ] Verify capacity at rolling-deploy peak and alert on low storage.
- [ ] Test mixed-version requests, rollback and migration compatibility.
- [ ] Test authorization, tenant boundaries, retention and deletion.
- [ ] Verify uptime alerts and incident routing.
- [ ] For jobs, test worker heartbeat loss, SIGTERM and redelivery.
- [ ] For email and payments, test retries and webhook replay.
