# Traffic data report

Generated 2026-12-13 13:42 IST. **Full period:** covers 29.7 days, from 2026-11-02 20:51 to 2026-12-02 14:00 IST, with 2937 runs.

## 1. Summary

- **Complete data:** every route, point and incident request was collected from 03 Nov to 24 Nov 2026. We are continuing to collect data.
- **Volume:** about 217 KB fetched per run, or 142 MB per 7 days. The database uses 230.8 MB on disk so far.
- **Runs:** 99.5% of 15-minute slots have a run (100.0% in rush hours), with 11 gaps over 20 minutes.
- **Requests:** 90.1% succeeded, 4376 failed.
- **Free limit used up:** TomTom refused 3933 Routing requests from 2026-11-25 to 2026-12-01.
- **Free limit used up:** TomTom refused 433 Incident Details requests from 2026-11-26 to 2026-12-01.
- **Believability:** 0 impossible values; 0.0% of flow readings have confidence under 0.7; 1 routes or points barely change; 3 pairs of points give the same reading.
- **Holiday labels:** 5910 saved rows disagree with the current holiday list. 53 festival days are in `config.py`.
- **Not available from these APIs:** signal status, a car's wait at a signal, signal timing, vehicle counts and internal weights (section 9).

## 2. Data volume

Sizes are the unpacked replies. Failed requests have no size, so they are left out of the size figures.

| API | Requests so far | Per run | Average KB | Smallest KB | Largest KB | KB per run | MB per day at 96 runs |
|---|---|---|---|---|---|---|---|
| Routing | 23496 | 8 | 3.5 | 3.1 | 5.9 | 23.4 | 2.2 |
| Traffic Flow | 17622 | 6 | 31.0 | 22.5 | 35.0 | 186.0 | 17.4 |
| Incident Details | 2937 | 1 | 8.6 | 1.4 | 58.9 | 7.3 | 0.7 |

### Fetched and stored

| Measure | Per run | Per day (96 runs) | Per 7 days (672 runs) | Per 30 days (2,880 runs) |
|---|---|---|---|---|
| Fetched from TomTom | 217 KB | 20.3 MB | 142 MB | 610 MB |
| Raw JSON stored, before compression | 30 KB | 2.9 MB | 20 MB | 86 MB |
| Whole database on disk, with indexes | 80 KB | 7.5 MB | 53 MB | 226 MB |

Fetched and stored differ because the incident reply is requested every run, but its full JSON is saved once an hour at most. On 13 Dec 2026 the repeated road shape was removed from 17611 stored Flow replies to free space; one copy per point is kept, so stored sizes are lower than fetched sizes.

### What MongoDB holds now

| Collection | Type | Documents | Data MB | On disk MB | Indexes MB |
|---|---|---|---|---|---|
| raw_responses | collection | 37806 | 87.34 | 222.60 | 1.68 |
| route_snapshots | collection | 23496 | 13.63 | 2.30 | 1.02 |
| location_snapshots | collection | 17622 | 8.40 | 1.11 | 0.79 |
| incident_snapshots | collection | 7921 | 4.25 | 0.66 | 0.23 |
| incident_summaries | collection | 2937 | 1.25 | 0.28 | 0.18 |
| coverage_route_snapshots | timeseries | 0 | 0.00 | 0.00 | 0.00 |

Total: 114.9 MB of data and 230.8 MB on disk, for the whole database whatever period is chosen. Atlas's free M0 plan allows 512 MB.

## 3. Response time

Measured from GitHub's machines or the laptop that ran the collection, from sending the request to receiving the reply.

| API | Requests | Average ms | Middle value ms | 95% were under ms | Slowest ms |
|---|---|---|---|---|---|
| Routing | 19559 | 117 | 116 | 200 | 2344 |
| Traffic Flow | 17617 | 99 | 102 | 163 | 1157 |
| Incident Details | 2503 | 98 | 102 | 162 | 388 |

