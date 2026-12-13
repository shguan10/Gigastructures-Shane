# Backport to Stellaris 4.0.23

Branch `backport-4.0.23` is upstream Gigastructures with `convert.py` run over it, so it loads on
Stellaris 4.0.23. Its commits come in two kinds: changes to `tools/backport/`, and
"Regenerate: …" commits that hold only the script's output.

## Porting a newer upstream

```bash
git fetch upstream
git merge -X theirs upstream/Live-Branch           # take upstream's side of every regenerated file
git checkout upstream/Live-Branch -- common events interface   # back to upstream's text exactly
git diff --name-only --diff-filter=A upstream/Live-Branch -- common events interface | xargs -r git rm -q
                                                   # drop files an earlier run of the script added
python3 -I tools/backport/convert.py .             # needs the 4.0.23 install; checks its version
git add -A common events interface && git commit -m "Regenerate: run tools/backport/convert.py on upstream <sha>"
```

The last three steps were run on 2026-12-12. The `merge` line is untested: no upstream release
has come out since the branch was made.

Then load the mod in 4.0.23 and read `error.log`. The script stops on things it cannot handle
silently: a vanilla text it edits that has changed, or a new upstream file that replaces a vanilla
file and has no rebuild rule. It lists rules that matched nothing.

## Files

- `convert.py`: the rules, each with the 4.0.23 fact it relies on.
- `ref-4.0.23/`: every trigger, effect, scope link and modifier 4.0.23 knows, from the console
  command `script_docs` (run with Enigmatic Engineering loaded, so its generated modifiers are
  included).
