PR 749.

**Plan**: translate + - * / and negation from EQL to SQL; refuse by name what would answer differently.

**Done**: judged twice, both rounds of corrections in at c98c3528f8; all of test_ormatic passed (433).

**Next**: the user's review. When 662 lands: join two mechanical conflicts by hand, revisit the refusal of two variables of one table and test_counted_objects_of_no_known_table_are_refused.
