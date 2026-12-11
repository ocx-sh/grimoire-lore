# copilot_setup.awk: GHA-AGENT-12, copilot-setup-steps.yml has exactly one job, named copilot-setup-steps, with only the six honoured job keys. Reads indentation from the file, so 2- and 4-space YAML both work. Observed 2026-12-11 under gawk and mawk.
# Reads the files named on the command line. POSIX awk; gawk, mawk and busybox awk run it.
# Prints FILE:LINE: job NAME    for every job other than copilot-setup-steps
#       FILE:LINE: key NAME    for every job-level key outside steps, permissions, runs-on, services, snapshot, timeout-minutes
#       FILE: jobs: N (want 1) when the file does not hold exactly one job
# Reading step the script cannot do: timeout-minutes at most 59 and permissions at contents: read.
FNR == 1 { flush(); file = FILENAME; j = 0; ji = 0; ki = 0; jobs = 0 }
/^jobs:/ { j = 1; next }
j && /^[^[:space:]#]/ { j = 0 }
j && /^[[:space:]]+[A-Za-z0-9_-]+:/ {
  match($0, /^[[:space:]]*/); n = RLENGTH; k = $0; sub(/^[[:space:]]*/, "", k); sub(/:.*/, "", k)
  if (!ji) ji = n
  if (n == ji) { jobs++; if (k != "copilot-setup-steps") print file ":" FNR ": job " k; next }
  if (!ki) ki = n
  if (n == ki && k !~ /^(steps|permissions|runs-on|services|snapshot|timeout-minutes)$/) print file ":" FNR ": key " k
}
END { flush() }
function flush() {
  if (file != "" && jobs != 1) print file ": jobs: " jobs " (want 1)"
  file = ""
}
