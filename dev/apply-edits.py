#!/usr/bin/env python3
"""Apply the edit table to an Omarchy Bar.qml, offline.

The plugin does this at runtime; this is the same table applied from a shell,
for checking a new Omarchy release before anyone's bar falls back to stock:

    python3 dev/apply-edits.py /usr/share/omarchy/shell/plugins/bar/Bar.qml
    python3 dev/apply-edits.py <upstream> <out.qml>      # also write the result

Exits non-zero when an anchor no longer matches, naming the first such edit,
which is the signal to re-anchor it. The table is the single source of truth —
the plugin reads the same file.
"""
import json, os, sys

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/omarchy/shell/plugins/bar/Bar.qml"
source = open(src).read()


def apply(table):
    edits = json.load(open(os.path.join(here, table)))
    text = source
    for edit in edits:
        seen = text.count(edit["old"])
        if seen != edit["count"]:
            return None, (f"ANCHOR MOVED [{edit['label']}]: expected {edit['count']} "
                          f"match(es), found {seen}\n---\n{edit['old'][:400]}")
        text = text.replace(edit["old"], edit["new"])
    return text, f"{len(edits)} edits apply cleanly"


text, report = apply("edits.json")
print(f"edits.json: {report}")
if text is None:
    sys.exit(f"the table does not apply to {src}")

if len(sys.argv) > 2:
    open(sys.argv[2], "w").write(text)
    print(f"wrote {sys.argv[2]}")
