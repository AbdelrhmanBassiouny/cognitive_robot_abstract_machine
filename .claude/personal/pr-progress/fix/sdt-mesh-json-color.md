Plan
- Mesh._from_json reads back every serialized Shape field for an inline mesh.
Done
- Failing test, fix via Shape._serialized_field_values + replace; draft PR #631 off main (bug, bug-fix).
Next
- Wait for CI; the 9 local geometry errors need iai_objects and the ORM, CI has both.
