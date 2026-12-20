# Transport and sheet feeds

The adapters use HTTPS with a five-second socket timeout, redirects disabled and bounded response size. No keys are required for manual entry or replay. On Windows install pywin32, then use `python -m backend.local_keys` in a private terminal to save or rotate transport keys encrypted to the Windows account. The server loads them in local live mode. Once permissions allow, `python -m backend.provision --enroll windows` transfers them directly to the project secret in AWS without placing them on the command line.

| Environment variable | Purpose |
|---|---|
| RAILRADAR_API_KEY | RailRadar bearer API key |
| AVIATIONSTACK_API_KEY | Aviationstack access key with HTTPS and flight endpoint access |
| SHEETS_ACCESS_TOKEN | Google OAuth access token with spreadsheets.readonly scope |
| SHEETS_SPREADSHEET_ID | Dedicated timetable spreadsheet ID |
| SHEETS_RANGE | A1 range such as Runs!A1:K100 |

Resolve train numbers using the origin departure date and PNBE_A. Resolve flight IATA numbers using the origin departure date and PAT_A. A future RailRadar actualArrival with predicted provenance is an estimate. Rail exceptions require review and are conservatively treated as cancellation. The Aviationstack date filter was unavailable on the tested plan. Search the current feed and require an exact date, flight and airport match locally. Missing telemetry or ambiguous local offsets require confirmation before planning. The API preserves the original scheduled string. Codeshares and ambiguous runs require review. Both services returned real results in the Windows preview on December 20, 2026. These checks establish connectivity only.

Google Sheets values.get requires a valid short-lived OAuth token and sheet sharing. Refresh the token through a server-side credential manager before expiry. Import and validation remain the coordinator's responsibility. CSV remains available when access fails.

Sources: https://railradar.in/docs/live-train-status
https://aviationstack.com/documentation
https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/get

Run python -m unittest discover -s tests. Tests mock network responses and use fictional inputs.
For unattended Google Sheets sync the server exchanges SHEETS_REFRESH_TOKEN, SHEETS_CLIENT_ID and SHEETS_CLIENT_SECRET for a short-lived token on each sync. See [secure enrollment](OPERATIONS.md).
