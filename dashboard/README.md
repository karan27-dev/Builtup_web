# Kerala New Built-up Dashboard

The left panel lists 14 districts and their villages. Pick villages, press **Start running** to run Branch A + Branch B
(`combined_pipeline/pipeline` p1→p5) on GEE, and the results appear on the map.

```
cd ~/Desktop/Kerala/dashboard
GEE_PROJECT=<company project> bash start.sh     # or: GEE_AUTH=key bash start.sh
open http://localhost:8800
```

| Part | What |
|---|---|
| `backend/server.py` | Python stdlib only (no pip). Serves the API + `frontend/dist`. Each run → `backend/runs/<job>/` (all pipeline outputs + log). `runs/index.json` = latest run per village |
| `frontend/` | Vite + React + Leaflet. `npm run dev` → :5180 (proxies /api to :8800) |

Map layers (each has an eye on/off toggle):
- **Prediction:** NEW_OPEN (A, red), NEW_INFILL (B, amber), REPAINT (B, blue), DROPPED (A, grey), B stage-1 candidates (purple).
- **Scoring:** L1 score tiers TOP / HIGH / KEEP / DROP.
- **Boundaries:** selected villages (white), district villages (click one to select it).

The cut-off slider changes the Branch A NEW_OPEN/DROPPED split on the map live, with no rerun. The value is also passed to p5 for the run's own CSVs.
