# telemetry-dashboards-reference

The support skill of the `telemetry-dashboards` rule. It carries the three depth files, the dashboard generator and its nine rendered dashboards, the recording and alert rules, the SLO spec, the DuckDB recipes with a fixture and golden output, and the lint and verification scripts.

It installs automatically with the rule, and with the `telemetry-analyze` and `telemetry-review` skills. Add the rule, not the skill.

```sh
grim add ghcr.io/ocx-sh/lore/telemetry-dashboards
```

The skill is not user-invocable. The agent loads it when the rule points at one of its files.
