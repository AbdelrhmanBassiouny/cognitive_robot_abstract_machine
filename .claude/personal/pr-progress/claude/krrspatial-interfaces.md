## Plan
- Answer the 2026-11-27 review (values vs changes): done in c72deb54; owner reviews it. Then the ORM break (#618) and the krrood check findings.

## Done
- 90b6955c: merged main 913a92c2 (108 conflicting files), pushed.
- c72deb54: RotationMatrix is an Orientation value; T.rotation_matrix is the orientation, T.rotation the rotation-only change rotating code applies; RigidCoordinateChange.rotation_matrix -> rotation; ORM stores axis-angle + reference frame. PR description updated.
- 2026-12-02 resolve: 2ea5f236 merged cram2 main 9f5289e6 (4 conflicts). 3a4f7dc8 + 423c275b: krrood check --since cram2 main clean (keyword-only methods, 5 renames, docstrings). Fork CI image rebuilt (update_docker 46842511664) for iai_objects, which main needs since cram2#986; every fork branch's world-loading jobs failed without it.

## Next
- #618: SemDT ORM names AffineFrameDAO undefined after the merge (cram2#1042's ORMatic + this PR's generics); ORM CI jobs red until fixed.
- a71bbd0f: fixed the coraplex/robokudo failures read at 423c275b (rotation via to_coordinate_change, frameless held-body normal, 2D->3D lift in GCS test helper, axes_pose keywords); not run locally (needs ROS). Fork main is now cram2 9f5289e6, so the jpt.py findings are gone. Read CI at a71bbd0f.
- #524 still conflicted against this branch; restack withheld it.
- Owner decides: EuclideanSpace.inner_product docstring as reference; Vector-change-type prototype dropped (mypy loses frame types).
- cram2#1019 review state not read on 2026-11-27 (fork Action got HTTP 404); cram2 drafts still to post.
- Resolve #524. Later PR: image space; general 2D Cartesian frame.