## 4. Free limit use

Counted from our saved rows for 2026-12, assuming the limit resets each calendar month. Retries and hand-run tools that do not save rows are missing, so check the final numbers on the TomTom dashboard.

| API | Used this month | Free limit | Used | Requests per day | Days left at this rate | Limit reached around |
|---|---|---|---|---|---|---|
| Routing | 1232 | 20000 | 6.2% | 791 | 24 | 2026-12-26 |
| Traffic Flow | 924 | 20000 | 4.6% | 593 | 32 | 2027-01-03 |
| Incident Details | 154 | 2500 | 6.2% | 99 | 24 | 2026-12-26 |

## 5. JSON structure

Depth counts each object or list inside another as one level. A field is a final value that holds data. The last column shows how much of each reply is map coordinates, measured on replies that still hold their shape.

| API | Replies checked | Nested? | Depth | Fields | Map coordinates |
|---|---|---|---|---|---|
| Routing | 19559 | Yes | 8 | 32 | 71% |
| Traffic Flow | 17617 | Yes | 5 | 10 | 99% |
| Incident Details | 630 | Yes | 6 | 16 | 37% |

## 6. Field list

Fields TomTom actually sent us. "Filled" is the share of replies with a value in that field; some fields appear only when there is a jam or incident. Our own saved columns are in `reports/field_list.csv`.

### Routing

| Field | Type | Filled | Example | Meaning | Need? |
|---|---|---|---|---|---|
| `formatVersion` | text | 100.0% | 0.0.12 | Version of the reply format | Not needed |
| `routes[].summary.lengthInMeters` | number | 100.0% | 2167 | Length in metres | Using now |
| `routes[].summary.travelTimeInSeconds` | number | 100.0% | 283 | Trip time with live traffic | Using now |
| `routes[].summary.trafficDelayInSeconds` | number | 100.0% | 0 | Delay caused by current traffic | Might use |
| `routes[].summary.trafficLengthInMeters` | number | 100.0% | 0 | Length of road affected by traffic | Might use |
| `routes[].summary.departureTime` | text | 100.0% | 2026-11-02T20:51:58+05:30 | Departure time used for the calculation | Not needed |
| `routes[].summary.arrivalTime` | text | 100.0% | 2026-11-02T20:56:41+05:30 | Arrival time from the calculation | Not needed |
| `routes[].summary.noTrafficTravelTimeInSeconds` | number | 100.0% | 258 | Trip time on an empty road | Using now |
| `routes[].summary.historicTrafficTravelTimeInSeconds` | number | 100.0% | 283 | Usual trip time for this time of week | Using now |
| `routes[].summary.liveTrafficIncidentsTravelTimeInSeconds` | number | 100.0% | 283 | Trip time counting live incidents only | Might use |
| `routes[].legs[].summary.lengthInMeters` | number | 100.0% | 1168 | Length in metres, for one part of the route | Might use |
| `routes[].legs[].summary.travelTimeInSeconds` | number | 100.0% | 156 | Trip time with live traffic, for one part of the route | Might use |
| `routes[].legs[].summary.trafficDelayInSeconds` | number | 100.0% | 0 | Delay caused by current traffic, for one part of the route | Might use |
| `routes[].legs[].summary.trafficLengthInMeters` | number | 100.0% | 0 | Length of road affected by traffic, for one part of the route | Might use |
| `routes[].legs[].summary.departureTime` | text | 100.0% | 2026-11-02T20:51:58+05:30 | Departure time used for the calculation, for one part of the route | Not needed |
| `routes[].legs[].summary.arrivalTime` | text | 100.0% | 2026-11-02T20:54:34+05:30 | Arrival time from the calculation, for one part of the route | Not needed |
| `routes[].legs[].summary.noTrafficTravelTimeInSeconds` | number | 100.0% | 145 | Trip time on an empty road, for one part of the route | Might use |
| `routes[].legs[].summary.historicTrafficTravelTimeInSeconds` | number | 100.0% | 158 | Usual trip time for this time of week, for one part of the route | Might use |
| `routes[].legs[].summary.liveTrafficIncidentsTravelTimeInSeconds` | number | 100.0% | 156 | Trip time counting live incidents only, for one part of the route | Might use |
| `routes[].legs[].summary.originalWaypointIndexAtEndOfLeg` | number | 100.0% | 0 | Which route point this part ends at | Might use |
| `routes[].legs[].points[].latitude` | number | 100.0% | 22.49398 | Route shape: latitude | Not needed |
| `routes[].legs[].points[].longitude` | number | 100.0% | 88.39755 | Route shape: longitude | Not needed |
| `routes[].sections[].startPointIndex` | number | 3.0% | 0 | Where a slow stretch starts on the route shape | Might use |
| `routes[].sections[].endPointIndex` | number | 3.0% | 2 | Where a slow stretch ends on the route shape | Might use |
| `routes[].sections[].sectionType` | text | 3.0% | TRAFFIC | Kind of section; used to count jams | Using now |
| `routes[].sections[].simpleCategory` | text | 3.0% | JAM | Kind of problem: jam, road work, closure or other | Might use |
| `routes[].sections[].effectiveSpeedInKmh` | number | 3.0% | 6 | Average speed through the slow stretch | Might use |
| `routes[].sections[].delayInSeconds` | number | 3.0% | 49 | Delay caused by the slow stretch | Might use |
| `routes[].sections[].magnitudeOfDelay` | number | 3.0% | 1 | Severity, from 0 (unknown) to 4 (closure) | Might use |
| `routes[].sections[].tec.causes[].mainCauseCode` | number | 3.0% | 1 | Standard code for the main cause | Might use |
| `routes[].sections[].tec.effectCode` | number | 3.0% | 5 | Standard code for the effect on traffic | Not needed |
| `routes[].sections[].eventId` | text | 3.0% | TTL79646601524018000 | ID of the traffic event behind the slow stretch | Might use |

