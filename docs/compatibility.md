# Using Guided Review across agents

Guided Review follows the [Agent Skills specification](https://agentskills.io/specification). The [skill directory](../.agents/skills/guided-review) contains the instructions, the MIT license, a practice case, optional helpers, and optional Codex UI metadata. The coaching conversation does not depend on a particular model or CLI.

## Choose a host

Install the skill in the repository where you review changes. Try the invocation below, replacing `<PR_URL>` with your own link. For agents that select skills automatically, try “Use guided-review to help me review this pull request myself.”

| Host | Project directory for the skill | How to start |
| --- | --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/guided-review/` | `/guided-review <PR_URL>` |
| [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/guided-review/` | `$guided-review <PR_URL>` |
| [GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) | `.agents/skills/guided-review/` or `.github/skills/guided-review/` | Ask by name. Check CLI discovery with `copilot skill list`. |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `.agents/skills/guided-review/` or `.gemini/skills/guided-review/` | Ask by name. Check discovery with `gemini skills list --all`. |
| [OpenCode](https://opencode.ai/docs/skills/) | `.agents/skills/guided-review/` | Ask by name. |
| [Kimi Code](https://moonshotai.github.io/kimi-code/en/customization/skills.html) | `.agents/skills/guided-review/` | Select the skill from the slash menu. |
| [Cline](https://docs.cline.bot/customization/skills) | `.cline/skills/guided-review/` or `.claude/skills/guided-review/` | Ask by name. |

For Cursor, Windsurf, Amp, Goose, Roo Code, and other hosts, choose the agent in the [Skills CLI](https://github.com/vercel-labs/skills/blob/main/docs/agents.md). Its supported targets and installation paths evolve independently of this repository. A successful installation confirms file placement. Activation depends on the client version, workspace trust, and local settings.

## Install without a package manager

1. Clone or download this repository. If hidden directories are not visible in your file manager, enable them.
2. Copy the complete `.agents/skills/guided-review` directory to the project path for your host. Keep `SKILL.md`, `LICENSE`, `references/`, `scripts/`, and `agents/` together.
3. Start a fresh session in that project. If the skill is missing, check the project root and your client's workspace trust settings. Only trust projects you have inspected.

For a shared Codex and Claude Code setup on systems that preserve symbolic links, put the skill in `.agents/skills/` first. From the target repository root, create a relative link if no Claude installation is present.

```sh
mkdir -p .claude/skills
ln -s ../../.agents/skills/guided-review .claude/skills/guided-review
```

This repository already includes that link. Copy from the canonical folder when moving the skill to another repository. Copying the link alone leaves the target missing.

### Windows and checkouts without symlinks

In a target repository, use the Skills CLI's copy mode or manually copy the canonical folder to each required location.

```sh
npx skills add marco-schm/guided-review --project --skill guided-review --agent claude-code codex --copy
```

Update both copies together. If Git has checked out the Claude link as a small text file, use a clean target directory for the copy.

## Agents without skill discovery

Give the agent [SKILL.md](../.agents/skills/guided-review/SKILL.md) as a file or paste its text into the chat, then supply the diff. For the built-in exercise, also attach [practice.md](../.agents/skills/guided-review/references/practice.md).

```text
Follow the attached Guided Review instructions for this conversation.
Coach me through the supplied change. Ask one question and wait for my answer.
```

This is a manual fallback. The host may have no access to the repository, scripts, PR metadata, or CI results. Treat the review as limited to the evidence you provide.

## Optional VM comparison

This experimental helper is independent of the agent host. Use a trusted installation outside the revision under review. It needs Python 3.10+, curl, a matching VM provider and a way to export Linux images. Use a running Linux Docker engine or, on Windows, the standalone `crane` executable from [go-containerregistry](https://github.com/google/go-containerregistry). Windows prefers `crane` when available.

| Host | VM provider | Verification |
| --- | --- | --- |
| macOS on Apple silicon | Apple Virtualization and Xcode command line tools | Tested with real PRs |
| Linux x86-64 or ARM64 | QEMU system emulator for the host architecture with accessible KVM | Real VMs on x86-64, command construction on ARM64 |
| Windows x86-64 | QEMU system emulator with Windows Hypervisor Platform (WHPX) | Real VMs with WHPX and crane |

After consent the host downloads a pinned Alpine kernel, exports pinned runtime images and fetches two public source ZIPs. Only the VM executes the test. Each revision runs in its own offline Linux VM. The coach can select a digest-pinned Docker Official Image with a suitable compiler or interpreter and a POSIX shell. Python 3.12 and Node.js 22 also have lightweight presets. The smoke test also compiles and runs Java and Rust probes. Other toolchains depend on image size, CPU architecture and whether the target code can run offline. The guest has no shared host folders or network adapter. Missing tools, unsupported builds and failed runs leave runtime behavior unverified. There is no host or software-emulation fallback. See the [sandbox guide](../.agents/skills/guided-review/references/sandbox.md).

## Optional debugger

The [inspector](../.agents/skills/guided-review/references/debugger.md) uses Python 3.10+ and a browser. Source simulations and recorded comparisons produce a private offline HTML file. Delete it after use. Recording and live execution require the VM tools above and a public PR. The live client opens a short-lived loopback session and exchanges [Debug Adapter Protocol](https://microsoft.github.io/debug-adapter-protocol/overview) messages through the VM console. A compatible stdio adapter must be available in the guest. Features such as memory inspection depend on adapter capabilities. Live mode needs a host that can keep the helper running while you inspect it. A working comparison provider alone does not establish live support.

## Optional offline replay

On an explicit request for an interactive walkthrough, the agent can pipe a lesson to the [replay helper](../.agents/skills/guided-review/scripts/replay.mjs) with Node.js 20+. Keep the adjacent HTML template when copying it. The [replay guide](../.agents/skills/guided-review/references/replay.md) describes the input and evidence labels. The resulting local file contains source excerpts and selected values. Delete it after use. No web service or live debugger is required. When the host cannot write temporary files or display local HTML, the coach can walk through the same steps in chat.

## Verification scope

During development, local discovery was verified with Claude Code, Codex, GitHub Copilot CLI, and Gemini CLI in a temporary project. The other entries are based on host documentation or installer support. The automated tests check the portable files and helpers without calling a model.
