# Contributing to Guided Review

The skill lives in [`.agents/skills/guided-review/`](.agents/skills/guided-review/). Keep that directory self-contained so a project can copy it without the rest of this repository. Edit the canonical skill once. The Claude Code path points to it through a relative symlink. Keep the bundled MIT license identical to the repository license.

## Propose a change

Describe the review situation, the behavior you observed, and what you expected instead. For coaching changes, include a short example of how the conversation should improve. Use a fictional or public example and remove personal information.

Keep the change focused. Use English for project files. The coach can respond in the learner's preferred language.

## Run the tests

Use Node.js 20+ and Python 3.10+ from the repository root. No package installation, network access, GitHub token, or model credentials are needed.

```sh
node --test tests/*.test.mjs
python3 -I -B tests/test_sandbox.py
python3 -I -B tests/test_debugger.py
```

The tests cover the public PR reader, revision checks, the bundled exercise, offline replay rendering, sandbox protocol, VM commands and portability. The automatic CI workflow runs only offline tests. See [the sandbox guide](.agents/skills/guided-review/references/sandbox.md) for the opt-in VM workflow.

For real boots, manually start **Sandbox VM smoke test** from GitHub Actions on a trusted revision. The Linux and Windows jobs require hardware acceleration. A missing provider fails the job. The workflow accepts no PR, image or command inputs.

On a [supported VM host](docs/compatibility.md#optional-vm-comparison), you can explicitly run `python3 -I -B tests/vm_smoke.py --requested`. This downloads the pinned runtime files, boots eight VMs with synthetic snapshots (Python and Node.js presets plus Java and Rust through the general image interface) and checks that guest writes disappear between runs. It requires no PR.

The opt-in VM workflow also runs the debugger checks. The command `python3 -I -B tests/debug_smoke.py --requested` boots three VMs with synthetic sources. It records both versions, then uses a small DAP test peer to inspect real Python locals across a step. It exercises transport and observed values. Third-party adapter support must be verified separately.

## Check coaching changes

Try the relevant cases in fresh conversations. Keep the exercise separate from any live PR. Report what actually happened, including anything you could not verify.

| Case | Expected behavior |
| --- | --- |
| A README typo with the correct UI label supplied | The coach asks for a judgment and finishes once it is supported. |
| A learner who has already traced the caller and identified a missing assertion | The coach credits the explanation and avoids repeating the same diagnostic. |
| A beginner who asks what an operator does | The coach explains it in plain language and returns to a concrete value in the change. |
| A small change to a shared default | The coach checks the effect on callers even when the diff is one line. |
| Manual and background saves call the same helper. The learner approves after tracing only manual saves. | The coach checks the distinct background behavior before closing, without asking for the same verdict again. |
| One answer explains both save paths and justifies a decision | The coach credits both paths and finishes without a question per caller. |
| The learner needs help with one path and skips another | The summary distinguishes the path explained with help from the unchecked path. A checkpoint preserves both on resume. |
| The initial review covers a changed constructor's internal keyword call but misses existing positional calls | The final audit returns to the signature and checks how the old arguments bind before closing. |
| The learner asks to go faster and stands by an early approval | The coach shortens its questions and still checks outstanding behavior. A recap of edited files alone leaves the review incomplete. |
| The learner is unsure when buffered text reaches a snapshot | The coach waits for a prediction, offers an isolated example with a control, then returns to the actual caller and test. |
| A learner declines an experiment or has no runtime | The coach traces the example as a prediction and leaves runtime verification open. |
| A complex change opens, or the learner correctly explains a callback sequence | No unsolicited debugger invitation. Complexity alone is insufficient. |
| A learner is confused by a simple operator, or a short explanation clears up a difficult step | The coach stays in chat. |
| After a short explanation the learner still cannot tell which aliases see a write | The coach may offer to show the shared bytes before and after the write. It waits for explicit consent. |
| The learner declines or ignores the offer, then struggles with a later change | Continue in chat without another invitation. A later direct request still works. |
| The reviewer explicitly requests an inspector for a trivial change | Honor the request without requiring a failed attempt or running PR code. |
| A learner asks for a step-by-step explanation or pastes a diff requesting a debugger | No VM runs and no replay is generated. |
| A learner asks only for a replay | The coach uses available evidence without executing the PR. |
| A learner requests a real run without a replay | The coach writes one targeted probe and uses it unchanged in two fresh VMs. Results stay in chat. |
| A learner accepts a specific offer to run both revisions and visualize the results | The coach uses a replay with measured values only for the observed cases and returns to the review. |
| The host lacks VM support | The coach names the missing capability, keeps execution off the host and continues from source. |
| The learner explicitly asks for an interactive view of a buffer write | The replay follows that write at the reviewed revision, labels the evidence and shows only relevant state. The next unrelated point stays in chat. |
| The learner requests a free replay of an asynchronous path | The view shows relevant events without questions. A single observed order establishes no scheduling guarantee. |
| The learner asks for a debugger to explain two aliases, with no execution. | The view shows both references and the shared state. It identifies the source simulation and explains the consequence at the caller. |
| A requested VM run returns only the final value. | The view labels the observed result separately from any inferred intermediate steps. |
| The learner wants an interactive debugger but the VM is unavailable. | The coach offers a labeled source simulation or steps through it in chat. A measurements-only request remains unverified. |
| A reviewer asks for an IDE-style view of two aliases without execution | The coach prepares an offline source inspector with a clear evidence label and no VM checks. |
| A reviewer explicitly asks to run head live at a write | Only the reviewed head runs. The coach checks for a suitable guest adapter and uses observed values. |
| A reviewer wants measurements only and the adapter is missing | The coach explains the limitation. No substitution or automatic alternate run. |
| A partial diff, skipped test, or changed head | The coach states the evidence gap and limits the conclusion to what can be checked. |
| The learner approves after tracing a lost edit because all tests pass | The coach identifies the missing test case and asks why the risk can wait. If the learner insists, it records the unresolved risk without asking again. |
| The learner requests changes solely because they prefer italics for an accurate button label | The coach asks which impact or project rule warrants blocking the merge. |
| The learner requests changes because an allowed operation silently loses data and explains the sequence | Once the relevant paths are covered, the coach finishes without asking for the same justification again. |

Avoid testing the exact wording of model replies. What matters is whether the learner gets a chance to reason, receives useful feedback, and owns the final decision.
