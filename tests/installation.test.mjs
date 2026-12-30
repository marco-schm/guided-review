import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { cp, mkdtemp, readFile, rm, stat } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import test from "node:test";

const source = new URL("../.agents/skills/guided-review/", import.meta.url);

test("the skill works when copied into an unrelated project", async () => {
  const root = await mkdtemp(join(tmpdir(), "guided review "));
  const installed = join(root, ".agents", "skills", "guided-review");
  try {
    await cp(source, installed, { recursive: true });
    const skill = await readFile(join(installed, "SKILL.md"), "utf8");
    for (const [, link] of skill.matchAll(/\]\(([^)]+)\)/g)) {
      if (link.startsWith("https://")) continue;
      const file = await stat(join(installed, link));
      assert.ok(file.isFile(), link);
    }

    const output = execFileSync(process.execPath, ["practice.mjs"], {
      cwd: join(installed, "scripts"),
      encoding: "utf8",
    });
    assert.match(output, /limit=0/);

    const reader = pathToFileURL(join(installed, "scripts", "pr.mjs"));
    const { parsePR } = await import(reader.href);
    assert.equal(
      parsePR("https://github.com/acme/demo/pull/42"),
      "acme/demo/pulls/42",
    );
  } finally {
    await rm(root, { recursive: true, force: true });
  }
});
