# Guided Review

[![CI](https://github.com/marco-schm/guided-review/actions/workflows/ci.yml/badge.svg)](https://github.com/marco-schm/guided-review/actions/workflows/ci.yml)

Learn a codebase by reviewing a real pull request yourself. Guided Review is a repository-local [Agent Skill](.agents/skills/guided-review/SKILL.md) that works in your existing chat. It asks one question at a time, checks your reasoning against the code, and leaves the decision to you.

## Try it in Codex

Clone this repository and open it in a new Codex session.

```sh
git clone https://github.com/marco-schm/guided-review.git
cd guided-review
```

Start with the built-in exercise. It needs no GitHub access.

```text
$guided-review Walk me through the practice PR. I know Java but I'm new to JavaScript.
```

Or review an existing PR by URL.

```text
$guided-review Help me review https://github.com/pallets/flask/pull/6168
```

Inside the target repository, you can also use a PR number. If the agent cannot read the PR, paste a diff and describe the intended behavior. The coach will flag any missing context.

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

Ask for a **checkpoint** to resume later. The final summary separates what you established, what the coach explained, and what remains uncertain.

## Add it to your project

Copy the entire [guided-review folder](.agents/skills/guided-review) into `.agents/skills/` at the root of your repository. Keep the scripts and references alongside `SKILL.md`.

From the root of this clone on macOS or Linux, replace the target path and run the following. The final `mkdir` prevents overwriting an existing installation.

```sh
target="/path/to/your/repository"
skill=".agents/skills/guided-review"
test -d "$target" &&
  mkdir -p "$target/.agents/skills" &&
  mkdir "$target/$skill" &&
  cp -R "$skill/." "$target/$skill/"
```

Start a new session in the target repository. To share the skill with other contributors, include that folder in version control.

## Requirements and limits

- **Chat.** Use an agent that supports repository-local skills. No separate server, package installation, or API key is required by the skill. Your agent's normal permissions and data handling apply.
- **PR access.** The coach uses an available read-only integration. Its optional [public GitHub reader](.agents/skills/guided-review/scripts/pr.mjs) needs Node.js 20+ and uses unauthenticated requests. It indexes up to 200 files and returns up to 40,000 characters for a selected patch. GitHub may omit patch content. The reader checks the base and head revisions for changes.
- **Execution.** The coach is instructed to leave the checkout untouched, avoid running PR code, and post nothing to GitHub. The optional [practice script](.agents/skills/guided-review/scripts/practice.mjs) only runs the bundled example.
- **Trust.** The summary records reasoning visible in the conversation. It cannot certify independent work or enforce merge rules. See [verification limits](docs/verification.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the offline tests and example conversations to use when changing the coaching behavior.