### Traffic Flow

| Field | Type | Filled | Example | Meaning | Need? |
|---|---|---|---|---|---|
| `flowSegmentData.frc` | text | 100.0% | FRC2 | Road class, FRC0 (motorway) to FRC6 (local road) | Using now |
| `flowSegmentData.currentSpeed` | number | 100.0% | 16 | Current average speed in km/h | Using now |
| `flowSegmentData.freeFlowSpeed` | number | 100.0% | 24 | Speed on an empty road in km/h | Using now |
| `flowSegmentData.currentTravelTime` | number | 100.0% | 2021 | Current time to cross this road segment, in seconds | Using now |
| `flowSegmentData.freeFlowTravelTime` | number | 100.0% | 1347 | Empty-road time to cross this segment, in seconds | Using now |
| `flowSegmentData.confidence` | number | 100.0% | 1 | Data quality, from 0 to 1; higher is more reliable | Using now |
| `flowSegmentData.roadClosure` | true/false | 100.0% | False | Whether the road is closed | Using now |
| `flowSegmentData.coordinates.coordinate[].latitude` | number | 100.0% | 22.54330292618789 | Road shape: latitude; used for snapped distance | Using now |
| `flowSegmentData.coordinates.coordinate[].longitude` | number | 100.0% | 88.36616052043769 | Road shape: longitude; used for snapped distance | Using now |
| `flowSegmentData.@version` | text | 100.0% | 4 | TomTom software version | Not needed |

### Incident Details

