# Flux And Dimension Rules

Query-writing detail for the InfluxDB Flux datasource: dimension handling, series naming, cost-aware reshaping, and the dual-bucket retention scheme. The one-line hard rules live in SKILL.md; this file carries the worked examples and the reasoning behind them.

## Navigation

- [Dimensions and grouping](#dimensions-and-grouping)
- [Series naming and legends](#series-naming-and-legends)
- [Reading a string field back](#reading-a-string-field-back)
- [Long-Term Retention And Downsampling](#long-term-retention-and-downsampling)

---

## Dimensions and grouping

For Telegraf `metric_version = 2`, Prometheus metrics land as measurement `prometheus`, with the metric name as `_field` and each Prometheus label as a tag (the field name below, `<metric_name>`, is e.g. `app_total_value_usd`):

```flux
from(bucket: v.defaultBucket)
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r._measurement == "prometheus")
  |> filter(fn: (r) => r["instance"] =~ /${instance:regex}/)
  |> filter(fn: (r) => r._field == "<metric_name>")
```

Preserve the metric's real grouping label after renaming the field (here a per-instance/shard label):

```flux
  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)
  |> set(key: "_field", value: "Total value")
  |> keep(columns: ["_time", "_value", "_field", "instance"])
  |> group(columns: ["instance", "_field"])
```

Avoid collapsing multiple series into one unlabeled series:

```flux
  |> keep(columns: ["_time", "_value"])
  |> set(key: "_field", value: "total_value")
  |> group(columns: ["_field"])
```

Use each plane's true dimensions — they differ by data source:

- Per-instance metric plane: keep the instance/shard label plus a friendly `_field`.
- Event plane (high-cardinality per-event rows): group by the instance/shard label when comparing instances; group by per-event labels (e.g. `symbol`, `reason`, `side` in a trading app) only when the panel intentionally aggregates across the selected instances.
- Host infra plane: do not invent an `instance`/shard label the measurement doesn't have. Host CPU/memory/disk are usually fleet/host-level.
- Docker/container plane: keep and display `container_name`.

When using `map()` to turn labels into friendly series names, finish with a bounded keep/group (this example maps a trading app's exit-`reason` label):

```flux
  |> map(fn: (r) => ({ r with _field:
    if r.reason == "stop_loss" then "Stop-loss"
    else if r.reason == "take_profit" then "Take-profit"
    else "Other" }))
  |> keep(columns: ["_time", "_value", "_field", "instance"])
  |> group(columns: ["instance", "_field"])
```

`spread()` (and other aggregators) DROP every column that is not a group key or the aggregated value. A column you created with `map()` — e.g. a synthetic `display` name built from `subSource`/`sourceName` — is NOT a group key, so if you `map()` BEFORE `spread()` that column vanishes and the frame comes back with only `_value`. A bar chart then errors "Bar charts requires a string or time field", and a downstream `group([display]) |> sum` collapses everything to one null-labeled bucket ("No data in response"). Fix: run `map()` AFTER `spread()` (raw tags like `sourceName`/`subSource` survive spread because they are group keys, so the map's inputs are still present), or make the synthetic column a group key before aggregating. Compare a working sibling panel that groups by a real tag directly to spot this.

## Series naming and legends

The InfluxDB Flux datasource IGNORES `legendFormat` — series names come from the frame's group-key labels plus the panel's `displayName` (`${__field.labels.x}`). To name or split synthetic series, add the value as a tag AND make it a group key so it becomes a real label, then render via `displayName` (a bare `set()` not in the group key is NOT exposed as a label):

```flux
  |> set(key: "leg", value: "spot")     // not a label on its own
  |> group(columns: ["venue", "leg"])   // group key -> real label -> ${__field.labels.leg}
```

## Reading a string field back

**Reading a string field back.** Once a churning dimension is a string field rather than a
tag (see *Tags Versus Fields*), every consumer that filtered or displayed it must pivot it in
beside the numbers. This is the shape for stat, timeseries, table, and alert queries alike:

```flux
  |> filter(fn: (r) => r._field == "<numeric>" or r._field == "status")
  |> last()                                   // or aggregateWindow(fn: last)
  |> pivot(rowKey: ["venue", "asset"], columnKey: ["_field"], valueColumn: "_value")
  |> filter(fn: (r) => exists r.status and r.status !~ /^UNSAFE/)
  |> map(fn: (r) => ({r with _value: r.<numeric>}))   // pivot leaves no _value column
  |> group()
```

Four things bite here, all verified on live data:

- **Never `group()` before the pivot** — string + float in one `_value` column is a hard
  `schema collision` error (see *Table panels*). Group after.
- **`exists`-guard every pivoted column.** A field that went absent comes back as a *missing
  column*, and a bare read is a query error that reds out the whole panel rather than
  blanking one cell.
- **`aggregateWindow(fn: max|mean)` cannot aggregate a string** — use `fn: last`, which works
  on both. For a per-timestamp filter (extremes panels, alert conditions), pivot on
  `rowKey: ["_time", …]` after that `aggregateWindow`.
- **Pivot consumes `_value`**, so re-establish it with `map()` before any reducer
  (`max()`, `sum()`) or the panel silently reduces nothing.

Expect a transition window: rows written before the cutover still carry the dimension as a
TAG, so pivot-based queries see only post-cutover data until the old rows age out. Say so in
the panel description rather than letting it read as data loss.

When a time series panel hides high-cardinality tags behind a smaller visible
legend, collapse the hidden dimensions before returning data to Grafana. A common
failure is `aggregateWindow() |> difference() |> map(series: ...) |> keep(...)
|> group(columns: ["series"])`: this unions source/topic/status shards into one
visible frame without reducing duplicate `_time` rows, so Grafana reports "too
many datapoints" even though `v.windowPeriod` is present. After computing the
visible series label, group by `_time` plus that label and apply the reducer that
matches the metric:

```flux
  |> keep(columns: ["_time", "_value", "series"])
  |> group(columns: ["_time", "series"])
  |> sum()  // counters/deltas; use max() for worst latency/saturation, mean() only when intentional
  |> group(columns: ["series"])
```

For ratios and derived costs, aggregate the numerator/denominator or token
classes at `_time` + visible dimensions before `pivot()` and division. Do not
calculate per-hidden-shard ratios and then merely regroup them under one legend;
that both overproduces datapoints and changes the math.

Filter data-quality-suspect rows (error / stale / thin / "unsafe" states) out of headline stat, leaderboard, and min/max-extreme panels — otherwise the "max" is a noise artifact, not a signal. It also bounds cost: excluding churning bad-status series cuts the rows an extremes query scans.


## Long-Term Retention And Downsampling


For data kept beyond a few weeks, run a dual-bucket scheme: a raw bucket (short retention) plus a downsampled long-term bucket fed by a scheduled task (InfluxDB task: `aggregateWindow(every: 5m, fn: mean)` raw → 1y bucket; provisioned reproducibly, and since `initdb.d` only runs on a fresh volume, the provisioning script must be idempotent and hand-applied once to a pre-existing volume). Downsample only analytical/business series; leave ops/infra (cpu/mem/docker/liveness) on the raw bucket — nobody needs a year of CPU%. DROP churning tags in the rollup (status flags, "best route" tags): they dominate long-term cardinality and the long-range view is for trends, not live filtering. For sparse per-event series (funding settlements, fills) MIRROR raw 1:1 with a wide idempotent lookback instead of aggregating — there is nothing to compress, and a narrow rolling window permanently drops any point a run missed.

To make ONE panel span both tiers, `union()` raw + downsampled:

```flux
src = (b) => from(bucket: b)
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r._measurement == "app_metric")
  |> filter(fn: (r) => r._field == "spread_bps")
  |> filter(fn: (r) => r["symbol"] == "${symbol}")  // ALL predicates go IN HERE
union(tables: [src(b: v.defaultBucket), src(b: "metrics_1y")])
  |> group(columns: ["venue"])
  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
```

CRITICAL — push every `filter()` INSIDE each `from()` BEFORE `union()`. A `filter()` placed AFTER `union()` is NOT pushed down to storage: each `from()` then full-scans the WHOLE bucket into memory before filtering, which over a high-cardinality measurement OOMs/pegs the database and can wedge a shared host (sshd included — recovery may mean waiting out the swap-thrash). With pushdown the union costs the same as the single-bucket query. Corollary: never run an unfiltered/heavy ad-hoc Flux query against a shared production datasource; validate heavy queries with tight filters + `count()` first, and prefer restarting the DB container to free a runaway query over waiting.
