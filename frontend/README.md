# FIRELINE frontend

Run these commands from `frontend/` using Node 22.12 or later.

```sh
npm ci
npm run dev
```

Open the URL printed by Vite. The dev and preview servers proxy `/api` to `http://127.0.0.1:8000`. Set the `FIRELINE_BACKEND` environment variable before starting Vite to override the target. Follow the [backend guide](../backend/README.md) to install the model runtime. From the repository root start it with `python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000`.

If authentication is enabled, enter the bearer token in Connection settings. The tab uses session storage. Keep both servers on loopback for local use. For deployment, serve `dist/` and proxy `/api` on the same origin with authentication enabled on the backend.

## Data and controls

- The dashboard loads the API catalog, scenario environment, PREVENT ranks and REACT horizons. Choose a scenario in the location selector. Change the horizon on the map or chart.
- Terrain is a stylized relief rendering of elevation and canopy grids. Pan to inspect the full grid, zoom, toggle layers or select a cell. The initial marker indicates the center of the initial mask. The dashed overlay represents cumulative forecast extent. Weather values are grid averages.
- Risk bands compare cells within the selected grid. Forecast growth probability describes growth of the fire. Neither estimates absolute ignition probability.
- Containment compares paired rollouts. Numbered markers indicate final unit positions. Simulation starts a separate session and advances in ten-minute steps. Rewind reviews cached steps. Leaving the view releases the session.
- If the catalog cannot be reached or requires a token, the interface labels the data as recorded and uses two supplied scenarios from [Phase 6](../integration/phase6). Offline playback reconstructs states from recorded deltas. The offline containment result covers 12 hours. Reconnect through settings after starting the backend.
- Historical data derives from [PyroStack by Kondur et al.](https://zenodo.org/records/20434804), CC BY 4.0. Results are for research and simulation.

## Verification

Run `npm run build` for a production bundle. The build reads the included Phase 6 recordings from the repository. It does not need a running API.

With the dev server running, use `npm test` for recorded-mode browser checks or `npm test -- --live` to also exercise the model API. Tests use installed Chrome via Playwright. Set `CHROME_CHANNEL=msedge` to use Edge or `FRONTEND_URL` to change the target URL.
