# Deployment And Verification

Prefer repository-driven provisioning over manual Grafana UI edits. For Docker-provisioned Grafana, deploy by syncing dashboard/provisioning files, rebuilding or recreating the Grafana container, and leaving data-producing services alone unless needed. A config-only change (datasource/dashboard/alerting/contact-point) needs only the Grafana service rebuilt — `docker compose up -d --build grafana`, app/data containers untouched. Contact-point creds and chat/topic ids usually live in a server-side env-file outside the repo; update that too, since a file sync won't carry it.

**The three planes ship by different mechanisms — a single "deploy" usually covers only one.**
Grafana (stateless/tmpfs) needs an image REBUILD because dashboards are baked in; the
collector (`telegraf.conf` and friends) is normally a bind mount, so it needs a file sync plus
a container restart and NO rebuild; and the app/backend deploy command often targets neither.
If the project's deploy recipe is scoped to app services (or runs without the compose profile
the monitoring services live under), a monitoring fix can be committed, reviewed, and merged
while production keeps running the old config indefinitely. Observed: a cardinality fix sat
committed for **22 days** before anyone rsynced it, and the churn it was meant to stop ran that
whole time against a repo that already read as fixed. For any capacity- or cardinality-related
change, prove it landed — `stat` the deployed file's mtime, diff it against the repo, or
re-measure the metric — rather than trusting the commit. Then prove it took effect on live
data, not just on disk.

## Navigation

