# ocx-sdk-reference

The support skill of the `ocx-sdk` rule. It carries the rationale, the per-language notes and the check commands the rule's index routes to, so the rule itself stays short.

It holds `contract.md`, `languages.md`, `gates.md` and `docs.md`. The last carries the documentation lessons for an SDK site.

It installs automatically with the rule. Add the rule, not the skill.

```sh
grim add ghcr.io/ocx-sh/lore/ocx-sdk
```

The skill is not user-invocable. The agent loads it when the rule points at one of its files.
