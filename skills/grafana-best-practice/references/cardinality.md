# Cardinality: tags versus fields

Where series cardinality comes from, how to decide whether a dimension is a tag or a field, and what to do when it has already exploded. The one-line hard rules stay in SKILL.md.

## Tags Versus Fields (Cardinality At The Source)

This is a collector-config decision (`telegraf.conf` `tags` vs `included_keys`), not a
dashboard one, but it is the single thing most likely to take the datasource down — so audit
it whenever you touch a dashboard that filters or groups by a status-like dimension.

**series = distinct tag-sets × field keys.** A tag whose value changes for a *fixed entity
over time* — a "churning tag" — multiplies cardinality by every value it has ever taken
inside the retention window. Status flags, a "best route"/"cheapest provider" pick, a
container name on a shared host, a network interface name, a request id: all churn.

Three properties make this worse than an ordinary sizing mistake:

1. **It does not self-heal.** InfluxDB's series file is append-only. Retention expiry drops
   shard *data* but never reclaims series entries, so cardinality only ever goes up until
   someone rebuilds the index.
2. **Uptime hides it.** The cost is paid on shard-index load, i.e. only on a COLD start. A
   container can sit for weeks pegged at 95-100% of its memory cap and look perfectly
   healthy, then fail to boot forever after the first restart — a deploy, a host reboot, one
   heavy query. Cold-start capacity is not exercised by uptime; nothing warns you.
3. **The estimate in the comment is probably wrong.** Measured example (2026-08): a comment
   claiming "20-25k series worst case" sat above a measurement holding **166,773** — 7× off,
   and that staleness is why nobody looked. Another: six route-venue tags added on the belief
   that "cardinality is bounded by asset × a small venue-pair" minted **897,212 dead series,
   79% of the whole bucket**, and the resulting boot loop was a full outage.

Rules:

- Keep as tags only what genuinely identifies the entity (venue, asset, instance,
  container_name for containers). Put churning values in `included_keys` as string **fields**
  and pivot them back in at query time.
- State the arithmetic (rows × field keys) BEFORE changing a tag set, and re-measure AFTER
  deploying. Against a **stopped** instance:
  `influxd inspect report-db --db-path <data>/<bucket-id> --rollup m`. Every cardinality
  comment must carry a measured number and its date.
- Demoting a tag is a COORDINATED change — collector config, every dashboard panel that
  filters/groups on it, every alert rule, and the downsample task's string guard all move in
  one commit. A partial change breaks silently, not loudly.
- Never trust `schema.tagValues()` / `schema.fieldKeys()` to tell you what is being written
  NOW. They read the index, which still lists every tag value and field key whose series
  exists in an overlapping shard, so right after a collector change they report the OLD shape
  for the new window — a `-3m` query can return 30 days of dead values. To answer "what is
  actually landing", query real points:
  `range(start: -90s) |> filter(...) |> keep(columns: ["<tag>"]) |> group() |> distinct(column: "<tag>")`.
