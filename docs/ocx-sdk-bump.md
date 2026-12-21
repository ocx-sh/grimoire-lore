# ocx-sdk-bump

A runbook for moving an OCX SDK repository to a newer build of the generator package `ghcr.io/ocx-sh/ocx/sdkgen`. The regenerate is the small part. The skill reads the upstream history between the two builds first, so that changes the generated diff never shows still get handled.

```sh
grim add ghcr.io/ocx-sh/lore/ocx-sdk-bump
```

Reach for it when the owner asks to bump sdkgen, move to a newer `ocx-sdkgen`, regenerate against a new `ocx` build, or learn what changed in `ocx` since the SDK was generated. It also fits a generator pin that is stale or whose tag was pruned.

## Read first, regenerate after

A generator bump carries every `ocx` change since the last pinned build. Some never show in the generated diff: a value that keeps its name and changes its meaning, or a CLI default that moved. Some show there and still need a decision above the generated layer: a new `OCX_*` variable that a hand-written table must classify. The skill maps both builds to `ocx` commits, reads the log, the contract documents and the ledger, classifies each change, and writes an impact list. Only then does it move the pin.

## Eight steps

Read the current pin, choose the target build, resolve both builds to commits, read the upstream delta, classify it into an impact list, move the pin in lock-first order, do the work of the list, then gate and report as a pull request body. A mechanics file holds the pin sites, the re-vendor commands and the gate order for the Rust, Java and Python SDKs.

## It stops and refuses

It bumps only on request, and stops when the repository has no generator record. It never hand-edits generated code, never pins a rolling tag, and never uses a local generator build. It stops before the pin moves when the delta holds a break that reaches the public API, because the release level is the owner's call. It never tags, releases or publishes.

## What it does not cover

Cutting an SDK release is the repository's own runbook. A defect in generated code is fixed in ocx-sh/ocx. A family clause change belongs to the `ocx-sdk` rule.

`ocx-sdk-reference` installs with it. Bundled as `ocx-sdk-essentials`.