- [Version-bump gotchas](#version-bump-gotchas)
- [Post-deploy verification](#post-deploy-verification)
- [Verifying the rendered page](#verifying-the-rendered-page)
- [Monitoring-stack gotchas](#monitoring-stack-gotchas)
- [Recovery: InfluxDB OOM Boot-Loop](#recovery-influxdb-oom-boot-loop)

---

## Version-bump gotchas

Grafana major-version-bump gotchas (e.g. 10.x → 11.x — often forced because a setting is version-gated, like `message_thread_id` needing ≥ 10.4):

- A dashboard provider that sets BOTH `folder:` and `folderUid:` crash-loops Grafana 11
  at startup with `a folder with the same name already exists in the current location`
  (pre-11 silently ignored `folderUid`). Keep `folder:` (the title) only; if code needs
  the uid, resolve it by title at runtime.
- For ephemeral/tmpfs Grafana state, set `GF_DATABASE_WAL=true`. The 11.x startup burst
  (schema migrations + provisioning + RBAC/secret migration all hitting SQLite at once)
  otherwise throws a fatal `database is locked` — e.g. it stops the secret-migration
  service, breaking datasource secret decryption. WAL turns it into benign
  `Database locked, sleeping then retrying` info logs that succeed.
- Re-verify after the bump, not from the file diff: provisioning loads clean
  (`finished to provision` with no `level=error` `Failed to provision`), datasources
  still decrypt (`/api/datasources` lists them; `/api/health` `database: ok`), the
  container has `0` restarts, and a delivery test still reaches the chat/thread.

## Post-deploy verification

Minimum post-deploy verification:

```bash
curl -fsS https://<grafana>/api/health
curl -fsS https://<grafana>/api/folders
curl -fsS "https://<grafana>/api/search?type=dash-db&tag=<base-tag>"
curl -sS -L -o /tmp/page.html -w '%{http_code}' "https://<grafana>/d/<uid>/..."
curl -sS -L -o /tmp/browse.html -w '%{http_code}' "https://<grafana>/dashboards"
```

For each dashboard, fetch the live JSON and confirm:

- Expected folder title.
- Expected tags.
- No time series legend remains at `bottom` unless intentionally justified.
- No bar chart lacks a `sort()`.
- Prometheus queries that keep columns do not drop `instance` accidentally.
- Time series and compact Prometheus stat/gauge panels have short display names.

For each panel target, execute the live query through `/api/ds/query` with representative variables expanded, for example `${instance:regex}` -> `.*`. Treat query errors, HTTP errors, and unexpected long labels as failures.

### `/api/ds/query` does not tell you what the page shows

**Transformations and the display processor run in the BROWSER.** The API returns the frame
*before* `organize`/`merge`/`joinByField` and *before* units, decimals, value mappings and
`displayName` are applied. So the whole checklist above can pass while the panel is wrong, and
nothing in the response hints at it. Worked example (2026-08): a table's address column
rendered `2.84027890695473e+22 Sept` for an entire deploy cycle while the Flux CSV, the
`/api/ds/query` payload, the field type (`string`) and the deployed dashboard JSON all
correctly returned `0x04f9a0073F439000C21B62ea2620b836901b845C`. Hours went into the data;
one DOM read answered it. Verify the rendered cells whenever you change units, transforms,
overrides, value mappings, `displayName`, or anything affecting frame count.

**The image renderer's absence looks exactly like success.** `/render/d-solo/...` answers
**HTTP 200** with a valid PNG that says "No image renderer available/installed" — a green
status code and real image bytes. Never treat a 200 from `/render` as a screenshot; open the
PNG, or skip it and read the DOM.

## Verifying the rendered page

Drive the deployed page with `agent-browser`, isolating one panel with `d-solo`:

```bash
agent-browser open "https://<grafana>/d-solo/<uid>/?panelId=<N>&from=now-30d&to=now&theme=light"
agent-browser wait --load networkidle
agent-browser eval 'const t=document.querySelector("[role=table],table");
  Array.from(t.querySelectorAll("[role=row],tr")).slice(0,6).map(r=>
    Array.from(r.querySelectorAll("[role=columnheader],[role=cell],th,td"))
      .map(c=>c.innerText.trim()).join(" | ")).join("\n")'
```

Prefer reading DOM text over screenshotting: a coerced number or a truncated label is obvious
in text and easy to skim past in a picture. If the Grafana sits behind an auth proxy
(Cloudflare Access, oauth2-proxy), pass its credential as headers — `agent-browser open
--headers '{"CF-Access-Client-Id":"…","CF-Access-Client-Secret":"…"}'` — and build the JSON
from environment variables so the secret never enters shell history. A loopback/SSH path
bypasses the proxy for API probes but usually cannot render the page, because absolute asset
URLs come from `root_url` and point back at the protected hostname.

Scan query response field labels for long or noisy metadata:

```text
environment
project
url
```

These labels may exist in storage, but should not leak into rendered field names after friendly `set/keep/group` handling.

## Monitoring-stack gotchas

Monitoring-stack (compose + Telegraf) gotchas:

- A stack gated behind a compose `profiles:` flag still has its env interpolated
  for the WHOLE file on any `docker compose up`, so a `${VAR:?required}` in the
  (inactive) metrics services fails the APP's own `up` before monitoring is even
  seeded. Use `${VAR:-}` defaults and guard non-empty in the monitoring-up recipe.
- Loopback monitoring ports get grabbed by sibling stacks on a shared host —
  `ss -tlnp` right before `up`; don't trust a stale port survey.
- Telegraf scraping an app's JSON endpoint (not Prometheus): `inputs.http` + the
  v1 `json` parser auto-flattens nested objects with `_` (avoids json_v2
  last-segment field-name collisions like `sources.total` vs `items.total`); pass
  auth via `[inputs.http.headers]`. Containerized Telegraf needs
  `network_mode: host` where the host firewall drops bridge→host, plus
  `user: telegraf` + `group_add: <host docker GID>` (varies per host) and
  `/:/hostfs` for host metrics. Validate with `telegraf --test` (include
  `--user telegraf --group-add <gid>` to exercise the docker input).
- `telegraf --test` is also the cheapest way to prove a COLLECTION-SCOPE change before
  deploying it: run it against the new config and the deployed one and diff the tag values
  emitted. On a shared host an unfiltered `inputs.docker` collects every neighbour project's
  containers (measured: 56 vs the 6 that were ours, including one-shot build/run containers
  whose names never repeat), and an unfiltered `inputs.net` on `network_mode: host`
  enumerates every docker `veth<hex>`/`br-<id>` (measured: ~1,578 interface names over 30d vs
  5 real ones). Both are pure cardinality with no consumer — scope them with
  `container_name_include` and `interfaces`.

## Recovery: InfluxDB OOM Boot-Loop

Symptom: the container restarts every ~20s and the log never gets past
`Finished loading shard, current progress N%`. Cause is almost always cardinality (see
*Tags Versus Fields* in the main skill) — the shard indexes no longer fit in the memory cap.

Diagnosis traps:

- `docker inspect`'s `OOMKilled` is **false** here. Trust `journalctl -k | grep 'Killed
  process.*influxd'` instead.
- Judge recovery by `RestartCount` holding steady over minutes, **never** by a momentary
  `health=healthy` — that flickers true in the window between the store opening and the next
  kill, and will convince you the problem is fixed when it is not.
- Raising the memory cap alone usually does not fix it; the requirement scales with
  cardinality, so it just moves the wall. Measure first.

What does NOT work: a predicate `/api/v2/delete`. It tombstones data, not series, and the
boot cost is series/index, not data.

What works, with the container **stopped**:

```sh
# 1. drop the offending measurement from every TSM file (NEVER with -v: hundreds of MB of log)
influxd inspect delete-tsm --measurement <m> <bucket>/autogen/<shard>/*.tsm
# 2. discard the series file + per-shard indexes so they get rebuilt from surviving data
rm -rf <bucket>/_series <bucket>/autogen/*/index
# 3. rebuild, with heap bounded for a small host
influxd inspect build-tsi --bucket-id <id> --max-log-file-size 524288 -c 2
```

Run every one-off container as the owning uid (`--user 1000:1000`) or the rewritten files come
back root-owned and influxd loses write access on the next start. Verify with
`influxd inspect report-db --rollup m` before starting.

Measured result of exactly this sequence: **1,124,767 → 224,496 series**, `_series` 97M → 7.7M,
and `Open store` from never completing to **10.7s**. Expect a few more OOMs immediately after
while compaction and WAL replay settle, and hold back the collector until the store opens
cleanly once — a restarted collector flushing its buffer into a still-settling instance is
enough to re-trigger the kill. Any WAL segment truncated by an earlier kill logs
`snappy: corrupt input` and is skipped, then rotates away on the first clean snapshot.
