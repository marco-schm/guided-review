// Render a reviewer-requested walkthrough. All lesson content is inert data.
import { createHash } from "node:crypto";
import { existsSync, realpathSync } from "node:fs";
import { mkdtemp, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { pathToFileURL } from "node:url";

const maxBytes = 128 * 1024;
const text = (value) => typeof value === "string" && value.trim().length > 0;
const list = (value, max) =>
  Array.isArray(value) && value.length > 0 && value.length <= max;
const index = (n, length) => Number.isInteger(n) && n >= 0 && n < length;

function check(ok, message) {
  if (!ok) throw Error(message);
}

function validate(lesson) {
  check(
    text(lesson?.title) && text(lesson.revision),
    "Supply title and revision.",
  );
  check(
    list(lesson.sites, 12) && list(lesson.cases, 6),
    "Supply sites and cases.",
  );
  for (const site of lesson.sites) {
    check(
      text(site?.file) &&
        Number.isSafeInteger(site.first) &&
        site.first > 0 &&
        list(site.lines, 20) &&
        site.lines.every(
          (line) => typeof line === "string" && !/[\r\n]/.test(line),
        ),
      "Each site needs a file, first line number and up to 20 individual source lines.",
    );
  }
  for (const [caseIndex, run] of lesson.cases.entries()) {
    check(
      text(run?.name) &&
        text(run.context) &&
        ["sandbox", "example", "reported", "source"].includes(run.evidence),
      "Specify a case name, context and evidence (sandbox, example, reported or source).",
    );
    check(
      list(run.steps, 24) && run.steps.length >= 2,
      "Use 2–24 steps per case.",
    );
    for (const [i, step] of run.steps.entries()) {
      const where = "Step " + (i + 1) + " in case " + (caseIndex + 1);
      check(
        index(step?.site, lesson.sites.length),
        where + " has an invalid site.",
      );
      const site = lesson.sites[step.site];
      check(
        Number.isSafeInteger(step.line) &&
          index(step.line - site.first, site.lines.length) &&
          ["before", "after"].includes(step.phase),
        where + " needs a line within the excerpt and a before/after phase.",
      );
      check(text(step.note), where + " needs an observation.");
      if (step.ask !== undefined)
        check(text(step.ask), where + " needs a question.");
      if (step.hint !== undefined)
        check(
          text(step.hint) && text(step.ask),
          where + " needs a question for the hint.",
        );
      const { values, bytes, flow, diagram, caution } = step;
      check(values || bytes || flow || diagram, where + " needs a state view.");
      if (caution !== undefined)
        check(text(caution), where + " needs a reason for highlighting a risk.");
      if (diagram !== undefined) {
        const svg = diagram?.svg;
        check(
          text(diagram?.alt) && text(svg) &&
            /^<svg\s[^>]*\bxmlns=["']http:\/\/www\.w3\.org\/2000\/svg["']/.test(svg) &&
            /^<svg\s[^>]*\bviewBox=["']/.test(svg) && /<\/svg>\s*$/.test(svg) &&
            !/<[!?]|<(?:script|foreignObject|image|style|animate\w*|set|a|use)\b|\b(?:href|on\w+)\s*=|url\s*\(/i.test(svg),
          where + " needs an accessible, self-contained static SVG diagram.",
        );
      }
      if (values !== undefined) {
        check(
          list(values, 8) &&
            values.every(
              (pair) =>
                Array.isArray(pair) && pair.length === 2 && pair.every(text),
            ),
          where + " needs [name, display value] pairs.",
        );
      }
      if (flow !== undefined) {
        check(
          list(flow, 8) && flow.every(text),
          where + " needs a short flow.",
        );
      }
      if (bytes !== undefined) {
        check(
          text(bytes?.name) &&
            list(bytes.data, 32) &&
            bytes.data.every((byte) => index(byte, 256)) &&
            (bytes.cursor === undefined ||
              index(bytes.cursor, bytes.data.length)),
          where + " needs 1–32 bytes and an optional cursor within that range.",
        );
      }
    }
  }
}

export async function renderReplay(lesson) {
  validate(lesson);
  const json = JSON.stringify(lesson);
  check(Buffer.byteLength(json) <= maxBytes, "Keep the replay under 128 KiB.");
  const page = await readFile(
    new URL("./replay.html", import.meta.url),
    "utf8",
  );
  const script = page.match(/<script>([\s\S]*?)<\/script>/)[1];
  const hash = createHash("sha256")
    .update(script.replaceAll("\r\n", "\n"))
    .digest("base64");
  // Keep even closing script tags and replacement patterns in excerpts literal.
  return page
    .replace("SCRIPT_HASH", hash)
    .replace("LESSON_JSON", () => json.replaceAll("<", "\\u003c"));
}

async function main() {
  check(
    process.argv.length === 3 && process.argv[2] === "--requested",
    "Only after an explicit reviewer request: node replay.mjs --requested < lesson.json",
  );
  let size = 0;
  const chunks = [];
  for await (const chunk of process.stdin) {
    size += chunk.length;
    check(size <= maxBytes, "Keep the replay under 128 KiB.");
    chunks.push(chunk);
  }
  let lesson;
  try {
    lesson = JSON.parse(Buffer.concat(chunks).toString());
  } catch {
    throw Error("Expected one JSON lesson on stdin.");
  }
  const page = await renderReplay(lesson);
  const temp = realpathSync(tmpdir());
  for (let dir = temp; ; dir = dirname(dir)) {
    check(
      !existsSync(join(dir, ".git")),
      "Choose a temp directory outside the checkout.",
    );
    if (dir === dirname(dir)) break;
  }
  const folder = await mkdtemp(join(temp, "guided-review-"));
  const path = join(folder, "replay.html");
  await writeFile(path, page, { flag: "wx", mode: 0o600 });
  console.log(path);
}

if (
  process.argv[1] &&
  existsSync(process.argv[1]) &&
  pathToFileURL(realpathSync(process.argv[1])).href === import.meta.url
) {
  main().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
