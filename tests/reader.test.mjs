import test from "node:test";
import assert from "node:assert/strict";
import {
  parsePR,
  snapshot,
} from "../.agents/skills/guided-review/scripts/pr.mjs";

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
