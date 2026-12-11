# tag_release.awk: GHA-FLOW-50, a tag-push release verifies ancestry on a full clone before it publishes. Block-style on: only, observed 2026-12-11.
# Reads the files named on the command line (git-fed through xargs -0). POSIX awk; gawk, mawk and busybox awk run it.
# Prints  FILE: no ancestry                  a push: tags: trigger and no 'merge-base --is-ancestor' anywhere in the file
#         FILE: no full fetch                a push: tags: trigger and no 'fetch-depth: 0' anywhere in the file
#         FILE:LINE: fail-open ancestry test any file: the ancestry call followed by a $? compare, or by '|| true' (exit 128 passes a [ $? -eq 1 ] guard)
# Quiet on 'workflow_dispatch: inputs: tags:' because only the children of on: push: count. Prints nothing when clean.
# Reading step the script cannot do: the publish jobs name the verify job in needs:.
FNR == 1 { flush(); file = FILENAME; inon = 0; inpush = 0; oi = 0; tagged = 0; anc = 0; full = 0 }
/^("on"|'on'|on):/ { inon = 1; inpush = 0; oi = 0; next }
inon && /^[^[:space:]#]/ { inon = 0; inpush = 0 }
inon && !/^[[:space:]]*(#|$)/ {
  match($0, /^[[:space:]]*/); n = RLENGTH
  if (!oi) oi = n
  if (n == oi) inpush = ($0 ~ /^[[:space:]]*push:/)
  else if (inpush && $0 ~ /^[[:space:]]*tags(-ignore)?:/) tagged = 1
}
/merge-base --is-ancestor/ { anc = 1 }
/fetch-depth:[[:space:]]*0([^0-9]|$)/ { full = 1 }
/is-ancestor[^|]*(;|&&)[[:space:]]*\[+[[:space:]]*\$\?/ || /is-ancestor.*\|\|[[:space:]]*true/ { print FILENAME ":" FNR ": fail-open ancestry test" }
END { flush() }
function flush() {
  if (file == "" || !tagged) return
  if (!anc) print file ": no ancestry"
  if (!full) print file ": no full fetch"
}
