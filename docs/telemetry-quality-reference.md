# telemetry-quality-reference

The support skill of the `telemetry-quality` rule. It carries the twenty-six depth files, the checks scripts, the Collector configs and the shell and PowerShell emitters the rule's index routes to, so the rule itself stays a short index.

It installs automatically with the rule, and with the `telemetry-instrument`, `telemetry-correlate`, `telemetry-analyze` and `telemetry-review` skills. Add the rule, not the skill.

```sh
grim add ghcr.io/ocx-sh/lore/telemetry-quality
```

The skill is not user-invocable. The agent loads it when the rule points at one of its files.
