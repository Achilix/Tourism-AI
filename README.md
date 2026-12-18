# Marrakech Personalized Tourist Itinerary Planner

This project helps visitors plan a day of sightseeing in Marrakech. A visitor
chooses a starting point, interests, available time, budget, pace, and transport
mode. The application recommends matching places, arranges feasible stops, and
shows the resulting route and itinerary on a map.

It is a prototype that combines OpenStreetMap (OSM) data, content-based
recommendation, time-budget-aware itinerary generation, and street-network
routing. Its goal is to make the planning process more personal and practical
than choosing attractions and connecting them by hand.

## The planning process

1. **Describe the trip.** The visitor enters coordinates manually or uses the
   browser's location service, then sets interest weights, time, budget, pace,
   transport mode, and a route-search algorithm.
2. **Find relevant places.** OSM points of interest are cleaned and assigned
   categories and interests using rules based on their tags. The backend
   compares those interest profiles with the visitor's preferences using
   cosine similarity.
3. **Build an itinerary.** Candidate places are selected against the time and
   budget limits. The system accounts for estimated travel and visit duration,
   then improves stop order using a 2-opt route-ordering pass.
4. **Route and present the result.** The backend calculates route legs on saved
   OSM walking or driving networks. The frontend displays the route, stop
   sequence, estimated time and distance, and data warnings.

## System design

```text
OpenStreetMap data
        |
        v
Python data pipeline ---> Attraction catalog, route networks, and matrices
                                      |
Visitor ---> Next.js web app ---> FastAPI recommendation and itinerary API
                 ^                            |
                 |                            v
                 +------- Map and itinerary response
```

- **Frontend:** Next.js and React provide the trip-planning form and map-based
  itinerary view.
- **Backend:** FastAPI exposes attraction, recommendation, and itinerary
  endpoints. The recommendation and itinerary logic is implemented in Python.
- **Routing:** OSMnx and NetworkX load local street graphs and find routes using
  travel-time edge weights.
- **Data preparation:** Python scripts collect, clean, classify, validate, and
  connect attractions to the street networks.

## Recommendation and routing approach

Attractions receive rule-based categories such as historical place, museum,
market, nature, restaurant, religious site, or cultural place. Their interests
are compared with the visitor's weighted preferences; this is a
content-based method, not a model trained on visitor history.

The itinerary builder balances recommendation score against estimated visit
and travel time while applying the available budget. When an attraction has no
visit-duration data, the planner uses a 45-minute default and adjusts it for a
relaxed, balanced, or fast pace. After selecting places, it attempts to improve
their order using the saved walking-time matrix. The final mapped route is
calculated on the applicable network and stops can be removed if the mapped
route no longer fits the requested time.

The API accepts six route-search algorithms (the new choices must also be
added to the frontend selector):

- **Dijkstra** — weighted shortest-path baseline.
- **A\*** — uses a distance-based heuristic to guide the search.
- **Bidirectional Dijkstra** — searches from both ends of a route leg.

- **Bellman-Ford** (`bellman_ford`) — queue-based relaxation of the road travel times; an exact weighted baseline for nonnegative road times, potentially slower than Dijkstra.
- **Breadth-First Search (BFS)** (`bfs`) — minimizes the number of road-graph segments, not travel time.
- **Greedy Best-First Search** (`greedy_best_first`) — expands the geographically closest frontier node; it does not guarantee the fastest or shortest mapped route.

These are route-search alternatives, not different attraction recommenders.
Each returned route uses the same method for calculating its actual estimated
travel time and distance. BFS and Greedy Best-First Search include warnings
about their limitations; a quicker search is not necessarily a quicker trip.
All six retain the itinerary time-budget check.

## Transport modes and project boundaries

- **Walking:** route between the start and each stop on the pedestrian network.
- **Car:** route between the start and stops on the driving network.
- **Taxi + walk:** route by taxi to the first stop, then walk between later
  stops.
- **Public transit:** provides transit-related tips and a walking route after
  the first stop; it does not calculate transit directions, timetables, or
  fares.

Route speeds are assumptions, not live traffic measurements. Pedestrian edges
use assumed speeds by path type (including 2.5 km/h for steps and 4.0 km/h for
paths and pedestrian streets); driving speeds are also assigned by road class.
Opening hours, ticket prices, and accessibility details can be missing or
unverified. A budget can only account reliably for prices present in the
catalog, and the API returns warnings for missing information. The project
does not include user accounts; the chosen start location is stored in the
visitor's browser.

## Data snapshot

The current processed catalog contains **104 classified places**. The raw OSM
collection contains up to 275 points of interest for the configured study area.
The project also includes saved walking and driving networks, a directed
walking-time matrix, and a walking-distance matrix. This lets the application
run without downloading fresh data.

The data pipeline is under `scripts/`:

- `collect_pois.py` retrieves OSM points of interest in the study area.
- `download_networks.py` creates walking and driving networks for the mobility
  area and assigns assumed speeds.
- `clean_attractions.py` creates the attraction catalog and
  `classification_report.json`.
- `build_matrices.py` snaps attractions to the walking graph and generates
  pairwise travel-time and distance matrices.
- `validate_data.py` checks catalog and matrix consistency and validates
  pedestrian travel speeds.

Generated files live in `data/marrakech/`, including:
`attractions.json`, `attractions.geojson`, `classification_report.json`,
`walking_network.graphml`, `driving_network.graphml`,
`walking_time_matrix.json`, `walking_distance_matrix.json`,
`network_snap_report.json`, and the study/mobility area boundaries.

OSM data is © OpenStreetMap contributors and is made available under the Open
Database License (ODbL). OSM coverage and tagging may be incomplete, so the
catalog should not be treated as an authoritative source for current business
details or access conditions.

## Run the application

Requirements: Python, Node.js/npm, and (only when refreshing OSM data) internet
access.

### Start the API

From the project root in Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

### Start the web app

In a second PowerShell terminal:

```powershell
Set-Location frontend
npm ci
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:8000"
npm run dev
```

Open `http://localhost:3000`. The API documentation is at
`http://127.0.0.1:8000/docs`.

## Refresh the data

Run these commands from the project root after setting up the Python
environment. Data collection and network downloads require internet access.

```powershell
.\.venv\Scripts\python.exe scripts\collect_pois.py
.\.venv\Scripts\python.exe scripts\download_networks.py
.\.venv\Scripts\python.exe scripts\clean_attractions.py
.\.venv\Scripts\python.exe scripts\build_matrices.py
.\.venv\Scripts\python.exe scripts\validate_data.py
```

## API overview

- `GET /api/health` — health check.
- `GET /api/attractions?limit=100` — retrieve attraction records.
- `POST /api/recommendations` — rank attractions against interest weights.
- `POST /api/itineraries/generate` — generate an itinerary and route.

The itinerary request accepts a start coordinate, time budget, optional budget
in MAD, pace, interest weights, transport mode, and route-search algorithm.
Interactive request and response schemas are available at `/docs`.

## Tests

From the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts\validate_data.py
```

From `frontend/`:

```powershell
npm run lint
npm run build
```
