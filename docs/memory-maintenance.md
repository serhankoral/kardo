# Memory maintenance

The backend owns three persisted schedules: daily (24 hours), weekly (7 days), and monthly (30 days). A loop in the backend checks due work once per minute. Each run creates a report with `running`, `completed`, `failed`, or `interrupted` state; failed/interrupted runs can be retried. Startup marks leftover `running` reports interrupted. Schedules can be disabled through the authenticated local API.

- **Daily:** find duplicate normalized memory content within the same scope and report malformed/empty memory rows. The report proposes duplicate IDs; it does not edit or delete them.
- **Weekly:** report stale and contradictory shared-experience entries.
- **Monthly:** run SQLite `integrity_check` and report stale/conflicted experience archive candidates.

All runs are dry-run reports. An archive proposal can be explicitly approved; approval writes a JSON snapshot to the maintenance archive table, then leaves the source row unchanged. Permanent deletion and architectural rewrites are not implemented. Reports, retry, schedule settings, and archive approval use authenticated loopback endpoints. No scheduler has been observed over a real calendar interval yet.