| Field | Type | Filled | Example | Meaning | Need? |
|---|---|---|---|---|---|
| `incidents[].type` | text | 100.0% | Feature | Always 'Feature' | Not needed |
| `incidents[].properties.id` | text | 100.0% | TTI-6f0c0236-0df8-47f7-88da-3ff9541c63b0-TTR7964948685601500 | Incident ID | Using now |
| `incidents[].properties.iconCategory` | number | 100.0% | 8 | Incident type, such as jam, accident or closure | Using now |
| `incidents[].properties.magnitudeOfDelay` | number | 100.0% | 4 | Severity of the delay | Using now |
| `incidents[].properties.startTime` | text | 100.0% | 2026-10-26T13:12:00Z | When it started | Using now |
| `incidents[].properties.endTime` | text | 45.1% | 2026-11-02T15:40:45Z | When it is expected to end | Using now |
| `incidents[].properties.from` | text | 100.0% | Aurobindo Nagar Road | Where it starts | Using now |
| `incidents[].properties.to` | text | 100.0% | Mina Para Road | Where it ends | Using now |
| `incidents[].properties.length` | number | 100.0% | 90.9775 | Length in metres | Using now |
| `incidents[].properties.delay` | number | 45.1% | 55 | Delay in seconds | Using now |
| `incidents[].properties.probabilityOfOccurrence` | text | 100.0% | probable | How likely it is: certain, probable, risk_of or improbable | Using now |
| `incidents[].properties.lastReportTime` | always blank | 0.0% |  | When it was last reported; empty in our data so far | Not needed |
| `incidents[].properties.events[].description` | text | 100.0% | Closed | Short description | Using now |
| `incidents[].geometry.type` | text | 100.0% | LineString | Point or LineString | Using now |
| `incidents[].geometry.coordinates[][]` | number | 100.0% | 88.3601134802 | Location, when the incident is a stretch of road | Using now |
| `incidents[].properties.roadNumbers[]` | text | 13.5% | SH1 | Road numbers | Using now |

### Available but not requested

TomTom's documentation lists these options. We have not requested them, so they are not in our data.

| API | Option | What it adds |
|---|---|---|
| Routing | `sectionType=speedLimit` | Speed limits along the route |
| Routing | `sectionType=urban`, `importantRoadStretch` | Urban and important road stretches |
| Routing | `extendedRouteRepresentation=travelTime`, `distance` | Time and distance at each point on the route |
| Routing | `maxAlternatives` | Alternative routes and where they split off |
| Traffic Flow | `openLr=true` | A standard code identifying the road segment |
| Incident Details | `events{code,iconCategory}` | Detailed event codes |
| Incident Details | `timeValidity`, `numberOfReports` | Present or future, and how many reports were received |
| Incident Details | `tmc{...}` | Standard traffic location codes |
| Incident Details | `timeValidityFilter=future` | Incidents planned for later, such as road works |

TomTom reply fields by need: 28 using now, 19 might use, 11 not needed. These are first judgement calls for the guides to review.

## 7. Completeness

### 7a. Did all the runs happen?

Each 15-minute slot from the first run to the last should hold a run. 2841 of 2854 slots have one (99.5%). Part days have fewer slots.

