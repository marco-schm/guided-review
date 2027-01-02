import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import {
  mkdir,
  mkdtemp,
  readFile,
  readdir,
  realpath,
  rm,
  stat,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { renderReplay } from "../.agents/skills/guided-review/scripts/replay.mjs";

const skill = new URL("../.agents/skills/guided-review/", import.meta.url);
const script = fileURLToPath(new URL("scripts/replay.mjs", skill));
const guide = (
  await readFile(new URL("references/replay.md", skill), "utf8")
).replaceAll("\r\n", "\n");
const example = JSON.parse(
  guide.split("<<'GUIDED_REVIEW_INPUT'\n")[1].split("\nGUIDED_REVIEW_INPUT")[0],
);

function payload(html) {
  return JSON.parse(html.match(/id="lesson">([\s\S]*?)<\/script>/)[1]);
}

async function tempDir(t) {
  const dir = await mkdtemp(join(tmpdir(), "replay tests "));
  t.after(() => rm(dir, { recursive: true, force: true }));
  return dir;
}

function run(dir, args, input = JSON.stringify(example)) {
  return spawnSync(process.execPath, [script, ...args], {
    encoding: "utf8",
    input,
    env: { ...process.env, TMPDIR: dir, TMP: dir, TEMP: dir },
  });
}

test("no replay without the dedicated request flag, even with valid input", async (t) => {
  const dir = await tempDir(t);
  for (const args of [[], ["--auto"], ["--requested", "output.html"]]) {
    const result = run(dir, args);
    assert.equal(result.status, 1);
    assert.match(result.stderr, /explicit reviewer request/);
    assert.equal(result.stdout, "");
  }
  assert.deepEqual(await readdir(dir), []);
});

test("the documented lesson renders once per request in a private temporary directory", async (t) => {
  const dir = await tempDir(t);
  for (let i = 1; i <= 2; i++) {
    const result = run(dir, ["--requested"]);
    assert.equal(result.status, 0, result.stderr);
    const path = result.stdout.trim();
    assert.equal(dirname(dirname(path)), await realpath(dir));
    assert.equal((await readdir(dir)).length, i);
    if (process.platform !== "win32")
      assert.equal((await stat(path)).mode & 0o077, 0);
    assert.deepEqual(payload(await readFile(path, "utf8")), example);
  }
});

test("reject malformed or oversized input and temp paths in a checkout before writing", async (t) => {
  const dir = await tempDir(t);
  for (const input of ["private text", " ".repeat(131073)]) {
    const result = run(dir, ["--requested"], input);
    assert.equal(result.status, 1);
    assert.doesNotMatch(result.stderr, /private text/);
  }
  assert.deepEqual(await readdir(dir), []);
  await mkdir(join(dir, ".git"));
  const result = run(dir, ["--requested"]);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /outside the checkout/);
  assert.deepEqual(await readdir(dir), [".git"]);
});

test("new sites, inputs and observations stay data, including literal markup", async () => {
  const literal = "</script><script>unexpected()</script> $& $' <text>";
  const lesson = structuredClone(example);
  lesson.sites.push({ file: "calls.py", first: 23, lines: [literal] });
  lesson.cases.push({
    name: "shared stream",
    evidence: "reported",
    context: "Output supplied by the reviewer",
    steps: [
      {
        site: 1,
        line: 23,
        phase: "before",
        flow: ["caller", "sink"],
        note: literal,
      },
      {
        site: 1,
        line: 23,
        phase: "after",
        values: [["sink", literal]],
        note: "Done",
      },
    ],
  });
  const html = await renderReplay(lesson);
  assert.deepEqual(payload(html), lesson);
  assert.equal(html.includes(literal), false);
  assert.equal(html.match(/<script/g).length, 2);
  const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const hash = createHash("sha256")
    .update(script.replaceAll("\r\n", "\n"))
    .digest("base64");
  assert.ok(
    html.includes("default-src 'none'; script-src 'sha256-" + hash + "'"),
  );
});

test("a requested replay can label reported values separately", async () => {
  const lesson = structuredClone(example);
  lesson.cases[0].evidence = "reported";
  lesson.cases[0].context = "CI log at head, case one";
  const page = await renderReplay(lesson);
  assert.deepEqual(payload(page), lesson);
  assert.match(page, /Reported values/);
});

test("incomplete evidence, invalid source anchors and impossible bytes are rejected", async () => {
  for (const fields of [
    { site: 4 },
    { line: 99 },
    { phase: "during" },
    { bytes: { name: "a", data: [256] } },
    { bytes: { name: "a", data: [1], cursor: 1 } },
    { values: [["x", null]] },
    { values: undefined, bytes: undefined },
    { flow: [] },
  ]) {
    const lesson = structuredClone(example);
    Object.assign(lesson.cases[0].steps[0], fields);
    await assert.rejects(renderReplay(lesson), /Step 1/);
  }
  for (const fields of [{ evidence: "live" }, { evidence: "sandbox" }, { evidence: "example" }, { context: "" }, { steps: [] }]) {
    const lesson = structuredClone(example);
    Object.assign(lesson.cases[0], fields);
    await assert.rejects(renderReplay(lesson));
  }
});

test("a custom diagram can replace the standard panels and flag one risky stop", async () => {
  const lesson = structuredClone(example);
  const step = lesson.cases[0].steps[1];
  delete step.bytes;
  step.diagram = {
    alt: "Two references share a buffer",
    svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 90 40"><text x="5" y="20">A → B</text></svg>',
  };
  step.caution = "The write also affects the caller.";
  const page = await renderReplay(lesson);
  assert.deepEqual(payload(page), lesson);
  assert.equal(page.includes("<svg"), false);
  assert.ok(page.includes("img-src data:"));
  for (const fields of [
    { caution: "" },
    { diagram: { ...step.diagram, alt: "" } },
    { diagram: { ...step.diagram, svg: "<html></html>" } },
    { diagram: { ...step.diagram, svg: step.diagram.svg.replace("<text", "<image") } },
  ]) {
    const invalid = structuredClone(lesson);
    Object.assign(invalid.cases[0].steps[1], fields);
    await assert.rejects(renderReplay(invalid), /Step 2/);
  }
});
