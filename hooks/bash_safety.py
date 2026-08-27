#!/usr/bin/env python3
"""
Bash Safety Hook for Claude Code

Blocks only the two rm forms that are catastrophic regardless of context:
deleting the root filesystem or the user's home directory.

WHAT THIS DELIBERATELY NO LONGER BLOCKS, AND WHY
------------------------------------------------
This hook used to also block remote-fetch-into-shell pipelines, every git write
to main, all force pushes, and any rm outside a small hardcoded allowlist. Each
of those was removed on purpose:

* Fetch tools piped into a shell interpreter — the agent fetches from APIs and
  installs tooling constantly, and the old pattern also caught benign forms.
  Fetch policy belongs in permission rules, not a regex.
* git push/merge to main, force push — git is the agent's to drive; branch
  protection on the remote is the real enforcement, and blocking force-push on a
  feature branch broke ordinary rebase/amend work.
* rm outside a fixed allowlist of build dirs — the allowlist did not survive
  contact with real work (scratch files, generated specs, temp scripts), so it
  fired on almost every cleanup.

A note for whoever edits this next: the previous version's own docstring could
not be written through this hook, because describing the fetch-pipeline pattern
in prose tripped the regex that matched it. A rule that blocks its own
documentation is a rule that is matching text rather than intent.

The three surviving patterns are anchored to command position, so quoting them
in prose (a commit message, this docstring, a PR body) does not trip them. That
is not cosmetic: before anchoring, this file could not be documented through the
hook it defines.

rm SCOPE IS NOT HANDLED HERE. It is owned by ~/.claude/hooks/rm-guard.py, which
resolves each target against the working folder and denies anything outside it.
That is a path decision, and a path decision cannot be made with a regex over
the command string -- which is exactly why the old allowlist here misfired. Do
not reintroduce rm scope rules in this file; extend rm-guard.py instead.
"""
import json
import sys
import re


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)  # Allow on parse error

    tool_name = input_data.get("tool_name", "")
    tool_input = input_data.get("tool_input", {})
    command = tool_input.get("command", "")

    if tool_name != "Bash":
        sys.exit(0)

    # === HARD BLOCKS (always blocked, no exceptions) ===
    # Kept here rather than delegated because these are true in every project
    # with no legitimate exception, and consumers of this kit may not have a
    # user-level rm-guard installed.
    # CMD anchors a pattern to a command position: the start of the string, or
    # just after a separator that ends the previous command. Without it these
    # patterns matched prose -- a commit message or PR body quoting the
    # dangerous form was refused, while the actual danger was unchanged.
    CMD = r"(?:^|[\n;&|(]|&&|\|\|)\s*"
    hard_blocks = [
        (CMD + r"rm\s+(-[rf]+\s+)*/([\s;|&]|$)", "BLOCKED: Cannot delete root filesystem"),
        (CMD + r"rm\s+(-[rf]+\s+)*~([\s;|&/]|$)", "BLOCKED: Cannot delete home directory"),
        (CMD + r"rm\s+(-[rf]+\s+)*\$HOME([\s;|&/]|$)", "BLOCKED: Cannot delete home directory"),
    ]

    for pattern, message in hard_blocks:
        if re.search(pattern, command, re.IGNORECASE):
            print(message, file=sys.stderr)
            sys.exit(2)

    sys.exit(0)  # Allow the command


if __name__ == "__main__":
    main()
