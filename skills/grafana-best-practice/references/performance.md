# Query Performance Rules

For investigating slow dashboards, high datasource CPU/memory, or query timeouts. Treat live dashboard JSON and datasource query results as evidence — do not stop at visual inspection.


## Query Performance Rules


When investigating slow dashboards, high InfluxDB CPU/memory, or Grafana query
timeouts, treat live dashboard JSON and datasource query results as evidence.
Do not stop at visual inspection.

Audit the query surface first:

- Count panels and target queries; one dashboard refresh can fire all targets.
- Check default time range and refresh interval. A 6h dashboard with many
  high-cardinality queries can scan millions of points per refresh.
- Identify high-cardinality tags (`sourceId`, `sourceName`, `url`, `status`,
  error labels, raw request ids) that are grouped or preserved but hidden behind
  a small visible legend.
- Flag expensive operators on wide streams: `pivot()`, `spread()`, `join()`,
  large `map()` condition trees, and `sort()` before `limit()`.
- Push selective filters on `_measurement`, `_field`, status, path, and
  provider/model before reshape or `map()`.

Use cheaper producer-provided fields when they exist. Do not recompute derived
costs or ratios from several cumulative token/counter fields inside Grafana when
a backend-recorded cumulative field such as `estimatedCostUsd` already exists.
For range totals on cumulative per-label rows, filter to the single derived field,
then use `spread() |> group() |> sum()`.

For cumulative time-series trend panels, `aggregateWindow(every:
v.windowPeriod, fn: last) |> difference()` can still be too expensive when it
runs over high-cardinality raw series. If the panel must stay operational, bound
the lookback and bucket size explicitly, then use per-window `spread()` before
collapsing hidden dimensions:

```flux
from(bucket: v.defaultBucket)
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "..." and r._field == "estimatedCostUsd")
  |> aggregateWindow(every: 15m, fn: spread, createEmpty: false)
  |> group(columns: ["_time", "path", "provider", "model"])
  |> sum()
```

Name and describe the panel honestly, for example "(last 6h)" and "15m
buckets". Also PIN the panel's own time window with a panel-level `timeFrom`
(e.g. `"timeFrom": "6h"`) so its X-axis matches the data it queries. A panel
whose query hardcodes `range(start: -6h)` but inherits the dashboard picker
renders as a thin spike crushed against the right edge the moment an operator
zooms the dashboard to 24h/7d — the axis spans the picker while the data spans
6h. `timeFrom` keeps the axis and the data in lockstep regardless of the picker. For multi-field ratios such as cache-hit rate, a 15m bucket can still
timeout because both numerator and denominator streams must be windowed and
pivoted; test coarser buckets such as 1h, or use a single overall point for the
bounded lookback if the operational question allows it. If this still times out,
add producer-side or Telegraf rollup metrics at the visible dashboard grain
instead of repeatedly deriving them in Grafana.

For current-state panels, use bounded fixed windows instead of the dashboard
range. Queue depth, breaker state, coverage, latest table rows, liveness, and
other "now" values should usually query `range(start: -15m)` or a similarly
small scrape-tolerant window plus `last()`. They should not scan 24h or 7d just
because the user changed the dashboard time picker.

Replace "map unwanted rows to zero" with early filters when the intent is to
exclude them:

```flux
  |> filter(fn: (r) => r._field == "requests" and r.status != "success")
  |> spread()
  |> group()
  |> sum()
```

Validate performance changes against the real datasource:

- Run old/new representative queries with narrow windows first; record elapsed
  time when possible, or at least HTTP status, frame counts, and errors.
- Use `/api/ds/query` when available so variables, datasource config, and auth
  match Grafana. Validate every changed panel target, not just one sample.
- Compare result semantics for key stats where possible. If switching from
  dashboard-side recomputation to a backend-derived field, state why the backend
  field is authoritative enough.
- After deploy, fetch live dashboard JSON and prove the optimized query is what
  Grafana is serving; provisioned files alone are not proof.
- Check datasource/container health after heavy-query work, especially InfluxDB
  CPU, memory, restarts, and recent query-cancel or OOM logs when accessible.
