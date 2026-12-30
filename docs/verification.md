# What a review session can establish

Guided Review is a voluntary learning tool. A useful summary identifies the code a person examined, the evidence they supplied, and the questions that remain open. Someone who recommends withdrawing a change can have completed an excellent review.

A local prompt can ask an agent to wait for the learner's first attempt. It cannot observe other conversations or establish who wrote an answer. The current skill issues no certificate and does not change repository permissions.

## A possible future integration

A project that needs a record of participation could operate a separate service. It would have to observe the required steps itself before issuing a [signed statement](https://www.rfc-editor.org/rfc/rfc7515). A signature authenticates the issuer's statement. It does not prove that the learner worked independently.

The record would need to identify the repository, account, role, base and head revisions, policy version, session, and expiry. A session completed before a PR exists would need to be bound to the intended PR on submission. A public reference could point to a verification result while keeping the learner's answers private.

## GitHub boundaries

An event handler can react when a PR is opened, edited, updated, or reopened. By then the PR already exists. Closing it through the [pull request API](https://docs.github.com/en/rest/pulls/pulls#update-a-pull-request) would be a separate moderation decision. A privileged workflow must keep untrusted PR code out of its execution environment. See [GitHub's guidance on untrusted checkouts](https://docs.github.com/en/actions/reference/security/secure-use#mitigating-the-risks-of-untrusted-code-checkout).

A project could require a status check from a [designated source](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets). It would still need to account for exceptions, multiple PRs sharing a commit, and [how GitHub evaluates required checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks). None of these controls are part of Guided Review.
