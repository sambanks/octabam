# Build counter

A Cloudflare Worker that counts web-builder builds per remix and release.
`docs/site/builder/page.js` sends `POST {remix, version}` once per finished
build. The Worker accepts only requests from `https://sambanks.github.io` and
writes one Analytics Engine data point per request: `blob1` remix, `blob2`
version. No IP, user agent or file name is stored by the Worker.

Deploy: `cd tools/web/counter && npx wrangler deploy`.

Read the counts (Cloudflare API token with Account Analytics read):

```sql
SELECT blob1 AS remix, blob2 AS version, SUM(_sample_interval) AS builds
FROM octabam_builds GROUP BY remix, version ORDER BY builds DESC
```

## Daily rollup

`.github/workflows/build-stats.yml` runs `rollup.py` daily at 03:17 UTC. It
merges the last 7 complete days into `builds.csv` on the `stats` branch and
writes day / week / month / year / total to the job summary. Analytics Engine
keeps a limited window of data, so the ledger holds the history. The first
run is dispatched with `days` = 90 to backfill.

Setup: a Cloudflare API token with Account Analytics: Read, then

```
gh secret set CF_ANALYTICS_TOKEN --repo sambanks/octabam
gh variable set CF_ACCOUNT_ID --repo sambanks/octabam --body <account id>
```
