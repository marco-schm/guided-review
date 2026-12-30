// A fixed teaching example. No pull request content is evaluated.
import { realpathSync, existsSync } from "node:fs";
import { pathToFileURL } from "node:url";

export function compare() {
  const base = (limit) => limit || 20;
  const head = (limit) => limit ?? 20;
  return ["?limit=0", "", "?limit=5"].map((query) => {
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
  console.table(compare());
}
