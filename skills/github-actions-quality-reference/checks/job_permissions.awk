# job_permissions.awk: GHA-TOK-01 and GHA-AGENT-05, every job carries its own permissions block. Block-style YAML only; the job indent is read from the first key under jobs:, so 2- and 4-space files both work. Observed 2026-12-11.
# Reads the files named on the command line (git-fed through xargs -0). POSIX awk; gawk, mawk and busybox awk run it.
# Prints FILE:LINE: job NAME has no permissions block   for each job with no direct permissions: key
# (reusable-workflow call jobs included). Prints nothing when every job has a block.
# A root permissions: {} does not satisfy a job: a job without its own block is the finding.
FNR == 1 { flush(); file = FILENAME; injobs = 0; ji = 0 }
/^jobs:/ { injobs = 1; ji = 0; next }
injobs && /^[^[:space:]#]/ { flush(); injobs = 0 }
injobs && /^[[:space:]]*(#|$)/ { next }
injobs {
  match($0, /^[[:space:]]*/); n = RLENGTH
  if (!ji) ji = n
  if (n == ji && $0 ~ /^[[:space:]]*[A-Za-z0-9_-]+:/) {
    flush()
    job = $0; sub(/^[[:space:]]*/, "", job); sub(/:.*/, "", job)
    jline = FNR; has = 0; ci = 0
    next
  }
  if (job != "" && n > ji) {
    if (!ci) ci = n
    if (n == ci && $0 ~ /^[[:space:]]*permissions:/) has = 1
  }
}
END { flush() }
function flush() {
  if (job != "" && !has) print file ":" jline ": job " job " has no permissions block"
  job = ""
}
