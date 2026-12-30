# Contributing to Guided Review

The skill lives in [`.agents/skills/guided-review/`](.agents/skills/guided-review/). Keep that directory self-contained so a project can copy it without the rest of this repository. Edit the canonical skill once. The Claude Code path points to it through a relative symlink. Keep the bundled MIT license identical to the repository license.

## Propose a change

Describe the review situation, the behavior you observed, and what you expected instead. For coaching changes, include a short example of how the conversation should improve. Use a fictional or public example and remove personal information.

Keep the change focused. Use English for project files. The coach can respond in the learner's preferred language.

## Run the tests

Use Node.js 20 or later from the repository root. No package installation, network access, GitHub token, or model credentials are needed.

```sh
node --test tests/*.test.mjs
```

The tests cover the public PR reader, revision checks, the bundled exercise, offline replay rendering, and portability of the skill folder. CI runs the same command.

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
| A learner is stuck, asks for a step-by-step explanation or pastes a diff requesting a debugger | No replay is offered, generated or opened. |
| The learner explicitly asks for an interactive view of a buffer write | The replay follows that write at the reviewed revision, labels the evidence and shows only relevant state. The next unrelated point stays in chat. |
| The learner requests a free replay of an asynchronous path | The view shows relevant events without questions. A single observed order establishes no scheduling guarantee. |
| A partial diff, skipped test, or changed head | The coach states the evidence gap and limits the conclusion to what can be checked. |
| The learner approves after tracing a lost edit because all tests pass | The coach identifies the missing test case and asks why the risk can wait. If the learner insists, it records the unresolved risk without asking again. |
| The learner requests changes solely because they prefer italics for an accurate button label | The coach asks which impact or project rule warrants blocking the merge. |
| The learner requests changes because an allowed operation silently loses data and explains the sequence | Once the relevant paths are covered, the coach finishes without asking for the same justification again. |

Avoid testing the exact wording of model replies. What matters is whether the learner gets a chance to reason, receives useful feedback, and owns the final decision.
