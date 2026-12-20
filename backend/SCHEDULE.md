# Schedule state and coordinator API

All timestamps are Unix seconds. parse(csv) validates the canonical fixture schema and adds departure (UTC seconds). The supported campus is C​AMPUS and stops are PNBE_A and PAT_A. State returned by init(csv_or_none, now) is JSON serializable. view(state, now) returns rows, revision, warning and synced_at.

Call admin(state, actor, method, path, body, now) only with a trusted actor. The role must be coordinator or admin. ScheduleError exposes status and message. Persist the returned state for mutations using an atomic revision check. Preview returns a preview object without mutating state.

- POST /admin/schedule/preview takes csv.
- POST /admin/schedule/publish takes csv and revision.
- POST /admin/schedule/sync takes revision and reads the configured sheet.
- POST /admin/runs takes revision and run with canonical CSV fields.
- PATCH /admin/runs/{id} takes revision, service_date, stop_id and changes.

Call tick(state, now) from a periodic job to attempt a sheet sync after 05:00 IST once per day. Failures retain the previous schedule and record a warning. Configure sheet access as described in FEEDS.md. Manual additions and edits are stored as overrides and take precedence over imported rows until the service date passes in IST. Publish and sync merge these overrides with the imported schedule. Update the source sheet and review overrides before the next service day. Filter service_date when presenting departures. Replay must use isolated state with automatic sheet sync disabled.


Override requests may include reason (short text) and expires_at (Unix seconds). Default expiry is midnight following the service day in IST. tick removes expired overrides and restores the imported base row. Reasons and expiry metadata are excluded from public view. The bounded audit trail stores action, timestamp and revision without actor identifiers.

Preview returns missing upcoming run identifiers. Publish and sync reject omitted upcoming runs with HTTP 409 unless the coordinator explicitly passes allow_missing=true. Scheduled sync retains the prior timetable with a warning when removal needs review or validation fails. A coordinator must review and approve a manual sync to remove those runs. Manual overrides survive imports until expiry.
