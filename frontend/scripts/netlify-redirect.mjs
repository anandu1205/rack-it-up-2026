import { writeFile } from "node:fs/promises";

const configuredOrigin = process.env.KIRANAIQ_API_ORIGIN?.trim();
if (!configuredOrigin) {
  if (process.env.NETLIFY === "true") {
    throw new Error("Set KIRANAIQ_API_ORIGIN to the public HTTPS API origin in Netlify.");
  }

  await writeFile("out/_redirects", "");
  console.log("Static export completed without a configured API origin.");
} else {
  const origin = URL.parse(configuredOrigin);
  if (origin === null || origin.protocol !== "https:" ||
      ![origin.origin, `${origin.origin}/`].includes(configuredOrigin)) {
    throw new Error("KIRANAIQ_API_ORIGIN must be an HTTPS origin without credentials, path, query, or fragment.");
  }

  await writeFile("out/_redirects", `/api/v1/* ${origin.origin}/api/v1/:splat 200!\n`);
  console.log("Wrote the same-origin API proxy to out/_redirects.");
}
