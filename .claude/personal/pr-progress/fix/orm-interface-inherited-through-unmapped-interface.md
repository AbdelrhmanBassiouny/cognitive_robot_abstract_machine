# PR progress: fix/orm-interface-inherited-through-unmapped-interface (#620, upstream cram2#1091)

## State (2026-12-04, head 9ca7eb29bd)
- Superseded. The same fix (commit 798fff6a45) reached cram2 `main` through #527 / cram2#1019, merged 2026-12-02. The branch's diff against `main` (16e0ab6268) is empty, and the merge probe is clean.
- Upstream cram2#1091: approved by tomsch420 ("Nesting is deep") and LucaKro ("tests are failing :c"), with no unresolved threads.
- CI failures at 378ea604e8 are all the CI image missing the ROS packages `iai_objects` and `iai_kitchen`, not the ORM change. CI at 9ca7eb29bd: not checked (still running).

## Next
- Close #620 and cram2#1091 as superseded by cram2#1019. Closing the upstream one needs the user's explicit permission.
- Optional follow-up on `main`: tomsch420's "Nesting is deep" remark on `ORMatic._add_field_typed_interfaces_to_class_diagram`.
