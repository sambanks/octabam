// Counts web-builder builds. The builder page sends one POST per finished
// build with {remix, version}; nothing else leaves the tab. Each request is
// one Analytics Engine data point: blob1 = remix, blob2 = version.
const ORIGIN = "https://sambanks.github.io";
const FIELD = /^[A-Za-z0-9._-]{1,40}$/;

const cors = {
  "access-control-allow-origin": ORIGIN,
  "access-control-allow-methods": "POST, OPTIONS",
  "access-control-allow-headers": "content-type",
};

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    if (request.method !== "POST") return new Response("method not allowed", { status: 405, headers: cors });
    if (request.headers.get("origin") !== ORIGIN) return new Response("forbidden", { status: 403 });

    let body;
    try {
      body = await request.json();
    } catch {
      return new Response("bad request", { status: 400, headers: cors });
    }
    const { remix, version } = body ?? {};
    if (!FIELD.test(remix ?? "") || !FIELD.test(version ?? "")) {
      return new Response("bad request", { status: 400, headers: cors });
    }
    env.BUILDS.writeDataPoint({ blobs: [remix, version], doubles: [1], indexes: [remix] });
    return new Response(null, { status: 204, headers: cors });
  },
};
