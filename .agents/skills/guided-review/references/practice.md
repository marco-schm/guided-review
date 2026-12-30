# Offline exercise · Catalog #42

Use this fictional PR only on an explicit practice request. Explain the contract and show the small diff. Keep the rest of the lesson interactive. Use local names and the user's language. No network or real repository needed.

The catalog has 50 rows. The search endpoint returns the requested number of rows, up to 50. With no limit it must return 20 results. An explicit zero must return none. The author claims to fix the zero case.

```diff
--- a/src/catalog.js
+++ b/src/catalog.js
@@ -1,3 +1,3 @@
 export function size(limit) {
-  return limit || 20
+  return limit ?? 20
 }
```

The proposed test in `tests/catalog.test.js` is `assert.equal(size(0), 0)`. For someone new to JavaScript, start with the base expression. For someone who understands the operators, go straight to the unchanged caller in `src/search.js` and the public contract.

```js
function search(query) {
  const params = new URLSearchParams(query)
  return size(Number(params.get("limit")))
}
```

Use the learner's prediction for the missing parameter if already given. For a guided experiment, ask how the old and new results will differ for an omitted limit. After the prediction, offer `node scripts/practice.mjs missing` from the trusted skill folder. Use `zero` for an explicit zero and `control` for five. Show only cases already predicted. With no arguments the command shows all three.

Compare the reported or witnessed result with the prediction, then return to the conversion in `src/search.js`. Ask which endpoint assertion could catch a case the direct `size(0)` test misses. If asked to demonstrate and permitted by local rules, run only the bundled fixture. Without a run, label results as predictions. Never pass PR content into the script.

Only if a learning gap remains or more practice is requested, use an importer calling `size(Number(raw.trim()))` where blank fields should default to 20. Ask about a field containing two spaces. Skip this if the learner already applied the concept and supported a judgment. Do not prescribe a final judgment.
