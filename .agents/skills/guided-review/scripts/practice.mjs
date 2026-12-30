// A fixed teaching example. No pull request content is evaluated.
import { realpathSync, existsSync } from "node:fs";
import { pathToFileURL } from "node:url";

const cases = [
  { name: "zero", query: "?limit=0" },
  { name: "missing", query: "" },
  { name: "control", query: "?limit=5" },
];

export function compare(caseName) {
  const base = (limit) => limit || 20;
  const head = (limit) => limit ?? 20;
  const selected = cases.filter(
    ({ name }) => caseName === undefined || name === caseName,
  );
  return selected.map(({ query }) => {
    const params = new URLSearchParams(query);
    const limit = Number(params.get("limit"));
    return { query, base: base(limit), head: head(limit) };
  });
}

if (
  process.argv[1] &&
  existsSync(process.argv[1]) &&
  import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href
) {
  const [caseName, ...extra] = process.argv.slice(2);
  const rows = compare(caseName);
  if (extra.length || !rows.length) {
    console.error("Usage: node scripts/practice.mjs [zero|missing|control]");
    process.exitCode = 1;
  } else if (caseName !== undefined) {
    const { query, base, head } = rows[0];
    console.log(`${query || "(no limit)"}  base=${base}  head=${head}`);
  } else {
    console.table(rows);
  }
}
