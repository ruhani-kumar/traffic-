# Traffic Tracker

Collects live traffic around Jadavpur, Kolkata, from TomTom every 15 minutes and stores it in
MongoDB Atlas for historical analysis. Monthly CSV files are written as a backup.

## What one run collects

`python traffic_snapshot.py` makes 15 TomTom requests at most and saves:

| MongoDB collection | Contents | How often |
|---|---|---|
| `route_snapshots` | 8 routes: live, usual and empty-road time, delay, Travel Time Index, speed | Every run |
| `location_snapshots` | 6 points: current vs normal speed, confidence, road closed | Every run |
| `incident_summaries` | Counts of jams, closures, accidents, road works, total delay | Every run |
| `incident_snapshots` | Full list of incidents in the area | Once an hour |
| `raw_responses` | TomTom's complete JSON reply, with `response_ms` and `response_kb` | Routes and points every run; incidents once an hour |

Every document has `run_time_ist` and a timezone-aware `observed_at`, plus weekday, weekend,
holiday and weather (Open-Meteo). If the weather service is down, those fields are left empty.

Routes, points and the incident search area are set in `config.py`. Add West Bengal festival days
to `FESTIVAL_DAYS` there.

## Setup on a laptop

Create a `.env` file in the project folder. Do not commit it or share the connection string.

```text
TOMTOM_KEY=your_tomtom_key
MONGODB_URI=mongodb+srv://<username>:<password>@<cluster>.mongodb.net/
MONGODB_DATABASE=traffic-tracker
MAPBOX_TOKEN=your_mapbox_token
```

`MAPBOX_TOKEN` is only needed for the comparison tools below. In Atlas, the machine's IP address
must be allowed under Network Access.

```powershell
pip install -r requirements.txt
python traffic_snapshot.py
```

## Automatic collection

`.github/workflows/log_traffic.yml` runs `traffic_snapshot.py` on GitHub. GitHub's own schedule is
unreliable (it ran about 6 times a day here, not 96), so it is only an hourly backup. The 15-minute
runs are started by cron-job.org, which calls GitHub's `workflow_dispatch` API. A backup run can land
close to a 15-minute run, so remove near-duplicate runs during analysis.

Repository secrets (**Settings > Secrets and variables > Actions**): `TOMTOM_KEY`, `MONGODB_URI`,
`MONGODB_DATABASE`.

<<<<<<< HEAD
`check_coverage.py` stores Mapbox and TomTom route observations plus TomTom point-flow
observations. Each TomTom route document also contains `tomtom_signal_delay_estimate`, an inferred
aggregate signal-and-queue delay (seconds, minutes, and seconds per kilometre) based on
`trafficDelayInSeconds` versus empty-road travel time. The estimate includes its method and
eligibility metadata. Its estimate values are left unset when the area has a current TomTom
incident or rain event, because those periods are excluded from the signal baseline. This is not a live
traffic-signal status and should be validated with field observations.
`check_incidents.py` stores both individual incidents and an incident-run record,
including runs where TomTom reports zero incidents. The existing `traffic_snapshot.py` command
also writes primary Mapbox snapshots, but it is not needed in the hourly job because
`check_coverage.py` already includes those routes.
=======
If a run cannot save to MongoDB, or every route fails, the run shows as failed and its CSV files are
kept as a downloadable artifact on that run's page.
>>>>>>> 6b1635b5a9b3a5fb25b8a031d1e3cb238d4e4c7f

## Comparison and checking tools

These are run by hand and are not part of the automatic job.

| Command | What it does |
|---|---|
<<<<<<< HEAD
| `coverage_route_snapshots` | Mapbox/TomTom measurements for primary and candidate routes (MongoDB time-series collection using `observed_at`, created automatically if missing) |
| `point_snapshots` | TomTom speed, free-flow speed, confidence, and road matching |
| `incident_snapshots` | Individual incident records |
| `incident_runs` | One record per collection run, including `incident_count = 0` |
| `route_snapshots` | Primary Mapbox snapshots from the optional `traffic_snapshot.py` command |

Every document contains the original `run_time_ist` and a timezone-aware `observed_at` field.
Ordinary collections receive indexes on time and route/point names so historical queries remain practical.
Time-series collections use their configured time field and do not receive regular-collection
indexes; route snapshots are automatically created as a time-series collection when missing.

## Scheduling with GitHub Actions

The repository includes `.github/workflows/log_traffic.yml`. It runs hourly and can also be
started manually from the **Actions** tab. GitHub-hosted runners run in UTC; the configured
`30 * * * *` schedule corresponds to approximately every hour at minute `00` in India Standard
Time. GitHub may delay scheduled jobs by a few minutes.

Add these repository secrets under **Settings → Secrets and variables → Actions → New repository
secret**:

| Secret | Value |
|---|---|
| `MAPBOX_TOKEN` | Your Mapbox access token |
| `TOMTOM_KEY` | Your TomTom API key |
| `MONGODB_URI` | Your MongoDB Atlas connection string |
| `MONGODB_DATABASE` | `jadavpur_traffic` |

The workflow runs `check_coverage.py` and `check_incidents.py`, so it stores route, point-flow, and
incident data in Atlas. It no longer commits generated CSV files back to GitHub; Atlas is the
historical store and the CSV files remain a local backup when running locally.

## Scheduling on Windows

Use Windows Task Scheduler to run the commands hourly. The simplest approach is to create one
task for each command, set the trigger to repeat every 1 hour for the duration of the study, and
set the action's working directory to this project folder. Use the same Python interpreter where
`pymongo` was installed.

After seven days, the dataset will contain approximately 168 hourly collection runs for each
scheduled command. If one run fails, the next run remains independent and can continue collecting
data.
=======
| `python check_coverage.py` | Compares Mapbox and TomTom on the final routes; saves to `coverage_route_snapshots` and `point_snapshots` |
| `python check_coverage.py --summary` | Gives a verdict per road from all saved test runs |
| `python check_routes.py` | Draws routes, points and incidents on `maps/routes_map.html` |
| `python check_incidents.py` | Lists current incidents; saves to `incident_snapshots` and `incident_runs` |
>>>>>>> 6b1635b5a9b3a5fb25b8a031d1e3cb238d4e4c7f

## Historical analysis

MongoDB Compass or a script can query a time window using `observed_at`:

```javascript
db.route_snapshots.find({
  observed_at: {
    $gte: ISODate("2026-11-02T00:00:00+05:30"),
    $lt: ISODate("2026-11-09T00:00:00+05:30")
  },
  route_name: "RSC_Mullick_Gariahat_to_Jadavpur"
}).sort({ observed_at: 1 })
```

## GitHub checks

`.github/workflows/ci.yml` runs on every push and pull request. It installs the dependencies,
compiles all Python files, and checks that routes, points, timezone and MongoDB collections are
configured. It does not call TomTom or MongoDB, so it needs no secrets.
