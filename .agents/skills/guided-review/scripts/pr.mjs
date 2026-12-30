// Optional, unauthenticated, read-only snapshot of a public GitHub PR.
import { parseArgs } from "node:util";
import { realpathSync, existsSync } from "node:fs";
import { pathToFileURL } from "node:url";

export function parsePR(url) {
  const match =
    /^https:\/\/github\.com\/([a-z0-9-]+\/[a-z0-9_.-]+)\/pull\/([1-9]\d{0,9})(?:\/(?:files|commits|checks)?)?(?:[?#].*)?$/i.exec(
      url,
    );
  if (!match || /\/(?:\.|\.\.)$/.test(match[1])) {
    throw Error("Expected https://github.com/owner/repo/pull/42");
  }
  return match[1] + "/pulls/" + match[2];
}

async function github(path) {
  const response = await fetch("https://api.github.com/repos/" + path, {
    headers: {
      Accept: "application/vnd.github+json",
      "User-Agent": "guided-review-skill",
    },
    redirect: "error",
    signal: AbortSignal.timeout(15000),
  });
  if (!response.ok)
    throw Error(
      "GitHub HTTP " +
        response.status +
        ". Check public access and rate limits.",
    );
  const chunks = [];
  let bytes = 0;
  for await (const part of response.body) {
    bytes += part.length;
    if (bytes > 8_000_000)
      throw Error("GitHub response is too large. Use a focused diff.");
    chunks.push(part);
  }
  return JSON.parse(Buffer.concat(chunks).toString());
}

export async function snapshot(url, { file, head, base } = {}, read = github) {
  const path = parsePR(url);
  const meta = await read(path);
  function check(data) {
    if (
      data.base.sha !== (base ?? meta.base.sha) ||
      data.head.sha !== (head ?? meta.head.sha)
    ) {
      throw Error(
        "PR revision changed. Reload the file index and revisit affected claims.",
      );
    }
  }
  check(meta);
  const files = [];
  let selected;
  const limit = 200;
  for (
    let page = 1;
    files.length < Math.min(limit, meta.changed_files);
    page++
  ) {
    const rows = await read(path + "/files?per_page=50&page=" + page);
    if (!rows.length) break;
    for (const row of rows) {
      const {
        filename,
        previous_filename,
        status,
        additions,
        deletions,
        patch,
      } = row;
      files.push({
        filename,
        previous_filename,
        status,
        additions,
        deletions,
        hasPatch: Boolean(patch),
      });
      if (filename === file) selected = row;
    }
    if (selected || page === 4) break;
  }
  check(await read(path));
  const result = {
    pr: url,
    title: meta.title,
    description: (meta.body ?? "").slice(0, 3500),
    baseBranch: meta.base.ref,
    base: meta.base.sha,
    head: meta.head.sha,
    totalFiles: meta.changed_files,
    descriptionClipped: (meta.body?.length ?? 0) > 3500,
  };
  if (file === undefined)
    return {
      ...result,
      files,
      indexIncomplete: files.length !== meta.changed_files,
    };
  if (!selected)
    throw Error(
      "File not found within the first " +
        files.length +
        " files. Check the index.",
    );
  const patch = selected.patch ?? "";
  return {
    ...result,
    file,
    patch: patch.slice(0, 40000),
    patchMissing: !patch,
    patchClipped: patch.length > 40000,
  };
}

if (
  process.argv[1] &&
  existsSync(process.argv[1]) &&
  import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href
) {
  try {
    const options = {
      file: { type: "string" },
      head: { type: "string" },
      base: { type: "string" },
    };
    const { positionals, values } = parseArgs({
      allowPositionals: true,
      options,
    });
    if (positionals.length !== 1)
      throw Error("Usage: node pr.mjs URL [--file PATH --head SHA --base SHA]");
    console.log(
      JSON.stringify(await snapshot(positionals[0], values), null, 2),
    );
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
