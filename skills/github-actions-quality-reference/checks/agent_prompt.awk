# agent_prompt.awk: GHA-AGENT-01, no event text inside an agent step. Deny by default; scoped to the agent step by indentation. Observed 2026-12-11 under gawk 5.2.1, mawk and busybox awk.
# Reads the files named on the command line (git-fed through xargs -0). POSIX awk.
# The scope runs from the agent action's uses: line to the next line at or above the step's indent, so a precheck step's env: is not hit
# and markdown bullets inside a prompt: | block do not end the scope.
# Prints FILE:LINE: event text in agent step: EXPR   for each ${{ }} expression that names github.event., github.event[,
# github.head_ref, toJSON or toJson, except github.event.OBJECT.number and github.event.OBJECT.id.
# Limit: an expression split across lines is not seen. Extend the uses: list for any other agent action. Prints nothing when clean.
FNR == 1 { a = 0 }
a && $0 !~ /^[[:space:]]*(#|$)/ { match($0, /^[[:space:]]*/); if (RLENGTH <= b) a = 0 }
/uses:[[:space:]]*(anthropics\/claude-code-|openai\/codex-action|google-github-actions\/run-gemini-cli|google-gemini\/gemini-cli-action|actions\/ai-inference)/ {
  match($0, /^[[:space:]]*/); b = RLENGTH; if ($0 !~ /^[[:space:]]*-/) b -= 2; a = 1
}
a {
  s = $0
  while (match(s, /\$\{\{[^}]*\}\}/)) {
    e = substr(s, RSTART, RLENGTH); s = substr(s, RSTART + RLENGTH)
    if (e ~ /github\.(event[.[]|head_ref)|toJSON|toJson/ && e !~ /^\$\{\{[[:space:]]*github\.event\.[a-z_]+\.(number|id)[[:space:]]*\}\}$/)
      print FILENAME ":" FNR ": event text in agent step: " e
  }
}