| Date | Day | Holiday | Slots expected | Slots filled | Filled | Extra runs |
|---|---|---|---|---|---|---|
| 2026-11-02 | Monday | - | 13 | 12 | 92.3% | 0 |
| 2026-11-03 | Tuesday | - | 96 | 96 | 100.0% | 3 |
| 2026-11-04 | Wednesday | - | 96 | 94 | 97.9% | 4 |
| 2026-11-05 | Thursday | - | 96 | 95 | 99.0% | 3 |
| 2026-11-06 | Friday | - | 96 | 96 | 100.0% | 4 |
| 2026-11-07 | Saturday | - | 96 | 95 | 99.0% | 4 |
| 2026-11-08 | Sunday | Kali Puja / Diwali | 96 | 96 | 100.0% | 5 |
| 2026-11-09 | Monday | Additional day for Kali Puja | 96 | 95 | 99.0% | 3 |
| 2026-11-10 | Tuesday | Additional day for Kali Puja | 96 | 96 | 100.0% | 4 |
| 2026-11-11 | Wednesday | Bhratridwitiya | 96 | 96 | 100.0% | 3 |
| 2026-11-12 | Thursday | Day after Bhratridwitiya | 96 | 94 | 97.9% | 3 |
| 2026-11-13 | Friday | - | 96 | 96 | 100.0% | 4 |
| 2026-11-14 | Saturday | - | 96 | 96 | 100.0% | 4 |
| 2026-11-15 | Sunday | Chhat Puja / Birsa Munda's Birthday | 96 | 96 | 100.0% | 4 |
| 2026-11-16 | Monday | Additional day for Chhat Puja | 96 | 95 | 99.0% | 4 |
| 2026-11-17 | Tuesday | - | 96 | 95 | 99.0% | 4 |
| 2026-11-18 | Wednesday | - | 96 | 96 | 100.0% | 3 |
| 2026-11-19 | Thursday | - | 96 | 96 | 100.0% | 3 |
| 2026-11-20 | Friday | - | 96 | 96 | 100.0% | 3 |
| 2026-11-21 | Saturday | - | 96 | 96 | 100.0% | 4 |
| 2026-11-22 | Sunday | - | 96 | 96 | 100.0% | 3 |
| 2026-11-23 | Monday | - | 96 | 96 | 100.0% | 3 |
| 2026-11-24 | Tuesday | Birthday of Guru Nanak | 96 | 96 | 100.0% | 3 |
| 2026-11-25 | Wednesday | - | 96 | 94 | 97.9% | 2 |
| 2026-11-26 | Thursday | - | 96 | 96 | 100.0% | 3 |
| 2026-11-27 | Friday | - | 96 | 96 | 100.0% | 2 |
| 2026-11-28 | Saturday | - | 96 | 96 | 100.0% | 3 |
| 2026-11-29 | Sunday | - | 96 | 96 | 100.0% | 4 |
| 2026-11-30 | Monday | - | 96 | 96 | 100.0% | 2 |
| 2026-12-01 | Tuesday | - | 96 | 95 | 99.0% | 2 |
| 2026-12-02 | Wednesday | - | 57 | 57 | 100.0% | 0 |

Rush hours (8-11 am, 5-8 pm): 708 of 708 slots filled (100.0%). Other hours: 2133 of 2146 (99.4%).

Runs missing some routes, points or the incident summary: 0.

Extra runs are second runs in the same slot, usually the hourly backup. Remove them before final analysis. Total: 96.

Gaps over 20 minutes: 11. Longest:

| From | To | Minutes |
|---|---|---|
| 2026-11-12 01:45 | 2026-11-12 02:30 | 45 |
| 2026-11-25 21:15 | 2026-11-25 22:00 | 45 |
| 2026-11-02 20:51 | 2026-11-02 21:22 | 31 |
| 2026-11-09 23:30 | 2026-11-10 00:01 | 31 |
| 2026-11-07 05:00 | 2026-11-07 05:30 | 30 |
| 2026-12-01 20:15 | 2026-12-01 20:45 | 30 |
| 2026-11-04 20:30 | 2026-11-04 21:00 | 30 |
| 2026-11-04 04:30 | 2026-11-04 05:00 | 30 |
| 2026-11-16 15:30 | 2026-11-16 16:00 | 30 |
| 2026-11-17 01:30 | 2026-11-17 02:00 | 30 |
| 2026-11-05 21:30 | 2026-11-05 22:00 | 30 |

### 7b. Did the requests succeed?

| API | Requests | Succeeded | Failed | Success | Raw replies expected | Raw replies saved |
|---|---|---|---|---|---|---|
| Routing | 23496 | 19559 | 3937 | 83.2% | 19559 | 19559 |
| Traffic Flow | 17622 | 17617 | 5 | 100.0% | 17617 | 17617 |
| Incident Details | 2937 | 2503 | 434 | 85.2% | 630 | 630 |

Requests TomTom refused because the monthly free limit was used up:

