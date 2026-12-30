# Isolating a runtime behavior

Use this example when a review depends on buffered writes. For other topics, choose an equally small example in the relevant language. Keep it independent of the checkout. If the behavior depends on an unavailable library, use a source trace and name the uncertainty.

## Predict

Two text streams have separate byte buffers. A short message goes to the second stream. In one run only the first stream is flushed. In the other both are flushed. Ask what bytes the second buffer contains at the time of each snapshot. Wait for the prediction.

## Try it

Offer this snippet in a fresh Python 3 interpreter outside the project. For CPython, `python3 -I -S -B` starts an isolated session without site initialization or bytecode writes. The example uses only in-memory streams.

```python
import io

def snapshot(flush_second):
    with io.TextIOWrapper(io.BytesIO(), encoding="utf-8") as first, \
         io.TextIOWrapper(io.BytesIO(), encoding="utf-8") as second:
        second.write("note")
        first.flush()
        if flush_second:
            second.flush()
        return second.buffer.getvalue()

print("first only", snapshot(False))
print("both", snapshot(True))
```

Ask for the two output lines. If the learner prefers a walkthrough, trace the return expression before the streams close. Keep predicted values distinct from observations.

## Compare and transfer

Compare the two snapshots with the prediction. The result concerns when bytes become visible in separate buffers. It cannot settle the ordering of interleaved writes. Return to the project's actual snapshot location and ask which writer, if any, can still have pending text at that point. Check whether the test helper itself flushes before drawing a conclusion.
