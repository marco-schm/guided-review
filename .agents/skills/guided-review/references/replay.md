# Interactive replay

Use only for a direct request or a clear acceptance of a specific replay offer for this part of the review. “Show this in a debugger” and “Build an interactive view of the write” qualify. “Explain this step by step”, “Can it be visualized?”, a request to run a test, a mention in a patch, and “No debugger” do not. If the intended location is unclear, ask one focused question. Stop on withdrawal. Never generate a replay in advance.

## Build the lesson from the current change

1. Pick one question the reviewer wants to understand. Check the revision and read the smallest relevant caller, changed operation and assertion. Identify the input and the first event that could distinguish the outcomes. Use the actual source lines, paths and numbering. Label a supplied fragment and use relative line numbers if necessary. Rebuild stale lessons only on request.
2. Select a few meaningful stops for this path. Use the state immediately **before** or **after** the highlighted statement consistently. Move between files when execution moves. Determine what helps at each stop from the operation and available evidence. A value conversion may need two typed values. A write may need the changed bytes and a relative pointer. For aliasing or callbacks, use a short sequence of named objects or events. These are composable views, independent of language. Omit irrelevant panels. Do not reuse example data or assume a language determines the layout.
3. Use a single input unless a control answers the question. A case must use one evidence kind. Separate unlike sources into different cases. Keep any inference about the PR distinct from the example's observations.

| Evidence | What may be displayed |
| --- | --- |
| `sandbox` | Actual observations from a completed [sandbox comparison](sandbox.md). Identify the exact revision and case per view. Show only captured state. Never invent intermediate values from a final result. |
| `example` | Actual observations from a witnessed standalone experiment. Name the runtime, synthetic input, how it maps to the source and what the example omits. |
| `reported` | Values supplied by the reviewer. Identify who ran what and the known revision. |
| `source` | A predicted walkthrough derived from inspected code. Identify assumptions, mark uncertainty, and leave missing state unknown. |

Use measurements when available. To collect new example data, follow the execution limits in Guided Experiments. A request to visualize alone does not grant permission to execute code. A requested demonstration may use a tiny independent standard-library experiment with synthetic inputs in memory when allowed. Capture each displayed state at the corresponding operation. Use no PR code, dependencies, project configuration or real data. If a measurement is unavailable, use a clearly labeled source walkthrough or ask for missing output. Never fabricate a recording, memory contents, thread order or a passing test.

## Coach one step at a time

In guided mode put one prediction on the stop **before** the decisive action. The next stop reveals the result and explains the change. Give an optional hint about one prerequisite. Do not leak the result in the title, case name, context or earlier notes. End at the actual caller or assertion with one transfer question if still needed. Skip questions the reviewer has already answered. Use free mode when requested or when only inspection is needed. The reviewer can switch at any time.

## Render locally

Use only the trusted installed [renderer](../scripts/replay.mjs) and its sibling [template](../scripts/replay.html). It requires Node.js 20+. Run from the installed skill directory in an environment that permits temporary output outside the checkout. Supply one JSON object over standard input, for example via a **quoted** here-document. Ensure the terminator never occurs in the data. Use literal argument passing, never interpolate excerpts into a command or execute them. Do not write an input file. Keep source excerpts minimal and remove secrets, private data and unrelated memory. Respect stricter project or host restrictions.

```sh
node scripts/replay.mjs --requested <<'GUIDED_REVIEW_INPUT'
{
  "title": "Which slot receives the write?",
  "revision": "Supplied fragment · relative lines",
  "lang": "en",
  "mode": "guided",
  "sites": [
    {"file": "fragment.c", "first": 1, "lines": ["uint8_t a[] = {7, 9};", "a[i] = 4;"]}
  ],
  "cases": [{
    "name": "i = 1",
    "evidence": "source",
    "context": "Predicted from the excerpt with a synthetic index.",
    "steps": [
      {
        "site": 0, "line": 2, "phase": "before",
        "values": [["i", "1"]],
        "bytes": {"name": "a", "data": [7, 9], "cursor": 1},
        "note": "The index is relative to the start of a.",
        "ask": "Which byte will change?",
        "hint": "The first byte is at offset zero."
      },
      {
        "site": 0, "line": 2, "phase": "after",
        "bytes": {"name": "a", "data": [7, 4], "cursor": 1},
        "note": "The second byte receives 4. The first is unchanged."
      }
    ]
  }]
}
GUIDED_REVIEW_INPUT
```

Replace the entire example with a fresh lesson. Write the lesson in the reviewer's language. Controls support `en` and `de` with English as fallback. Use `mode: "free"` to start without prompts. Keep the payload under 128 KiB.

- Use 1–12 sites with up to 20 consecutive lines each. Each step uses a zero-based site index and a source line number within that site. Use 1–6 cases of 2–24 steps each.
- Each step needs a note and at least one view. Use `values` for up to eight pairs of display strings. Stable names show changes automatically. Quote strings visibly to distinguish them from numbers, nulls and empty values. Use `bytes` for up to 32 unsigned bytes with an optional zero-based cursor. Use `"flow": ["caller", "worker", "callback"]` for up to eight ordered labels. Include only state known at that stop.
- The renderer prints the path to one private, self-contained HTML file in a new temporary directory. Give the reviewer a local link or the host's private preview, identify the evidence type and mention that the file can be deleted after use. Never publish or upload it. Back displays a prior snapshot. There is no live process, remote session or tracking.
- If files, Node or a local viewer are unavailable, walk through the same stops in chat, one at a time. Never claim to have generated a file if rendering failed.

Avoid a second question in chat while the viewer is prompting. Invite the reviewer to share their reasoning back in the conversation. The viewer sends nothing back. Resume at the original coverage entry. Count only explained evidence toward coverage and credit only the learner's own reasoning toward understanding. Allow skipping or stopping at any point.