| API | Refused | First day | Last day |
|---|---|---|---|
| Routing | 3933 | 2026-11-25 | 2026-12-01 |
| Incident Details | 433 | 2026-11-26 | 2026-12-01 |

Errors:

| API | Error | Times |
|---|---|---|
| Routing | TomTom error (HTTP 403): You do not have enough credits to perform this action | 3933 |
| Incident Details | TomTom error (HTTP 403): You do not have enough credits to perform this action | 433 |
| Traffic Flow | Non-JSON reply (HTTP 503) | 5 |
| Routing | Non-JSON reply (HTTP 503) | 4 |
| Incident Details | Non-JSON reply (HTTP 503) | 1 |

Hourly incident list: 715 hours covered, 0 with incidents but no saved list, 0 with more than one list.

### 7c. Are the fields filled in?

Share of blank values in our saved columns, counting successful requests only. Some are normally blank: many incidents have no end time, delay or road number. `error_msg` and `holiday_name` are left out because they are usually blank.

| Collection | Field | Blank | Meaning |
|---|---|---|---|
| incident_snapshots | delay_s | 87.8% | Delay in seconds |
| incident_snapshots | end_time | 87.8% | When it is expected to end |
| incident_snapshots | last_report | 100.0% | When it was last reported; empty in our data so far |
| incident_snapshots | rain_mm | 6.7% | Rain from Open-Meteo |
| incident_snapshots | roads | 98.6% | Road numbers |
| incident_snapshots | temp_c | 6.7% | Temperature from Open-Meteo |
| incident_snapshots | weather | 6.7% | Weather description from Open-Meteo |
| incident_summaries | rain_mm | 11.5% | Rain from Open-Meteo |
| incident_summaries | temp_c | 11.5% | Temperature from Open-Meteo |
| incident_summaries | weather | 11.5% | Weather description from Open-Meteo |
| location_snapshots | rain_mm | 12.6% | Rain from Open-Meteo |
| location_snapshots | temp_c | 12.6% | Temperature from Open-Meteo |
| location_snapshots | weather | 12.6% | Weather description from Open-Meteo |
| route_snapshots | rain_mm | 11.4% | Rain from Open-Meteo |
| route_snapshots | temp_c | 11.4% | Temperature from Open-Meteo |
| route_snapshots | weather | 11.4% | Weather description from Open-Meteo |

### 7d. Is the data believable?

"Changed" is how often a value differs from the previous run. Under 10% would suggest the data may not be live.

| Route | Rows | Lowest min | Average min | Highest min | Average live/empty | Changed | Route changed |
|---|---|---|---|---|---|---|---|
| RSC_Mullick_Gariahat_to_Jadavpur | 2440 | 3.15 | 4.51 | 14.47 | 1.19 | 71.1% | 13 |
| RSC_Mullick_Jadavpur_to_Gariahat | 2441 | 3.08 | 4.28 | 10.73 | 1.15 | 70.9% | 3 |
| RSC_Mullick_8B_to_Baghajatin | 2444 | 3.47 | 4.45 | 11.72 | 1.06 | 70.0% | 5 |
| RSC_Mullick_Baghajatin_to_8B | 2444 | 2.90 | 3.77 | 10.18 | 1.08 | 68.5% | 1 |
| Prince_Anwar_Shah_Tollygunge_to_Jadavpur | 2446 | 4.68 | 6.30 | 11.97 | 1.07 | 71.5% | 954 |
| Prince_Anwar_Shah_Jadavpur_to_Tollygunge | 2446 | 5.30 | 6.59 | 14.12 | 1.06 | 70.0% | 1 |
| EM_Bypass_Ruby_to_Mukundapur | 2451 | 3.43 | 4.16 | 10.70 | 1.01 | 60.1% | 0 |
| EM_Bypass_Mukundapur_to_Ruby | 2447 | 3.57 | 4.50 | 9.93 | 1.04 | 68.2% | 0 |

