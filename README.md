# Guided Review

[![CI](https://github.com/marco-schm/guided-review/actions/workflows/ci.yml/badge.svg)](https://github.com/marco-schm/guided-review/actions/workflows/ci.yml)

**Learn a codebase by reviewing a pull request yourself.** Guided Review is an [Agent Skill](.agents/skills/guided-review/SKILL.md) for Claude Code, Codex, and [other coding agents](docs/compatibility.md). It asks one question at a time, helps you trace changes through callers and tests, and leaves the review decision to you.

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

With no limit, `params.get("limit")` returns `null`. Converting it to a number produces `0`. The new code now returns zero results for a search that should return 20. The test for `size(0)` never exercises the conversion in the caller. A test of the search endpoint with no limit would catch the regression.

</details>

## Get started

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

A PR number also works when the repository is clear. If your agent cannot access the PR, paste the diff and describe the expected behavior.

**Try it without GitHub** using the built-in exercise.

```text
Use guided-review to walk me through the practice case. I'm new to JavaScript.
```

## During a review

- **Set the pace.** Ask for a hint or a shorter explanation. One well-supported answer can settle a small change. For larger changes, the coach checks for missed callers and failure paths before wrapping up.
- **Compare real revisions.** Ask “Run this case on both versions in the sandbox.” The coach chooses a toolchain for the code, writes a focused test and runs it in two disposable VMs. See [supported environments](docs/compatibility.md#optional-vm-comparison).
- **Inspect a tricky step.** Ask “Show me the buffer and cursor at this write.” For a measured comparison, ask “Run both revisions in VMs and show where the values first differ.” To step through one revision, ask “Run the head in a VM and open a live debugger at this call.” The [inspector](.agents/skills/guided-review/references/debugger.md) adapts to your question and available tools.
- **Test a prediction.** Explore a runtime detail with a small, isolated example. For the exercise above, run `node scripts/practice.mjs missing` from the installed skill folder. Try `zero` or `control` for comparison.
- **Explain your decision.** If your conclusion conflicts with the evidence, the coach asks what justifies the trade-off. You can keep your decision.
- **Pause or finish.** Ask for a checkpoint to resume later. The final summary separates what you checked, what you explained independently, and what remains open.

## Access and limits

The coaching conversation runs in your existing agent. Its permissions and data handling apply. The skill instructs it to leave the checkout untouched and post nothing to GitHub. It cannot certify independent work or enforce merge rules. See [verification limits](docs/verification.md).

A visualization and running PR code each need explicit consent. Source simulations are labeled. The experimental [sandbox](.agents/skills/guided-review/references/sandbox.md) runs public PR code only inside disposable VMs. Live stepping requires a compatible debugger inside the guest. If tools are missing, the review continues in chat.

The optional [public GitHub reader](.agents/skills/guided-review/scripts/pr.mjs) and [practice script](.agents/skills/guided-review/scripts/practice.mjs) require Node.js 20 or later. The reader uses unauthenticated requests and can inspect up to 200 files and 40,000 characters per patch. GitHub may omit patches.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for offline tests and coaching scenarios.

## License

[MIT](LICENSE) © 2026 Marco Schmitt.
