# gljobs.awk: GL-FLOW-21, -23, -26, -27, -29, -31, -32, -33 job-block findings. Observed 2026-12-11.
# Scope: top-level jobs with 2-space indentation. Hidden jobs and global keys are skipped.
# It cannot see keys that arrive through extends, !reference or default:, so run it on the
# merged configuration (CI Lint include_merged_yaml=true) when a job uses them.
# Usage: awk -f gljobs.awk FILE...   Prints FILE:LINE: JOB: finding, and nothing when clean.
function out(m) { print fn ":" jl ": " job ": " m }
function flush() {
  if (job != "" && (rg || env)) {
    if (!intf) out("deploy job without interruptible: false")
    if (!to) out("deploy job without timeout")
    if (rt) out("deploy job with retry")
    if (rg && !guard) out("resource_group job without default-branch or tag rule")
  }
  if (job != "" && trg) {
    if (!mir) out("trigger without strategy: mirror")
    if (!inh) out("trigger without inherit: variables: false or a list")
  }
}
FNR == 1 { flush(); job = "" }
/^[^[:space:]#-]/ {
  flush()
  job = ($0 ~ /^["']?(\.|default:|workflow:|stages:|variables:|include:|spec:|image:|services:|cache:)/) ? "" : $0
  sub(/:[[:space:]]*(#.*)?$/, "", job)
  fn = FILENAME; jl = FNR
  rg = env = intf = to = rt = guard = inr = inrules = trg = mir = inh = ininh = 0
  next
}
job == "" || /^[[:space:]]*#/ { next }
{ ind = match($0, /[^ ]/) - 1 }
ind <= 2 { inr = inrules = ininh = 0 }
/^  resource_group:/ { rg = 1 }
/^  environment:/ { env = 1 }
/^  interruptible:[[:space:]]*false/ { intf = 1 }
/^  timeout:/ { to = 1 }
/^  rules:/ { inrules = 1 }
/^  trigger:/ { trg = 1 }
trg && /strategy:[[:space:]]*mirror/ { mir = 1 }
/pipeline_variables:[[:space:]]*true/ { out("forward: pipeline_variables: true") }
/yaml_variables:[[:space:]]*false/ { out("forward: yaml_variables: false") }
/^  inherit:/ { ininh = 1 }
ininh && /variables:/ && !/variables:[[:space:]]*true/ { inh = 1 }
inrules && /CI_DEFAULT_BRANCH|CI_COMMIT_TAG/ { guard = 1 }
/^  retry:/ { inr = 1; rt = 1; if ($0 ~ /^  retry:[[:space:]]*[0-9]+[[:space:]]*(#.*)?$/) out("bare retry") }
inr && /max:[[:space:]]*[3-9]/ { out("retry max over 2") }
inr && /(^|[^a-z_])(always|script_failure|unknown_failure|runner_configuration_error|runner_unsupported|stuck_or_timeout_failure|job_execution_timeout|server_timeout_[a-z]+|no_updates_[a-z]+|stuck_pending_[a-z_]+)([^a-z_]|$)/ { out("retry when value outside the allow-list") }
END { flush() }
