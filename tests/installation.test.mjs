import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import {
  cp,
  lstat,
  mkdtemp,
  readFile,
  realpath,
  rm,
  stat,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import test from "node:test";

const source = new URL("../.agents/skills/guided-review/", import.meta.url);
const alias = new URL("../.claude/skills/guided-review", import.meta.url);

test("the Claude Code entry points to the canonical skill", async (t) => {
  const entry = await lstat(alias);
  if (entry.isFile()) {
    // Git with core.symlinks=false checks out the link target as text.
    assert.equal(await readFile(alias, "utf8"), "../../.agents/skills/guided-review");
    t.skip("Checkout does not preserve symlinks. Use the copy installation.");
    return;
  }
  assert.ok(entry.isSymbolicLink());
  assert.equal(await realpath(alias), await realpath(source));
});

for (const host of [".agents", ".claude", ".github", ".gemini", ".cline"]) {
  test(`standalone installation under ${host}/skills`, async () => {
    const root = await mkdtemp(join(tmpdir(), "guided review "));
    const installed = join(root, host, "skills", "guided-review");
    try {
      await cp(source, installed, { recursive: true });
      const skill = await readFile(join(installed, "SKILL.md"), "utf8");
      for (const [, link] of skill.matchAll(/\]\(([^)]+)\)/g)) {
        if (link.startsWith("https://")) continue;
        const file = await stat(join(installed, link));
        assert.ok(file.isFile(), link);
      }
      assert.equal(
        await readFile(join(installed, "LICENSE"), "utf8"),
        await readFile(new URL("../LICENSE", import.meta.url), "utf8"),
      );

      const output = execFileSync(process.execPath, ["practice.mjs"], {
        cwd: join(installed, "scripts"),
        encoding: "utf8",
      });
      assert.match(output, /limit=0/);

      const replay = pathToFileURL(join(installed, "scripts", "replay.mjs"));
      const { renderReplay } = await import(replay.href);
      const step = {
        site: 0,
        line: 42,
        note: "Inspect the call.",
        flow: ["caller", "worker"],
      };
      const html = await renderReplay({
        title: "Worker handoff",
        revision: "fragment",
        sites: [{ file: "work.py", first: 42, lines: ["worker()"] }],
        cases: [
          {
            name: "One task",
            evidence: "source",
            context: "Predicted from the supplied fragment",
            steps: [
              { ...step, phase: "before" },
              { ...step, phase: "after" },
            ],
          },
        ],
      });
      assert.match(html, /Worker handoff/);

      for (const name of ["compare.py", "backend.py", "ramdisk.py", "guest.py",
        "init.sh", "boot.swift", "guest.plist", "inspection.py", "debug.py",
        "dap.py", "inspector.html", "inspector.js"]) {
        assert.ok((await stat(join(installed, "scripts", "sandbox", name))).isFile());
      }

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
}