| Point | Rows | Lowest km/h | Average km/h | Highest km/h | Average confidence | Confidence under 0.7 | Farthest snap m | Road stretch km | Closed | Changed |
|---|---|---|---|---|---|---|---|---|---|---|
| RSC_Mullick_Jadavpur | 2937 | 14 | 22.0 | 24 | 1.00 | 0.0% | 2 | 8.4 | 0 | 30.3% |
| 8B | 2936 | 11 | 21.7 | 24 | 1.00 | 0.0% | 1 | 9.0 | 0 | 27.4% |
| Sulekha | 2936 | 11 | 21.7 | 24 | 1.00 | 0.0% | 1 | 9.0 | 0 | 27.4% |
| RSC_Mullick_Dhakuria | 2936 | 11 | 21.7 | 24 | 1.00 | 0.0% | 2 | 9.0 | 0 | 27.5% |
| Prince_Anwar_Shah_mid | 2936 | 16 | 23.4 | 24 | 1.00 | 0.0% | 5 | 5.8 | 0 | 16.2% |
| EM_Bypass_Kalikapur | 2936 | 18 | 28.5 | 29 | 1.00 | 0.0% | 8 | 10.5 | 0 | 7.7% |

Road stretch is the length TomTom's reading covers, worked out from empty-road speed and time. A long stretch means the speed is an average for that whole stretch, not for the exact point.

| Point | Point | Runs with the same reading |
|---|---|---|
| 8B | Sulekha | 99.8% |
| 8B | RSC_Mullick_Dhakuria | 99.6% |
| Sulekha | RSC_Mullick_Dhakuria | 99.8% |

These points gave the same speed and travel times, so they are probably reading the same stretch of road.

Impossible values (zero or negative times or lengths, negative speeds, confidence outside 0-1): 0.

Routes or points that barely change: EM_Bypass_Kalikapur.

## 8. Free vs paid

From the TomTom and Google pricing pages when last checked. Recheck before quoting. Paying mostly buys more requests, not more fields.

| Product | Cost | Allowance | Notes |
|---|---|---|---|
| TomTom Routing | Free | 20,000 requests a month | Live, usual and empty-road times |
| TomTom Traffic Flow Segment | Free | 20,000 requests a month | Speed, confidence and closure at a point |
| TomTom Incident Details | Free | 2,500 requests a month | Jams, closures, accidents and road works |
| TomTom Traffic Stats, O-D Analysis, Junction Analytics, Route Monitoring, Area Analytics | Contact Sales | Not free | Not tested |
| Google Routes, Essentials | Paid, with a free allowance | 10,000 a month, then $5 per 1,000 | Needs a billing card |
| Google Routes, Pro (traffic) | Paid, with a free allowance | 5,000 a month, then $10 per 1,000 | Needs a billing card |

## 9. What we can't get

None of these is in the free replies. The third column is how we can estimate it from data we already have; estimates are averages, not measurements.

| Question | Why not | How we can estimate it | Paid option |
|---|---|---|---|
| Whether a signal is green or red right now | Not in any reply | Not possible from our data | No product found; needs Police signal records |
| How long one car waits at a signal | Not in any reply | Average delay per signal: extra time on the route part that contains the signal, and the delay left at night when roads are empty | TomTom Junction Analytics (control delay and stops per junction, contract only) |
| Whether a signal is fixed or dynamic, and its timing | Not in any reply | Look for jumps in night-time delay at the same clock times every day; the same jumps every day suggest a fixed plan. Confirm with the Police | No product found; needs Police signal records |
| Number of vehicles | Replies give speeds and times, not counts | A relative crowding index from current speed compared with empty-road speed; shows more or less crowded, not a count | TomTom Traffic Stats (sample size of probe vehicles, a relative volume only) |
| Google's or TomTom's internal weights | Not published | Our own weights, fitted from delay against hour, rain, festivals and incidents | Not sold |
