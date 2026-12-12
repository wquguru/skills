# Panel Readability Standards

Dashboard information architecture and per-panel-type rules — what a reader should be able to answer from the first viewport, and how stat / timeseries / bar / table panels must be configured to say it honestly.

## Navigation

- [Dashboard information architecture](#dashboard-information-architecture)
- [Stat and gauge panels](#stat-and-gauge-panels)
- [Time series panels](#time-series-panels)
- [Bar charts and bar gauges](#bar-charts-and-bar-gauges)
- [Table panels](#table-panels)

---

## Dashboard information architecture

Dashboard information architecture:

- For operational, cost, reliability, or on-call dashboards, start with an
  answer-first summary row before trend panels. The first viewport should let a
  reader decide whether the system is healthy without reading graphs.
- Put the main operating questions in that top row, using compact stat panels:
  cost or spend in the selected time range, request or event volume, error rate
  or failed request count, worst or p95 latency, queue depth and oldest age,
  circuit-breaker / provider / dependency state, and important backlog,
  coverage, freshness, or saturation values.
- Use correct stat semantics. Counters and cumulative scrape values need
  range-correct deltas or increases, not lifetime totals. Gauges such as queue
  depth, breaker state, coverage, disk, and health should use the latest value.
  Latency and saturation should show p95, max, or the worst relevant value when
  the question is operational risk, not only averages.
- If a metric is unavailable, unknown, or provider-dependent, say so explicitly
  in panel title, description, or value mapping instead of implying precision.
- After the summary row, place explanatory panels in reading order: trend over
  time, volume by dimension, errors by dimension, latency by path/service, top
  contributors, queues/backlog, and detail tables.
- Avoid fake summary rows. A single full-width stat panel is not a summary row
  unless it answers the whole first-viewport operating question by itself.
  Multiple dimension-split series inside one compact stat card are also usually
  not a summary row; aggregate to a deliberate fleet/service value, or split
  into clearly labeled per-dimension cards.
- Watch Flux grouping before `count()`, `sum()`, or stat reducers. If a stat
  should show one fleet-wide total, collapse the group key first with `group()`;
  `group(columns: ["container_name"]) |> count()` usually produces one count per
  container rather than the total container count. Preserve dimensions only when
  the panel is intentionally comparing those dimensions and the display names
  make that obvious.
- Do not hide first-viewport risk below the fold. Host disk/memory saturation,
  restart deltas, failing probes, queue age, and breaker/dependency state belong
  in the top row when they determine whether an operator should act now.

## Stat and gauge panels

Stat and gauge panels:

- Set `fieldConfig.defaults.displayName` to a short value, often `${__field.labels.instance}` for per-instance cards.
- Query with backend `last()` when the panel only needs the current value.
- Do not allow raw names like `app_total_pnl_usd {environment="...", url="..."}` to render in compact cards.
- Titles truncate at narrow widths: a `w: 3` card (8 per 24-col row) clips anything past ~10 chars into "Provider Brea…". Shorten the title or widen to `w: 4` (6 per row) — trimming redundant cards often buys the width. Redundant here means a card that just restates a series already broken out in a trend panel's table legend (per-token-class counts, etc.); drop those from the summary and keep the operating-question cards.
- A green-only threshold (single `green` step at `null`) paints every value green, so an error count, a slow p95, or a deep queue reads as healthy. Give the operational cards honest bands: error/unpriced counts `yellow` at `≥1`; queue depth and oldest-age `yellow`/`red` at real thresholds; latency `yellow`/`red` in ms; higher-is-better gauges (coverage) inverted — `red` base, `yellow`, then `green`.

## Time series panels

Time series panels:

- Prefer right-side table legends for operational dashboards:

```json
"legend": {
  "displayMode": "table",
  "placement": "right",
  "calcs": ["last", "max"],
  "sortBy": "Last",
  "sortDesc": true
}
```

- When the worst/lowest value is what matters (e.g. PnL, returns, win rate, free disk, error budget), sort ascending or include `min`.
- Set a compact display name, for example `${__field.labels.instance} ${__field.name}` or `${__field.labels.container_name}`.
- Use tooltip sorting consistent with legend sorting.
- Do not plot two different units on one axis. A panel that mixes seconds (oldest-queue-age ~1000s) with a count (queue depth ~10), or percent (coverage 0–100) with a backlog count, scales to the larger unit and flattens the smaller series to the zero line. Give the secondary metric its own right axis via a field override — match it (`byRegexp` on the friendly series name, since Flux gives no `legendFormat`) and set `custom.axisPlacement: right` plus the correct `unit`/`min`/`max`. Rename the raw `_field` (`queues_enrichOldestAgeS`) to a friendly, matchable label first.

## Bar charts and bar gauges

Bar charts and bar gauges:

- One frame per group-key value renders in the order the DATASOURCE returns them — lexical for InfluxDB — and a multi-frame bargauge has no panel-level sort to fix it. Measured: a funnel keyed by a `stage` tag drew `discovered / model_positive / priced / quoter_verified / real_depth / state_readable`, i.e. alphabetical, which is unreadable as a funnel and looks like a legitimate ordering rather than a bug. Either number the labels in the query (`"1 discovered"`, `"2 state readable"`, …, which also puts the intended order on screen), or collapse to a single frame and use the panel's own sort. If the values are monotone by construction, a table legend with `sortBy: "Last *"` recovers the order for free.
- Sort by `_value`.
- For loss/PnL attribution, sort ascending to put the worst contributors first.
- For counts, volume, holding time, or pressure, sort descending.
- Hide legends when category labels already carry the meaning.

## Table panels

Table panels:

- NEVER set `fieldConfig.defaults.displayName` on a table — it overrides EVERY column's header to that one string (so Venue / Asset / Status all render as e.g. "funding APR"). Rename columns in the `organize` transform's `renameByName`; color/format per column via field overrides matched `byName` on the renamed value.
- NEVER set a field-wide `fieldConfig.defaults.unit` on a table either. Same disease, worse symptom: `displayName` only mislabels, a stray `unit` **changes the value**. It reaches the string columns, and `getDisplayProcessor` protects a string ONLY when no unit is set at all:

```ts
} else if (!unit && field.type === FieldType.string) {
  unit = 'string';        // the branch a field-wide unit skips
  isAssumedText = true;
}
```

  Otherwise it calls `anyToNumber(value)` → `Number(value)`, and JS parses a `0x` prefix as a HEX LITERAL. Measured (2026-08): a pool-address column under `"unit": "short"` rendered `2.84027890695473e+22 Sept` — that is `Number("0x04f9a0073F439000C21B62ea2620b836901b845C")` = 2.84e46, divided by 1e24 because `short`'s scale tops out at its last suffix `Sept` and dumps the remainder as an exponent. Every digit on screen was the address. The datasource, the field type (`string`) and the deployed JSON were all correct throughout. Leave `defaults` empty and set every unit per column via `byName` overrides. Address, hash, id and symbol columns are the ones that bite; `byName` matches `field.name` as well as the display name, so overrides still work after an `organize` rename.
- A table whose query returns MULTIPLE FRAMES silently shows one of them. Grafana does not merge them, and per the Table docs the dataset dropdown "is only available when you're editing the panel" — so a *viewer* sees a subset with nothing indicating the rest exist. Worse, Flux `sort()`/`limit()` run per table, so `sort(...) |> limit(n: 50)` becomes a per-frame top 50, not a global one. Measured: a `filter |> pivot(rowKey: ["_time"]) |> sort |> limit` over a tagged measurement returned **64 frames**; `group()` before the pivot with the tags in the rowKey returned **1 frame of 50 globally-sorted rows**. Always confirm the frame count before believing a table.
- Flux: `pivot(rowKey: [...], columnKey: ["_field"], valueColumn: "_value")` turns fields into columns, then `organize` to order + rename.
- Insert `|> group()` BEFORE `pivot()` when the stream is still grouped **and every pivoted field has the same type** (e.g. straight after `last()`, which keeps one table per tag-set). Pivoting still-grouped tables pivots WITHIN each table, so the rowKey tags (`name`, `kind`, `topic`, …) stay as frame LABELS and Grafana decorates every value column header with them — `avgScore {kind="rss", name="…", topic="…"}` — and the rowKey tags never become their own columns. A single `group()` flattens all tables into one; `pivot` then emits the rowKey tags as real columns and clean field headers. Same trap for a wide detail table: `last() |> group() |> pivot(...)`.
- EXCEPTION — do NOT `group()` first when the pivot MIXES a string field with numeric ones (the normal shape once a churning tag has been demoted to a string field, see *Tags Versus Fields*). `group()` collapses everything into one table, so the single `_value` column must hold both a string and a float, and pivot dies with `schema collision detected: column "_value" is both of type string and float`. Pivot FIRST (it regroups by the remaining group key and merges the fields into correctly-typed columns), then `group()` after if the panel needs one table:

```flux
  |> last()
  |> pivot(rowKey: ["venue", "asset"], columnKey: ["_field"], valueColumn: "_value")
  |> filter(fn: (r) => exists r.status and r.status != "STALE")
  |> group()                                  // AFTER the pivot, not before
```

  Both orders are correct for their own case; pick by whether the pivoted fields are type-homogeneous. If a table needs both (numeric columns plus string ones), keep the two streams separate — each `group() |> pivot()` on its own homogeneous field set — and `join.left` them on the shared rowKey tags.
