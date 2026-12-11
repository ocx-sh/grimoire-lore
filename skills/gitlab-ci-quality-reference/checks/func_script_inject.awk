# func_script_inject.awk: GL-FUNC-05, script bodies. A ${{ }} inside a script: body is substituted before the shell starts.
# Observed 2026-12-11: red on a planted wrong repository, silent on the right one including GitHub workflows.
# Scope: script: bodies of GitLab files. Feed it GitLab files only: a GitHub run: or github-script script: body also uses ${{ }}.
# Usage: awk -f func_script_inject.awk FILE...   Prints FILE:LINE: LINE, and nothing when clean.
FNR == 1 { b = 0 }
{ i = match($0, /[^ ]/) }
b && $0 ~ /[^ ]/ && i <= si { b = 0 }
/^[[:space:]]*(-[[:space:]]+)?script:/ { b = 1; si = match($0, /[^ -]/) }
b && /\$\{\{/ { print FILENAME ":" FNR ": " $0 }
