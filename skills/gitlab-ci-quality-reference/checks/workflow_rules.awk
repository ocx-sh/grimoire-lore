# workflow_rules.awk: GL-FLOW-03 aid for MR mode. Observed 2026-12-11 on guard-only (red),
# guard after an MR when: never (red) and the recommended block (green).
# Scope: reads the root workflow: block with comment lines removed and looks one line past each
# match, so a rule that writes when: before if: needs a read. Tag jobs means a CI_COMMIT_TAG
# test or a release: key outside workflow:. Files with no workflow: block print nothing.
# Usage: awk -f workflow_rules.awk FILE...   Prints FILE: finding, and nothing when clean.
function window(pat, n,   i, j, w, c) {
  for (i = 1; i <= n; i++) if (wl[i] ~ pat) { w[i] = 1; w[i + 1] = 1 }
  for (j in w) if (wl[j] ~ /when:[[:space:]]*never/) c++
  return c + 0
}
function count(pat, n,   i, c) {
  for (i = 1; i <= n; i++) if (wl[i] ~ pat) c++
  return c + 0
}
function flush(   guard, mr, tagw) {
  if (file == "" || n == 0) return
  guard = count("CI_OPEN_MERGE_REQUESTS", n)
  if (guard && window("CI_OPEN_MERGE_REQUESTS", n) == 0) print file ": open-MR guard without when: never"
  if (guard && (count("merge_request_event", n) == 0 || window("merge_request_event", n) > 0))
    print file ": guard without MR accept"
  if (window("CI_COMMIT_TAG", n) > 0) print file ": tag rule is when: never"
  if (tagjobs && count("CI_COMMIT_TAG", n) == 0) print file ": tag jobs but workflow admits no tag pipeline"
}
FNR == 1 { flush(); file = FILENAME; n = 0; inwf = 0; tagjobs = 0; split("", wl) }
/^workflow:/ { inwf = 1; next }
/^[^[:space:]#]/ { inwf = 0 }
/^[[:space:]]*#/ { next }
inwf && /[^[:space:]]/ { wl[++n] = $0; next }
/CI_COMMIT_TAG|^[[:space:]]+release:/ { tagjobs = 1 }
END { flush() }
