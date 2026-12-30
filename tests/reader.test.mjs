import test from "node:test";
import assert from "node:assert/strict";
import {
  parsePR,
  snapshot,
} from "../.agents/skills/guided-review/scripts/pr.mjs";
import { compare } from "../.agents/skills/guided-review/scripts/practice.mjs";

const url = "https://github.com/acme/demo/pull/42";
const meta = {
  base: { ref: "main", sha: "base" },
  head: { sha: "head" },
  title: "Feature",
  changed_files: 1,
};
const row = { filename: "sample.js", patch: "@@ -1 +1 @@\n-a\n+b" };

test("accepts PR links with anchors and rejects unrelated inputs", () => {
  assert.equal(parsePR(url + "/files#diff-123"), "acme/demo/pulls/42");
  for (const input of [
    "https://example.com/o/r/pull/1",
    "https://github.com/a/../pull/2",
    "http://github.com/a/b/pull/1",
    "https://github.com/a/b/issues/1",
  ])
    assert.throws(() => parsePR(input));
});

test("loads subsequent pages without dumping every patch", async () => {
  const read = async (path) =>
    path.endsWith("page=1")
      ? Array(50).fill(row)
      : path.endsWith("page=2")
        ? [{ filename: "image" }]
        : { ...meta, changed_files: 51 };
  const index = await snapshot(url, {}, read);
  assert.equal(index.files.length, 51);
  assert.equal(index.files[0].patch, undefined);
  assert.equal(index.files[50].hasPatch, false);
  assert.equal(index.indexIncomplete, false);
  const patch = await snapshot(url, { file: "image" }, read);
  assert.equal(patch.patchMissing, true);
});

test("detects changes between turns and while loading", async () => {
  for (const key of ["head", "base"]) {
    await assert.rejects(
      snapshot(url, { [key]: "previous" }, async () => meta),
      /revision changed/,
    );
    let n = 0;
    const read = async (path) =>
      path.includes("/files")
        ? [row]
        : { ...meta, [key]: { sha: String(n++) } };
    await assert.rejects(snapshot(url, {}, read), /revision changed/);
  }
});

test("limits a focused diff and flags a partial index", async () => {
  const read = async (path) =>
    path.includes("/files")
      ? Array(50).fill({ ...row, patch: "x".repeat(41000) })
      : { ...meta, changed_files: 201 };
  const result = await snapshot(
    url,
    { file: row.filename, base: "base", head: "head" },
    read,
  );
  assert.equal(result.patch.length, 40000);
  assert.equal(result.patchClipped, true);
  const index = await snapshot(url, {}, read);
  assert.equal(index.files.length, 200);
  assert.equal(index.indexIncomplete, true);
  await assert.rejects(
    snapshot(url, { file: "other.js" }, read),
    /File not found/,
  );
});

test("the offline exercise includes a fix, a regression and a control", () => {
  assert.deepEqual(compare(), [
    { query: "?limit=0", base: 20, head: 0 },
    { query: "", base: 20, head: 0 },
    { query: "?limit=5", base: 5, head: 5 },
  ]);
});

test("the practice CLI reveals only the selected case", async () => {
  const { spawnSync } = await import("node:child_process");
  const { fileURLToPath } = await import("node:url");
  const script = fileURLToPath(
    new URL("../.agents/skills/guided-review/scripts/practice.mjs", import.meta.url),
  );
  const run = (...args) =>
    spawnSync(process.execPath, [script, ...args], { encoding: "utf8" });

  const all = compare();
  for (const [index, name] of ["zero", "missing", "control"].entries()) {
    assert.deepEqual(compare(name), [all[index]]);
    const result = run(name);
    assert.equal(result.status, 0, result.stderr);
    const { query, base, head } = all[index];
    assert.deepEqual(result.stdout.trim().split(/\s{2,}/), [
      query || "(no limit)",
      `base=${base}`,
      `head=${head}`,
    ]);
  }
  for (const args of [["?limit=7"], ["missing", "zero"]]) {
    const result = run(...args);
    assert.equal(result.status, 1);
    assert.equal(result.stdout, "");
  }
});

test(
  "practice CLI also runs through a linked skill folder",
  { skip: process.platform === "win32" },
  async () => {
    const { mkdtemp, rm, symlink } = await import("node:fs/promises");
    const { execFileSync } = await import("node:child_process");
    const { tmpdir } = await import("node:os");
    const { join } = await import("node:path");
    const dir = await mkdtemp(join(tmpdir(), "guided-review-test-"));
    try {
      await symlink(
        new URL("../.agents/skills/guided-review/", import.meta.url),
        join(dir, "skill"),
      );
      const output = execFileSync(
        process.execPath,
        [join(dir, "skill/scripts/practice.mjs")],
        { encoding: "utf8" },
      );
      assert.match(output, /limit=5/);
    } finally {
      await rm(dir, { recursive: true, force: true });
    }
  },
);
