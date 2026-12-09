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
