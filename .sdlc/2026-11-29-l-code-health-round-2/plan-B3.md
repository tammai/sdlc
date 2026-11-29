# B3 plan: approval, guarded changes, security leftovers

- AC-007: `state.py set Track` lowers the approval floor on a downsize the policy still covers (L→S under always), so a later relaxed policy judges the new size; `scaffold.py approval` in advisory mode reports `enforced: false` with a note; `sdlc_scopes.write_record` gives `.sdlc/.work/` its `*` .gitignore whenever one is missing (an existing one is kept).
- AC-008: `plan_approval.key` keys a nested repo's feature as `<nested path>/<name>`; the session repo's own keep bare names. The hook lists waiting features of nested repos one or two folders down; a question names a nested key by its path, and a bare name inside a path still counts. state.py's approved/started/forget calls use the key.
- AC-009: `guarded_changes.changed_files` adds git-ignored files whose names a guard watches (`ls-files -o -i --directory` with the closed name list; wholly ignored folders skipped).
- AC-010: SEC-3 closing tag escaped in the guidance block; SEC-4 finished scripts keep their output when another is cut; CR-4 `capabilities.committed` raises when git can't run; CR-6 `ui_globs` reads a `null` config as `{}`.
