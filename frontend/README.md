# Clinical Trial OS monitoring dashboard

Standalone, frontend-only React dashboard. It currently uses fictional sample data and does not connect to or represent live agent execution.

## Run locally

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite. For a production build, run `npm run build`; preview it with `npm run preview`.

## Data and integration boundary

- `src/mockData.js` contains fictional demo records, events, and sample patient details.
- `src/monitoringAdapter.js` defines the read-only adapter contract. `DemoMonitoringAdapter` is selected today. `HttpMonitoringAdapter` illustrates a future GET-only transport and is not enabled; no backend API is implemented or assumed to exist.
- A future backend would need a read-only `GET /monitoring/snapshot` interface returning agent status, aggregate trial counts, sanitized activity events, workflow stage states, and structured error metadata. It must exclude patient identifiers, secrets, and unnecessary clinical data. Adapt that response to the dashboard snapshot model in the adapter.

All visible activity, counts, sample inputs, and outputs are demo data. Agent 4 is not implemented. No API keys or patient information are included.
