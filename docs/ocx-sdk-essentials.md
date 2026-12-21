# ocx-sdk-essentials

The OCX SDK family contract in one install, for every SDK repository.

```sh
grim add ghcr.io/ocx-sh/lore/ocx-sdk-essentials
```

| Member | Kind | Covers |
|---|---|---|
| [`ocx-sdk`](https://github.com/ocx-sh/grimoire-lore/blob/main/docs/ocx-sdk.md) | rule | Eleven clauses with IDs `SDK-<AREA>-NN`, each with its check, loaded on every turn |
| `ocx-sdk-reference` | skill | Rationale, per-language notes and check commands. The rule requires it, so the bundle does not list it |
| `ocx-sdk-bump` | skill | Runbook for moving an SDK to a newer generator build: reads the upstream delta first, then moves the pin |

## Members carry no tag

The bundle names its members without a tag. The consumer's `grimoire.lock`
freezes the digests, so a fix to one member does not re-release the bundle.
