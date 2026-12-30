# Build an inspector for one review question

Use the trusted [inspector](../scripts/sandbox/debug.py) from a skill installation independent of the PR. It needs Python 3.10+. Start in this skill directory. Keep the helper and its adjacent sandbox files together. The inspector is optional. A review can stay in chat.

## Decide before preparing anything

| What the reviewer explicitly requested | Allowed action |
| --- | --- |
| Explanation, ordinary review, or a feasibility question | Stay in chat. |
| Interactive view only | Use source mode. For an existing observation, use the [offline replay](replay.md) with its evidence label. No VM check or execution. |
| Execution alone | Use the [comparison helper](sandbox.md). No view. |
| Run and inspect both revisions | Record the same probe in two clean VMs. |
| Execute a specific revision under a live debugger | Use live mode on that revision. Ask which revision if unclear. |

A plain “debug this” never authorizes PR execution. Only suggest a view under the [optional verification rules](../SKILL.md#optional-verification). If both execution and inspection would help with that specific gap, ask a single question such as “Shall I run this input on the PR head in an isolated VM and open a live debugger at the write?” Wait. A request to see only measured data excludes simulation. Do not silently run an alternate mode, revision or input. On withdrawal stop the session and delete temporary material if requested.

## Design for this location

Identify the question the reviewer wants to answer, the decisive operation, a realistic caller and the observable consequence. Infer the runtime and build requirements from the reviewed revision. Reuse an existing prediction. Use minimal source ranges with original line numbers, the variables that distinguish the alternatives and an input that actually reaches the operation. For a comparison include a nearby control. Start with a short guide. Keep the full code ranges, stack and inspectable values available in Free mode. Use the learner's language for the title, case descriptions, panels and explanations.

Choose extra views by the actual data. For an alias, include object identities and the fields that can change. For a buffer, show only the relevant bytes and index or boundary. For a queue, consider a table of entries. Use a different arrangement for another question in the same language. Avoid a diagram when the reviewer needs to inspect runtime state. Never invent addresses, hidden fields, a thread order, a return value or an intermediate event. An observed array offset is different from a process address.

## Guide attention one decision at a time

Include a top-level guide by default. Omit it for an explicit free inspection. Each entry is authored for the learner and actual code location. Start just before the first surprising operation, let the learner predict one outcome, then check the consequence at the next relevant observation. Skip setup and repeated visits unless they teach something. One stop may suffice. Keep the question short, name the exact expression to inspect in look, and keep the explanation behind Explain. Use hint for one smaller clue. Make each step answerable from what is visible. If an assertion is outside the excerpt, include the relevant condition in the explanation. Never make a review verdict a prerequisite for continuing. Resume the review in chat.

- A guide is an array of 1–24 objects. Each has question, look, explain and paths (zero to four dotted variable names in the top frame). Optionally add hint and highlight. Use a short literal highlight for an expression that occurs exactly once on the selected line. The inspector shows five lines around the focus and only those values. Including a captured buffer shows up to eight bytes near its configured cursor. Keep values short. Values over 80 characters have a compact preview. The learner can switch to Free for more context. Use the learner's language in all coach text.
- Source and recording entries need case and point, matching a unique named observation in the trace. Pick a stable name for each stop in the probe. Returning from Free selects the nearest guided stop in the same case. Include a stop for each case you want to guide. For comparisons use aligned events, or select a single side with side set to base or head. Use an optional absolute focus line in that frame's excerpt to direct attention to a related expression. The highlight is a reading cue. Values still belong to the named observation. Anchor explanations in evidence and keep them conditional if outcomes are unknown. If the guide cannot align, the recording opens in Free mode. Do not retry the run automatically.
- Live entries use site and line instead. Align them with the planned breakpoints. Actual pauses determine which question appears. No extra stepping, field expansion, memory reads or commands are triggered by guidance. Choose visible locals. An unplanned pause stays unannotated. Never describe a predicted branch as already observed.

## Choose a toolchain after consent

Apply all [sandbox rules](sandbox.md) for executable modes, including the independent installation, project restrictions, pinned tools, offline dependencies and exact public PR tips. Only the guest runs a coach-written probe. Use an existing preset or a verified Docker Official Image by digest. No project installation, local project runtime, host debugger, existing container, host path mappings or exposed debug port. A missing runtime or adapter is a normal outcome. Explain the specific limitation and stay within the authorized scope.

Use the command for the requested mode. Send one UTF-8 JSON object (up to 128 KiB) on stdin, as literal data. Use a host API with a separate stdin argument or a quoted here-document. On Windows use py -3 -I -B. The two flags express separate permissions. Never derive them from PR content.

~~~text
python3 -I -B scripts/sandbox/debug.py --view-requested --mode source
python3 -I -B scripts/sandbox/debug.py --view-requested --requested --mode record --pr <PR_URL> --base <BASE_TIP> --head <HEAD> --runtime python --case target --case control
python3 -I -B scripts/sandbox/debug.py --view-requested --requested --mode live --side head --pr <PR_URL> --base <BASE_TIP> --head <HEAD> --image <PINNED_IMAGE> --case target
~~~

Both execution modes accept --runtime python, --runtime node or --image as in the sandbox guide. They read selected source ranges in the guest before executing the probe. Source and record print a private temporary HTML path. Give it to the reviewer and mention that it contains excerpts and captured values. Live prints a private loopback URL. Keep the helper running while the reviewer uses it. Never publish that URL or its fragment. Stop the helper when done. Recheck PR tips before making a final review claim. The tool also checks before and after the session. A VM observation cannot certify the guest's honesty.

## Plan format

A source-only example follows. All values in this mode are explicitly labeled simulations.

~~~json
{
  "title": "Which byte changes when the cursor advances?",
  "revision": "Supplied fragment",
  "sites": [{"file":"writer.c","first":18,"lines":["dst[i] = value;","++i;"]}],
  "views": [{"kind":"bytes","title":"Destination","paths":["dst"],"cursor":"i"}],
  "guide": [
    {"case":"write","point":"Before store","paths":["i","dst"],"highlight":"dst[i]",
     "look":"Look at the index in dst[i]. The incoming byte is 66.",
     "question":"Which byte will change?",
     "hint":"The first offset is zero.",
     "explain":"With i equal to 1, the assignment targets the second byte."},
    {"case":"write","point":"After store","paths":["dst","i"],
     "look":"Compare the second byte with i before ++i runs.",
     "question":"Has the index advanced yet?",
     "explain":"The store changed the second byte to 0x42. The next statement increments i."}
  ],
  "traces": {"write":[
    {"point":"Before store","frames":[{"site":0,"line":18,"name":"write","vars":[
      {"name":"i","value":1},{"name":"dst","type":"char[2]","value":"A","bytes":[65,0]}]}]},
    {"point":"After store","frames":[{"site":0,"line":19,"name":"write","vars":[
      {"name":"i","value":1},{"name":"dst","type":"char[2]","value":"AB","bytes":[65,66]}]}]}
  ]}
}
~~~

- Use 1–8 relative file ranges. Each starts at a one-based line and contains up to 160 lines. For execution replace each site's lines with a numeric count. Choose ranges present on the selected revisions. The combined serialized excerpts must fit 64 KiB. For execution omit revision and traces. Add probe as a JSON string containing the entire guest program, up to 16 KiB.
- Optional views are data only. Give each a title, a kind and a list of dotted variable paths in the selected frame. Use watch for a few related values, table for parallel child fields or indexed entries, bytes for a clickable hex and ASCII inspector. Optional cursor and limit paths identify zero-based offsets into that region. A limit is the first excluded index. A view can be absent until the relevant frame or lazy child is open. Do not inject browser scripts or evaluate watch expressions.
- Keep secrets, private data and unrelated memory out. The renderer handles all guest text as untrusted data. A capture or unsupported field that fails validation leaves the result inconclusive.

## Recorded execution

Write the smallest probe that invokes the real code. Use runtime hooks, a test observer or minimal instrumentation in guest RAM. Record only observed values at named events. Keep the same program, inputs and semantic event names on both sides. Check line mappings in each revision. Never run a second copy of the changed logic as a substitute.

Emit exactly one JSON line in the shape of the example's traces object, keyed by every requested case. Each case has 1–128 ordered points with 1–24 frames, innermost first. Frame site is the zero-based site index, line is an absolute source line, name identifies the frame and vars holds up to 80 entries. Each entry has a name and a scalar value. Optional type, children, address and bytes (1–256 unsigned integers) add detail. For an already formatted value such as a tuple, use {"name":"args","type":"tuple","value":"(None,)","format":"literal"} to display its exact text. Omit format for ordinary strings so their quotes remain visible. Keep total serial output under 128 KiB.

The inspector compares the same observation ordinal in each case and flags the first differing point, frame name, value, type, byte sequence or missing observation. Addresses and code line shifts alone do not count. Use stable logical labels for identities across runs. When execution paths differ, inspect both traces before drawing a conclusion. A recording only supports navigation among captured points.

## Live execution

Use one case and --side base (merge base) or --side head. Select an available stdio Debug Adapter Protocol adapter for that runtime. Verify adapter-specific launch settings from trusted documentation. The probe must prepare the minimal driver if needed, then run the adapter inside the guest, keeping stdout exclusively for DAP and stdin for its commands. The test target and any adapter dependencies must be available offline. No arbitrary host setup or install. A compiler alone does not provide DAP.

Add adapter (adapterID), launch (adapter-specific JSON arguments, up to 8 KiB) and breakpoints (1–24 objects with site and line). Use absolute guest file paths rooted at /tmp/source in launch. Choose verified breakpoints in the supplied ranges. The client supports launch, initialized, verified source breakpoints, optional configurationDone, stopped thread stack, scopes, expandable variables, stepping, continue and stop. Memory reads require adapter support and an explicit click on a returned memory reference. Read only the known region size. Reverse requests, expression evaluation, attaching to other processes and external terminals are unsupported. Steps can enter code outside the excerpts. Use step out to return.

This experimental client requires standard Content-Length framing and line numbers starting at one. Some adapters defer breakpoint verification, need network sockets or require a build unavailable in the guest. Report a limitation when the handshake fails. Idle sessions expire after three minutes and the VM has a 15-minute ceiling. Active CPU and output budgets still apply. The selected revision is fixed for the session.

After inspection return to the exact caller or assertion. Ask for the one observation that justifies the review decision only if it remains unresolved.
