# Guided Review

[![CI](https://github.com/marco-schm/guided-review/actions/workflows/ci.yml/badge.svg)](https://github.com/marco-schm/guided-review/actions/workflows/ci.yml)

**Learn a codebase by reviewing real pull requests.** Guided Review is an [Agent Skill](.agents/skills/guided-review/SKILL.md) for Claude Code, Codex, and [other coding agents](docs/compatibility.md#choose-a-host). The coach asks one question at a time, helps you trace a change through its callers and tests, and challenges your reasoning. You make the review decision.

**The review happens in chat, by reading code.** The skill never runs the pull request and needs no Docker, VM, or separate web service.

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
> **Coach** · That’s wrong. The caller passes zero to `size`, so the endpoint returns no results. Which expression turns a missing limit into zero?

```js
function search(query) {
  const params = new URLSearchParams(query)
  return size(Number(params.get("limit")))
}
```

<details>
<summary>Trace the conversion</summary>

With no limit, `params.get("limit")` returns `null`. The caller converts it to `0`, so the new code returns zero results instead of 20. The test for `size(0)` misses that conversion.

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

## Interactive walkthrough

When a step is hard to follow, you can ask for a local page that walks through the source and shows how values change. The coach suggests one only if a tricky step remains unclear.

> “Show me the predicted buffer contents before and after this write.”

**Guided** pauses for your prediction. **Free** lets you browse the steps. The values are derived from the source or from results you supply, and each case is labeled accordingly. No code runs.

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

Your agent's permissions and data handling apply. The skill instructs the agent to run no PR code, tests, or builds, leave the checkout untouched, and post nothing to GitHub. Runtime behavior stays a prediction unless you supply results from your own run or CI. The skill cannot certify independent work or enforce merge rules. See [verification limits](docs/verification.md).

- The optional [public GitHub reader](.agents/skills/guided-review/scripts/pr.mjs) needs Node.js 20+. It uses unauthenticated requests and covers up to 200 files and 40,000 characters per patch. GitHub may omit patches.
- The optional [walkthrough](docs/compatibility.md#optional-walkthrough) needs Node.js 20+ and a browser. It creates a private local HTML file.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for offline tests and coaching scenarios.

## License

[MIT](LICENSE) © 2026 Marco Schmitt.
