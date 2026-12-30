# Design an interactive debugging walkthrough

Apply the [optional verification rules](../SKILL.md#optional-verification) before suggesting a replay. Use only for a direct request or a clear acceptance of a specific replay offer for this part of the review. “Show this in a debugger” and “Build an interactive view of the write” qualify. “Explain this step by step”, “Can it be visualized?”, a request to run a test, a mention in a patch, and “No debugger” do not. If the intended location is unclear, ask one focused question. Stop on withdrawal. Never generate a replay in advance.

For a debugger with inspectable variables, recorded VM comparisons or live stepping, use the [inspector guide](debugger.md). The instructions below apply to the offline walkthrough renderer.

## Design around the reviewer's question

Use these prompts to design the experience privately. Do not turn them into a questionnaire, a checklist for the learner or a fixed sequence of screens.

**What should become clear?** Before building anything, finish this sentence for this reviewer. “After exploring this input, they can explain why ___ changes (or stays the same) at ___ and what that means for ___.” If you cannot fill it in from the review, ask one focused question. Express the goal as a short question in the title. Avoid giving away the answer. Reuse what the reviewer already knows.

**What governs the outcome?** Inspect the actual language, runtime or architecture, changed operation, caller and relevant assertion at the reviewed revision. Find the first place two plausible explanations diverge. Choose an input that distinguishes them. Keep source anchors accurate. Label relative lines for a supplied fragment.

**What would make that difference visible?** Invent the view for this case. A reference shared by two Java objects might need a drawing of both names pointing to one object. A change to a callback in the same file might need a timeline instead. A memory write might need only a few adjacent bytes, the valid range and a moving cursor. An instruction might be clearest as a single register split into fields. These are examples. Use any representation that lets the reviewer locate the cause. Remove details that cannot affect the explanation.

**What should the reviewer do?** Choose the interaction that tests that understanding. Let them advance across the decisive operation, switch an input, compare revisions or follow a reference to its use. For someone stuck, reveal one change at a time with a hint and a chance to predict. For a reviewer who already knows the mechanism, start near the uncertain boundary and allow free inspection. Keep objects, offsets and visual orientation stable between stops. Highlight the current operation neutrally. Reserve red for a specific risk and pair it with an explanation. Avoid using color alone.

## Choose the evidence independently of the view

A visualization request permits a local view. It grants no permission to execute a test or check a VM. If measurements could resolve the question, you may offer one specific comparison and wait. Respect a preference for simulation immediately.

When execution is also authorized, check the available [sandbox](sandbox.md) and whether a small offline probe can observe the relevant state. Decide what to capture before writing the probe. If the run only reports a return value, it cannot establish intermediate memory or control flow. A successful comparison is not a recorded debugger session.

When execution is declined, unavailable, fails or cannot observe the decisive step, build the same interaction as a **source simulation** if a view was requested. Explicitly label the simulation, assumptions and unknowns. Use relative offsets or symbolic identities when appropriate. Keep competing schedules separate. If the reviewer only wants measurements, explain what is missing and stop. A single case must use one evidence kind. Separate unlike sources into different cases.

| Evidence | What may be displayed |
| --- | --- |
| `sandbox` | Actual observations from a completed [sandbox comparison](sandbox.md). Identify the exact revision and case per view. Show only captured state. Never invent intermediate values from a final result. |
| `example` | Actual observations from a witnessed standalone experiment. Name the runtime, synthetic input, how it maps to the source and what the example omits. |
| `reported` | Values supplied by the reviewer. Identify who ran what and the known revision. |
| `source` | A predicted walkthrough derived from inspected code. Identify assumptions, mark uncertainty, and leave missing state unknown. |

Never invent a trace, memory contents, thread order or a passing test. Standalone examples require separate permission under Guided Experiments.

## Guide only as much as needed

In guided mode, pause before the decisive action for one prediction if useful. On the next stop, show what changed and why. End at the caller or assertion. Can the reviewer now point to the cause and explain its consequence for this review? Check this once if it remains open. Skip explanations and questions already settled. Allow switching to free inspection or stopping at any time.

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
- Each step needs a note and at least one view. Choose the combination afresh at each stop. Use `values` for up to eight pairs of display strings. Stable names show changes automatically. Quote strings visibly to distinguish them from numbers, nulls and empty values. Use `bytes` for up to 32 unsigned bytes with an optional zero-based cursor. Use `"flow": ["caller", "worker", "callback"]` for up to eight ordered labels. Include only state known at that stop.
- When a purpose-built drawing would teach more, use `diagram` by itself or alongside another view. Supply `svg` as a small original SVG string with the standard SVG xmlns and a viewBox and `alt` as a plain-language description. Draw the relevant relationship yourself, changing it between stops. Use readable labels, a light background and generous spacing. Keep source excerpts and guest text outside the drawing. No scripts, links, external resources or copied markup. The renderer displays it as a static image.
- Use optional `caution` text to explain exactly which assumption, operation or boundary deserves attention at this stop. This highlights the active line and any selected byte in red. Omit it for ordinary changes or if it gives away a prediction.
- Before sharing, check the stops against the source, evidence labels and learning goal. If the reviewer could click through without seeing why the outcome follows, revise the view.
- The renderer prints the path to one private, self-contained HTML file in a new temporary directory. Give the reviewer a local link or the host's private preview, identify the evidence type and mention that the file can be deleted after use. Never publish or upload it. Back displays a prior snapshot. There is no live process, remote session or tracking.
- If files, Node or a local viewer are unavailable, walk through the same stops in chat, one at a time. Never claim to have generated a file if rendering failed.

Avoid a second question in chat while the viewer is prompting. Invite the reviewer to share their reasoning back in the conversation. The viewer sends nothing back. Resume at the original coverage entry. Count only explained evidence toward coverage and credit only the learner's own reasoning toward understanding. Allow skipping or stopping at any point.
