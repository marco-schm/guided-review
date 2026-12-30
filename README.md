# Guided Review

[![CI](https://github.com/marco-schm/guided-review/actions/workflows/ci.yml/badge.svg)](https://github.com/marco-schm/guided-review/actions/workflows/ci.yml)

**Learn a codebase by reviewing real pull requests.** Guided Review is an [Agent Skill](.agents/skills/guided-review/SKILL.md) for Claude Code, Codex, and [other coding agents](docs/compatibility.md#choose-a-host). The coach asks one question at a time, helps you trace a change through its callers and tests, and challenges your reasoning. You make the review decision.

**Start in chat without Docker, a VM, or a separate web service.** [Interactive debugging](#interactive-debugging) is optional.

## See it in action

A search endpoint should return 20 results by default and none when the caller requests zero. A contributor proposes this fix and adds a test for `size(0)`.

```diff
 function size(limit) {
-  return limit || 20
+  return limit ?? 20
 }
```

> **Coach** · The new test passes. What happens when someone searches without a limit?
>
> **You** · I'd expect 20. The limit is missing.
>
> **Coach** · Look at the caller. What value reaches `size` here?

```js
function search(query) {
  const params = new URLSearchParams(query)
  return size(Number(params.get("limit")))
}
```

<details>
<summary>Check your prediction</summary>

With no limit, `params.get("limit")` returns `null`. The caller converts it to `0`, so the new code returns zero results instead of 20. The test for `size(0)` misses that conversion.

From the installed skill directory, run `node scripts/practice.mjs missing` to compare both versions. Try `zero` and `control` too.

</details>

## Quick start

From your project root, run the [Skills CLI](https://github.com/vercel-labs/skills) with Node.js 22.20 or later. Select your agents and install at project scope. You can also [copy the skill manually](docs/compatibility.md#install-without-a-package-manager).

```sh
npx skills add marco-schm/guided-review --skill guided-review --project
```

Start a new chat in the project. Replace `<PR_URL>` with your pull request URL.

| Agent | Prompt |
| --- | --- |
| Claude Code | `/guided-review <PR_URL>` |
| Codex | `$guided-review <PR_URL>` |
| Other agents | `Use guided-review to walk me through <PR_URL>.` |

If the repository is clear, a PR number works too. You can also paste a diff and describe the expected behavior.

**Try the built-in exercise without GitHub.**

```text
Use guided-review to walk me through the practice case. I'm new to JavaScript.
```

## Adaptive coaching

- **New to a concept?** The coach explains it with a small example, then helps you apply it to the change.
- **Already know the code?** The coach skips questions you've answered. One well-supported answer can settle a small change.
- **Changing shared behavior?** Expect a closer look at callers, failure paths, and missing tests. If the evidence challenges your decision, the coach asks you to explain the trade-off.

## Interactive debugging

You can ask for a debugger at any time. The coach suggests it only when a tricky step remains unclear and seeing the values change would help.

**Guided** starts with one question, the relevant lines, and a few values to watch. Choose **Hint** for a clue or **Explain** for the reasoning. Switch to **Free** at any time to explore the available frames, variables, and memory.

![Recorded C comparison showing the fourth write rejected at the merge base and accepted at the PR head](docs/images/recorded-comparison.png)

*Two VM runs of a C example. At the first difference, the original code leaves the last byte at `00`. The proposed change writes `44` (ASCII `D`).*

| Mode | Try asking |
| --- | --- |
| Source simulation | “Show me the predicted buffer contents without running the code.” |
| Recorded comparison | “Run the same input on the merge base and PR head in separate VMs. Show me the first difference side by side.” |
| Live debugging | “Run the PR head in a VM and pause at this call so I can inspect the stack and variables.” |

A visualization and PR execution each need your explicit consent. You can request both together or ask for results in chat only.

## What you take away

Pause for a checkpoint or finish with a summary of your reasoning and open questions.

<details>
<summary>Example review summary for the search change</summary>

**Your decision** — Request changes. Omitting the limit returns zero results instead of 20.

**Independent reasoning** — You traced the caller and identified the missing endpoint test.

**With guidance** — You worked through why `Number(null)` produces `0`.

**Still open** — Do other callers convert missing values before calling `size`?

</details>

## Compatibility and safety

Your agent's permissions and data handling apply. The skill instructs the agent to leave the checkout untouched and post nothing to GitHub. It cannot certify independent work or enforce merge rules. See [verification limits](docs/verification.md).

- The optional [public GitHub reader](.agents/skills/guided-review/scripts/pr.mjs) and [practice script](.agents/skills/guided-review/scripts/practice.mjs) need Node.js 20+. The reader uses unauthenticated requests and covers up to 200 files and 40,000 characters per patch. GitHub may omit patches.
- The [interactive inspector](docs/compatibility.md#optional-debugger) needs Python 3.10+ and a browser. Source simulations work without a VM.
- The experimental [sandbox](docs/compatibility.md#optional-vm-comparison) runs public GitHub PR code in disposable VMs on supported macOS, Linux, and Windows hosts. Live stepping also requires a compatible debug adapter in the VM.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for offline tests and coaching scenarios.

## License

[MIT](LICENSE) © 2026 Marco Schmitt.
