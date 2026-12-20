# Campus Chalo

**Back to campus, together.** A winter travel planner for students arriving in Patna by train or flight. It checks the college bus timetable first. If a delay makes the bus impractical, it proposes a shared cab with compatible classmates who opted in.

[Try the hosted replay](https://campus-chalo.vercel.app) · [Sample timetable](fixtures/schedule.csv) · [Demo film source and captions](film/README.md)

<p align="center">
  <img src="film/assets/intro.png" width="22%" alt="Illustrated welcome screen">
  <img src="film/assets/ride.png" width="22%" alt="Bus recommendation and boarding deadline">
  <img src="film/assets/two.png" width="22%" alt="Cab proposal requiring both students to accept">
  <img src="film/assets/map.png" width="22%" alt="Simulated meeting pins at Gate A">
</p>

## Try the winter delay

The public demo uses fictional people, departures and map positions. Enter only fictional details. A desktop browser shows a clickable phone. On a phone the app fills the screen.

1. Choose **View bus schedule** to see departures without signing up. Open **Account** and switch to **Aarav** to use the seeded trip. To explore onboarding separately, choose **Continue** in a fresh session.
2. Aarav arrives at 08:10 IST. He needs 15 minutes to reach Gate A. Choose the 08:45 bus before its 08:40 boarding deadline.
3. Switch to **Coordinator** under Account. To try schedule publishing, download the sample CSV, upload it, preview the rows and publish. Open Account again and advance the replay clock to **07:40**.
4. Fog pushes arrival to 09:20. Aarav can reach the gate at 09:35. The noon bus would mean waiting 145 minutes, beyond his 45-minute limit.
5. Switch to **Kabir** and decline the cab proposal. Switch to **Aarav**, then **Meera**, accepting the revised plan as each student. Meet at Gate A at 09:45. Try sharing simulated positions and opening the map.

All account switches in the hosted demo belong to the same tab. Open the link in a fresh private window to start over. The app coordinates a meeting. Students book their own cab. Bus recommendations do not reserve seats.

## Run locally

Use Python 3.12 or newer. The local replay uses the standard library and SQLite. No cloud account, API keys or frontend install is required.

```sh
python -m unittest discover -q
python -m backend.server
```

Open [localhost](http://127.0.0.1:8000/). The local database is shared between sessions. Use a different database path with `--db another-replay.db` to start a clean scenario.

## How matching works

- [Planner](backend/planner.py) checks pickup, boarding cutoff, walking buffer and maximum wait. It considers only compatible students who allow cab sharing.
- [Group decisions](backend/core.py) require every rider to approve the same proposal version. A decline triggers a new plan. Location sharing is optional and expires.
- [Optional AI ranking](backend/ranker.py) sends aggregate costs to Amazon Bedrock when multiple eligible allocations cover the same number of riders. Nova Micro can choose among those options using group-size preferences, transfers and waiting time. The server validates the choice. Replay and unavailable-model paths use rules.

## Deployment and verification

| Environment | What runs |
| --- | --- |
| Vercel demo | Static mobile UI and a Python function running the same replay planner. A signed snapshot in browser session storage isolates each tab. Replay identities are selectable demo roles. Use synthetic data only. |
| Local live preview | Train and flight lookup adapters for RailRadar and Aviationstack. Guest lookup is loopback-only. It cannot authorize cab matching. See [feed setup](backend/FEEDS.md). |
| AWS pilot | [SAM template](backend/template.yaml) and [deployment script](backend/provision.py). AWS deployment and successful model inference remain unverified due to account restrictions. |

The AWS design routes requests through Amazon API Gateway to AWS Lambda, with Cognito authentication and DynamoDB storage. EventBridge schedules checks. IAM and Secrets Manager restrict access to provider keys. CloudWatch Logs supports diagnostics. The deployment script stages code in S3 and uses CloudFormation with the SAM transform. See [AWS setup](AWS_SETUP.md) and [operator guide](backend/OPERATIONS.md).

To host a separate replay, import this repository into Vercel with the **Other** framework preset. Set a private random `REPLAY_SIGNING_KEY` of at least 32 bytes on the server. Deploy from the root using `vercel --prod`. The build uses Node.js to copy only browser assets and the sample CSV. No live provider credentials are needed. Rotating the signing key invalidates old sessions.

## Project notes

[API walkthrough](backend/API.md) · [Coordinator guide](backend/SCHEDULE.md) · [Product specification](PRODUCT_SPEC.md) · [Engineering notes](ENGINEERING.md) · [Decision log](DECISIONS.md)

Built for the AWS Winter Hacks problem of disrupted winter travel. All demo outcomes are synthetic. Codex assisted with implementation, testing and the programmatic demo film.

The interface uses Manrope, Source Serif 4, Lucide, Leaflet, [OpenStreetMap data via Protomaps](web/vendor/patna-map-LICENSE.md) and [Storyset illustrations](web/art/CREDITS.md). Third-party notices are in [web/vendor](web/vendor).
