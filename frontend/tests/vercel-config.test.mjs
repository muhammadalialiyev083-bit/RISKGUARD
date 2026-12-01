import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const config = JSON.parse(
  await readFile(new URL("../vercel.json", import.meta.url), "utf8"),
);

test("Vercel proxies Django router paths with and without trailing slashes", () => {
  assert.deepEqual(config.rewrites.slice(0, 2), [
    {
      source: "/api/:path*/",
      destination: "https://adolat-99us.onrender.com/api/:path*/",
    },
    {
      source: "/api/:path*",
      destination: "https://adolat-99us.onrender.com/api/:path*",
    },
  ]);
});

test("Vercel SPA fallback cannot turn API failures into HTML successes", () => {
  const fallback = config.rewrites.at(-1);
  assert.equal(fallback.source, "/((?!api/.*).*)");
  assert.equal(fallback.destination, "/index.html");
});

test("walkthrough animation may be embedded only by the same Vercel origin", () => {
  const globalHeaders = config.headers.find((rule) => rule.source === "/(.*)");
  const frameDenyHeaders = config.headers.find(
    (rule) => rule.source === "/((?!effect[.]html$).*)",
  );
  const effectHeaders = config.headers.find((rule) => rule.source === "/effect.html");
  assert.equal(
    globalHeaders.headers.find((header) => header.key === "X-Content-Type-Options").value,
    "nosniff",
  );
  assert.equal(
    globalHeaders.headers.some((header) => header.key === "Content-Security-Policy"),
    false,
  );
  assert.equal(
    frameDenyHeaders.headers.find((header) => header.key === "Content-Security-Policy").value,
    "frame-ancestors 'none'",
  );
  assert.equal(
    effectHeaders.headers.find((header) => header.key === "Content-Security-Policy").value,
    "frame-ancestors 'self'",
  );
  assert.notEqual(frameDenyHeaders.source, effectHeaders.source);
});
