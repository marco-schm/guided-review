# Guided Review

[![CI](https://github.com/marco-schm/guided-review/actions/workflows/ci.yml/badge.svg)](https://github.com/marco-schm/guided-review/actions/workflows/ci.yml)

Learn a codebase by reviewing a real pull request yourself. Guided Review is a repository-local [Agent Skill](.agents/skills/guided-review/SKILL.md) that works in your existing chat. It asks one question at a time, checks your reasoning against the code, and leaves the decision to you.

## Install in your project

Run the [Skills CLI](https://github.com/vercel-labs/skills) from the root of the repository where you review code. Select the coding agents you use.

```sh
npx skills add marco-schm/guided-review --skill guided-review --project
```

For a team using Claude Code and Codex, you can select both directly.

```sh
npx skills add marco-schm/guided-review --skill guided-review --project --agent claude-code codex
```

Start a new chat in the target project. The [compatibility guide](docs/compatibility.md) covers manual installation, Windows, other agents, and a fallback for chat tools without skill discovery.

## Start a review

Replace `<PR_URL>` with the pull request you want to review. A PR number also works when the repository is unambiguous.

**Claude Code**

```text
/guided-review <PR_URL>
```

**Codex**

```text
$guided-review <PR_URL>
```

**Other agents**

```text
Use the guided-review skill to help me review <PR_URL> myself.
```

If the agent cannot read the PR, paste the diff and describe the intended behavior. The coach will flag any missing context.

### Try it without a pull request

Open a clone of this repository or a project with the skill installed. The built-in exercise needs no GitHub access.

```text
Use guided-review to walk me through the practice case. I know Java but I'm new to JavaScript.
```

## What a session looks like

In the practice PR, the search API should respect an explicit limit of zero and return 20 results when the parameter is missing. The proposed change looks small.

```diff
 function size(limit) {
-  return limit || 20
+  return limit ?? 20
 }
```

> **Coach** · What does the old function return for `size(0)`?
>
> **You** · 20. JavaScript treats zero as falsy, so the expression falls back to 20.
>
> **Coach** · Now look at the caller in `src/search.js`. What value reaches `size` when the URL has no `limit` parameter?

The coach follows your reasoning into the caller, compares your prediction with the available evidence, and helps you decide whether the test covers the behavior users rely on.

| Change | Where the coach spends time |
| --- | --- |
| A typo in a guide | Check the wording against the interface. One supported judgment may be enough. |
| A change to a return value | Follow a concrete input through the caller and inspect the assertion. |
| A one-line change to a shared default | Identify affected callers and examine what could go wrong for existing users. |

If you get stuck, ask for a hint or an explanation. The coach teaches the missing concept and returns to the code. If you have already explained the relevant behavior and justified your decision, it wraps up without another quiz.

### Review Coverage

The coach tracks which behaviors you have checked together. Suppose a change updates both manual saves and background saves to use the same helper. A successful manual save can still leave a question open. What happens if a background save finishes after a newer edit? The coach follows that path even if you have already offered a verdict. One explanation can cover both paths if it accounts for both outcomes.

Ask for a **checkpoint** to resume later. You can also narrow the review or skip a topic. For changes with several paths, the summary lists what you checked and what remains open separately from what you explained independently or with help.

### Final Coverage Audit

Before wrapping up, the coach revisits the original diff and compares it with the conversation. For example, a new parameter in the middle of a constructor can shift the values passed by existing callers. If you have only discussed the updated call site, the coach can ask what happens to an older positional call. Skipped topics and missing evidence stay visible in the summary.

### Guided Experiments

When a runtime detail matters, the coach can help you predict a result, try a small standalone example and apply the observation to the code under review. You can run the example yourself, ask for a demonstration where permitted, or work through it on paper.

In the catalog exercise, predict what the old and new implementations return when the URL omits the limit. From the installed skill folder, run just that case with Node.js 20 or later.

```sh
node scripts/practice.mjs missing
```

Compare the values with your prediction. Would the proposed test for `size(0)` detect a change for users who supply no limit? The `zero` and `control` cases let you check an explicit zero and an ordinary positive limit separately.

### Review Decision Challenge

If your decision conflicts with the evidence, the coach asks one question about the trade-off. Suppose you approve because the tests pass, but you just traced a case where an edit can be lost. The coach points out the gap in the tests and asks what makes it reasonable to merge before a fix. If you want to block a change over a formatting preference, it asks which requirement makes that necessary.

You can keep your decision. The coach records any unresolved concern separately. It can ask about a new finding without reopening a trade-off you already discussed.

## Requirements and limits

- **Chat.** The skill itself needs no separate server, package dependencies, or API key. Your agent's normal permissions and data handling apply.
- **PR access.** The coach uses an available read-only integration. Its optional [public GitHub reader](.agents/skills/guided-review/scripts/pr.mjs) needs Node.js 20+ and uses unauthenticated requests. It indexes up to 200 files and returns up to 40,000 characters for a selected patch. GitHub may omit patch content. The reader checks the base and head revisions for changes.
- **Execution.** The coach is instructed to leave the checkout untouched, avoid running PR code, and post nothing to GitHub. Experiments use synthetic inputs in isolation. The optional [practice script](.agents/skills/guided-review/scripts/practice.mjs) only runs fixed examples. An experiment can explain a mechanism while the PR itself remains untested.
- **Trust.** The summary records reasoning visible in the conversation. It cannot certify independent work or enforce merge rules. See [verification limits](docs/verification.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the offline tests and example conversations to use when changing the coaching behavior.

## License

[MIT](LICENSE) © 2026 Marco Schmitt. The portable skill folder includes its own copy of the license.
