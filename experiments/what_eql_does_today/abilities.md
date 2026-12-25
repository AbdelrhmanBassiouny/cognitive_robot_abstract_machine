# What EQL and its rules can do today

Written by `write_table.py` from `abilities.json`. Every program named here is in `programs/`, and what came out of it is in `results/`. **Unmerged** means that it does not run on the main branch.

## Asking about things

| ability | with | verdict | smallest program | limits | to write | speed |
| --- | --- | --- | --- | --- | --- | --- |
| **memory**: Find things in the running program that fit conditions, also over relations, with and, or, not, for all, there is, counts and averages.  | EQL | **works with limits** | `asked_of_a_database.comparison` | `slow-in-memory`, `chained-comparison`, `nested-ors`, `one-engine-many-threads` |  | conditions in memory: 100 → 0.00808 s, 10,000 → 0.745 s, 100,000 → 9.07 s; two things matched: 100 → 0.0306 s, 1,000 → 0.316 s, 10,000 → 2.94 s; counted: 100 → 0.00313 s, 10,000 → 0.245 s, 100,000 → 2.59 s |
| **database**: Ask the same question of an SQL database.  | EQL | **works with limits** | `asked_of_a_database.attribute_of_an_attribute` | `database-percent`, `database-exists-in-exists`, `database-exists-same-kind`, `database-listed-things`, `database-for-all`, `database-arithmetic`, `database-two-of-a-kind`, `database-count-alone`, `database-distinct-attribute`, `database-python`, `database-conclusions` | The tables, which ORMatic generates from the classes | asked of the database: 100 → 0.00344 s, 10,000 → 0.0157 s, 50,000 → 0.124 s |
| **probability**: Ask a probability model how likely a condition is, also when something else is known, and draw examples of it.  | EQL | **works with limits** | `asked_of_a_probability_model.probability_of_and_or` | `probability-two-of-a-kind`, `probability-first-order`, `probability-arithmetic`, `probability-average-under-condition`, `probability-highest`, `probability-text-fields`, `probability-python`, `field-named-like-a-method` | The model | probability: 1 → 0.00167 s, 10 → 0.00999 s, 40 → 0.04 s |
| **enumeration**: Make every combination of listed values that fits a description.  | EQL | **works** | `asked_of_a_probability_model.all_combinations_of_listed_values` |  |  |  |
| **perception**: Answer a question by looking with a camera. Read, not run: it needs a robot's camera pictures and an old state of the repository. | EQL | **only possible in principle**, unmerged | none | `perception-unmerged` |  |  |
| **fill-by-rules**: Send a question with an open field to learned rules, which fill it in.  | ripple-down rules, conditions in EQL | **works**, unmerged | `learned_in_eql.fills_in_an_open_field_of_a_query` | `rules-unmerged` |  |  |

## Why, why not, and stepping in

| ability | with | verdict | smallest program | limits | to write | speed |
| --- | --- | --- | --- | --- | --- | --- |
| **why-concluded**: Say which conditions, with which values, led to a conclusion that EQL drew.  | EQL | **works with limits** | `explained.why_a_conclusion_was_drawn` | `why-only-conclusions`, `why-wrong-in-rule-trees`, `why-out-of-date`, `why-python` |  | conclusions with reasons: 100 → 0.00599 s, 1,000 → 0.086 s, 10,000 → 0.881 s |
| **rests-on**: Find everything that was concluded from one fact. Nothing is withdrawn when the fact changes. | EQL | **works with limits** | `explained.all_that_rests_on_a_fact` | `rests-on-by-hand`, `why-only-conclusions`, `why-wrong-in-rule-trees`, `why-out-of-date`, `why-python` | About ten lines that go through the kept explanations |  |
| **why-true**: List the statements that were true for an answer, with their values.  | EQL | **works** | `explained.what_was_true` |  |  |  |
| **why-not**: Name the statement that made a condition false.  | EQL | **works with limits** | `explained.why_not_from_a_query` | `why-not-first-only`, `why-not-no-culprit`, `why-not-words` |  | why not: 3 → 0.000948 s, 30 → 0.0122 s, 200 → 0.157 s |
| **watch**: Watch an evaluation: every result, and every fact it reads.  | EQL | **works with limits** | `stepped_into.watch_every_comparison` | `watch-private-name`, `watch-python` | A small class of your own |  |
| **one-at-a-time**: Take one answer at a time, and work out no more than needed; several evaluations of one query at once.  | EQL | **works** | `stepped_into.one_answer_at_a_time` |  |  |  |
| **what-if**: Ask as if a fact were different, without changing it.  | EQL | **works with limits** | `stepped_into.what_if_a_fact_were_different` | `what-if-python` |  | what if: 100 → 0.00552 s, 10,000 → 0.692 s, 100,000 → 4.88 s |

## Words

| ability | with | verdict | smallest program | limits | to write | speed |
| --- | --- | --- | --- | --- | --- | --- |
| **to-words**: Put a question, a condition or a rule into English.  | EQL | **works with limits** | `in_words.simple_question` | `words-and-or`, `words-averages`, `words-rule-tree`, `words-python` |  | in words: 3 → 0.0021 s, 30 → 0.0128 s, 200 → 0.114 s |
| **from-words**: Turn English into a question. Nothing in the engine does it. A language model can write EQL, which the second check measured. | EQL | **not possible** | none | `words-no-reader` |  |  |
| **to-source**: Write a condition as Python source text and read it back.  | EQL | **works with limits** | `in_words.source_text_and_back` | `source-exists-and-sums` |  |  |
| **read-safely**: Read a condition from text without ever running the text, and write it back. Text that calls something is refused with an error, as it should be: learned_in_eql.a_condition_that_calls_something_is_refused. | ripple-down rules, conditions in EQL | **works**, unmerged | `learned_in_eql.a_condition_read_from_text` | `rules-unmerged` |  |  |

## Comparing conditions, for all possible cases

| ability | with | verdict | smallest program | limits | to write | speed |
| --- | --- | --- | --- | --- | --- | --- |
| **compare**: Whether two conditions exclude each other, one follows from the other, or both say the same; and a shorter way to say one.  | EQL | **works with limits** | `compared.two_ranges_exclude_each_other` | `compare-no-function`, `compare-two-of-a-kind`, `compare-truth-value`, `compare-text`, `compare-lists`, `compare-two-attributes`, `compare-quantifiers`, `compare-python` | Two lines that use the translator made for probability models | compared: 1 → 0.000827 s, 10 → 0.00538 s, 40 → 0.0389 s |

## Rules

| ability | with | verdict | smallest program | limits | to write | speed |
| --- | --- | --- | --- | --- | --- | --- |
| **rule-trees**: Rules with exceptions, alternatives and several conclusions.  | rule trees written by hand in EQL | **works with limits** | `ruled.exception_and_alternative` | `rules-lost-by-limit`, `two-conclusions-by-chance`, `many-alternatives` |  | many alternatives: 10 → 0.00669 s, 200 → 0.477 s, 1,000 → stops |
| **rules-ask-rules**: A rule that uses what another rule concluded, or its own earlier conclusions.  | rule trees written by hand in EQL | **works with limits** | `ruled.rule_over_the_listed_conclusions_of_another` | `rule-over-rule`, `rule-feeds-itself` | List the first conclusions before asking the second rule; a loop of your own until nothing is new |  |
| **ways-to-conclusion**: All sets of conditions that lead to a conclusion, without any case.  | rule trees written by hand in EQL | **works** | `ruled.what_leads_to_a_conclusion` |  |  |  |
| **learn-python**: Learn rules from cases that an expert or a program labels, and keep them in a file.  | ripple-down rules, conditions as Python text | **works with limits** | `learned_in_python.learns_from_cases_and_judges_new_ones` | `old-rules-break-cases`, `old-rules-label-sets` | Somebody who says why, for each wrong case |  |
| **learn-eql**: The same, with every rule an EQL condition, and with older cases protected.  | ripple-down rules, conditions in EQL | **works with limits**, unmerged | `learned_in_eql.learns_from_cases_and_judges_new_ones` | `rules-unmerged`, `saved-rules-of-symbols`, `one-conclusion-only` | Somebody who says why, for each wrong case |  |

## Provable, inspectable, queryable, interceptable, self-applied

| ability | with | verdict | smallest program | limits | to write | speed |
| --- | --- | --- | --- | --- | --- | --- |
| **provable-eql**: Provable: shown for all possible cases and not only for stored ones.  | EQL | **works with limits** | `proved.no_case_is_left_without_an_answer` | `proof-by-hand`, `proof-steps`, `compare-quantifiers`, `compare-two-attributes`, `compare-python` | About fifteen lines that join the conditions leading to each conclusion |  |
| **provable-rules-eql**: Provable: the same for learned rules.  | ripple-down rules, conditions in EQL | **works with limits**, unmerged | `learned_in_eql.no_case_is_left_without_an_answer` | `rules-unmerged`, `proof-by-hand`, `compare-two-attributes`, `compare-python` | The same fifteen lines |  |
| **provable-rules-python**: Provable: the same for rules whose conditions are Python text. Their conditions would have to be read into EQL first. | ripple-down rules, conditions as Python text | **only possible in principle** | none | `old-rules-are-text` |  |  |
| **inspectable-eql**: Inspectable: a program can go through every part of a question or a rule tree.  | EQL | **works** | `changing_itself.ask_a_query_about_a_query` |  |  |  |
| **inspectable-rules-eql**: Inspectable: the same for learned rules, with a trace of one judgement.  | ripple-down rules, conditions in EQL | **works**, unmerged | `learned_in_eql.which_rule_fired` | `rules-unmerged` |  |  |
| **inspectable-rules-python**: Inspectable: the rules, their cases and which fired; a condition only as text.  | ripple-down rules, conditions as Python text | **works with limits** | `learned_in_python.a_rule_keeps_the_case_it_was_written_for` | `old-rules-are-text` |  |  |
| **queryable-eql**: Queryable: an EQL question about EQL questions and rules themselves.  | EQL | **works with limits** | `changing_itself.ask_a_query_about_a_query` | `query-about-queries-private` | A small function to read names that begin with an underscore |  |
| **queryable-rules-eql**: Queryable: an EQL question about learned rules.  | ripple-down rules, conditions in EQL | **works with limits**, unmerged | `learned_in_eql.ask_a_query_about_the_rules` | `rules-unmerged`, `query-about-queries-private` |  |  |
| **queryable-rules-python**: Queryable: an EQL question about learned rules. It can search the text of a condition, not its parts. | ripple-down rules, conditions as Python text | **works with limits** | `learned_in_python.ask_a_query_about_the_rules` | `old-rules-are-text` |  |  |
| **interceptable-eql**: Interceptable: change the question or the rules between two evaluations - add, replace or take out a condition, a rule or an exception.  | EQL | **works with limits** | `changing_itself.add_a_condition` | `change-condition-of-rule-tree`, `change-first-conclusion-late`, `change-while-running`, `change-no-undo`, `change-private-names` | Private functions for replacing and taking out |  |
| **interceptable-rules-eql**: Interceptable: watch a judgement, and change a learned rule and change it back.  | ripple-down rules, conditions in EQL | **works with limits**, unmerged | `learned_in_eql.watch_while_it_judges` | `rules-unmerged`, `change-private-names`, `change-around-the-check` |  |  |
| **interceptable-rules-python**: Interceptable: replace a condition of a learned rule.  | ripple-down rules, conditions as Python text | **works with limits** | `learned_in_python.replace_a_condition` | `old-rules-no-taking-out`, `old-rules-no-watching` |  |  |
| **self-applied-eql**: Self-applied: a running program adds a rule because of what its own rules concluded, and compares before and after for all cases.  | EQL | **works with limits** | `changing_itself.a_rule_that_adds_a_rule` | `older-cases-by-hand`, `proof-by-hand` | Checking the older cases has to be written |  |
| **self-applied-rules-eql**: Self-applied: rules corrected while they are in use, with older cases checked by the engine.  | ripple-down rules, conditions in EQL | **works**, unmerged | `learned_in_eql.learned_in_two_steps` | `rules-unmerged`, `change-around-the-check` |  |  |
| **self-applied-rules-python**: Self-applied: rules corrected while they are in use.  | ripple-down rules, conditions as Python text | **works with limits** | `learned_in_python.learned_in_two_steps` | `old-rules-break-cases` |  |  |
| **self-applied-plan**: Self-applied: a plan tried without doing it, changed, checked again and undone.  | EQL | **works with limits** | `planned.tried_without_doing_it` | `plan-no-search`, `plan-is-a-list` | The search for a plan; ten lines do for small ones |  |

## Plans

| ability | with | verdict | smallest program | limits | to write | speed |
| --- | --- | --- | --- | --- | --- | --- |
| **actions**: Say what an action needs and changes, ask what can be done now, and why something cannot.  | EQL | **works with limits** | `planned.what_can_be_done_now` | `plan-no-search` |  |  |

## Where a question calls plain python

| ability | with | verdict | smallest program | limits | to write | speed |
| --- | --- | --- | --- | --- | --- | --- |
| **python-function**: Use a plain Python function as a condition. Finding things in memory works. Every other use stops, or silently knows less. | EQL | **works with limits** | `written_symbolically.same_answers` | `database-python`, `probability-python`, `compare-python`, `words-python`, `why-python`, `watch-python`, `what-if-python` |  |  |
| **symbolic-twin**: Bring everything back by writing the function so that it returns an EQL condition.  | EQL | **works** | `written_symbolically.in_a_database` | `twin-by-hand` | The function once more, in EQL; here one line |  |
| **declared-conditions**: Say for a Python function what holds before and after it, and reason with that instead. Actions declare this and it works for them. Predicates cannot. | EQL | **only possible in principle** | none | `declared-actions-only` |  |  |

## The limits

| id | what happens | kind | program | repaired by | how sure |
| --- | --- | --- | --- | --- | --- |
| `slow-in-memory` | A search in memory takes about 1,500 times as long as a Python loop with the same conditions. See speed.json. | slow | `asked_of_a_database.comparison` | open | repeated |
| `chained-comparison` | `50 < part.temperature < 70`, which is good Python, silently means only the second half.  | silently wrong | `written_symbolically.two_limits_in_one_comparison` | open | repeated |
| `nested-ors` | A condition of more than about 240 parts joined with `and_` or `or_` ends in Python's limit on nested calls.  | stops with an error |  | open | repeated, in the trust test |
| `one-engine-many-threads` | Loading the engine from two threads at once can hang.  | hangs |  | open | seen earlier, not shown by a program here |
| `database-percent` | A `%` in a searched text matches everything.  | silently wrong | `asked_of_a_database.text_with_a_percent_sign` | #712 | repeated |
| `database-exists-in-exists` | A condition inside a second 'there is' is dropped. Not yet when both are about the same kind of thing: asked_of_a_database.there_is_one_inside_another. | silently wrong | `asked_of_a_database.there_is_one_with_another_inside` | #714 | repeated |
| `database-exists-same-kind` | 'There is another part that ...' finds nothing.  | silently wrong | `asked_of_a_database.there_is_another_of_the_same_kind` | #662 | repeated |
| `database-listed-things` | A question about three listed things answers with all things of the table.  | silently wrong | `asked_of_a_database.only_what_is_in_the_list` | open | repeated |
| `database-for-all` | No 'for all'; 'there is none that does not' works instead.  | stops with an error | `asked_of_a_database.for_every_one` | open | repeated |
| `database-arithmetic` | No sums inside a condition.  | stops with an error | `asked_of_a_database.sum_in_a_condition` | open | repeated |
| `database-two-of-a-kind` | Two parts side by side in one question, as in 'the same machine made both'.  | stops with an error | `asked_of_a_database.two_things_of_one_kind` | #662 | repeated |
| `database-count-alone` | Counting everything without groups.  | stops with an error | `asked_of_a_database.count_of_all` | open | repeated |
| `database-distinct-attribute` | The different values of one attribute.  | stops with an error | `asked_of_a_database.each_only_once` | open | repeated |
| `database-python` | A Python function or property inside the condition.  | stops with an error | `asked_of_a_database.python_function` | open | repeated |
| `database-conclusions` | Conclusions drawn by a rule.  | stops with an error | `asked_of_a_database.conclusion` | open | repeated |
| `probability-two-of-a-kind` | Two different parts are taken for the same part.  | silently wrong | `asked_of_a_probability_model.two_things_of_one_kind` | open | repeated |
| `probability-first-order` | No 'there is' and no 'for all'.  | stops with an error | `asked_of_a_probability_model.there_is_one` | open | repeated |
| `probability-arithmetic` | No sums, and no comparison of one attribute with another.  | stops with an error | `asked_of_a_probability_model.two_values_compared_with_each_other` | open | repeated |
| `probability-average-under-condition` | No average under a condition.  | stops with an error | `asked_of_a_probability_model.average_under_a_condition` | open | repeated |
| `probability-highest` | No highest or lowest value.  | stops with an error | `asked_of_a_probability_model.highest_value` | open | repeated |
| `probability-text-fields` | A thing with a text field cannot be drawn.  | stops with an error | `asked_of_a_probability_model.draw_examples_of_a_thing_with_a_name` | open | repeated |
| `probability-python` | A Python function inside the condition; the message names another cause.  | stops with an error | `asked_of_a_probability_model.python_function` | open | repeated |
| `field-named-like-a-method` | A field with the name of a query method, such as `limit`, cannot be read on `a(Machine)`.  | silently wrong | `asked_of_a_probability_model.field_named_like_a_method_of_the_query` | open | repeated |
| `perception-unmerged` | The backend is on an old branch and was not run.  | unmerged |  | open | judged by reading |
| `rules-unmerged` | The engine that keeps learned rules in EQL is not merged.  | unmerged | `learned_in_eql.learns_from_cases_and_judges_new_ones` | open | repeated |
| `why-only-conclusions` | Only conclusions keep their reasons; a thing that was merely found has none.  | missing | `explained.why_a_selected_thing_came_out` | open | repeated |
| `why-wrong-in-rule-trees` | In a rule tree the reasons can be false or empty: they are those of the answer before.  | silently wrong | `explained.reasons_in_a_rule_tree` | #726 | repeated |
| `why-out-of-date` | A reason still shows the old value after the fact changed, and nobody is told.  | silently wrong | `explained.explanation_after_a_fact_changed` | open | repeated |
| `why-python` | A Python function is one opaque statement: no value and no fact is named.  | missing | `explained.why_with_a_python_function` | open | repeated |
| `rests-on-by-hand` | There is no function that asks 'what rests on this fact'.  | missing | `explained.all_that_rests_on_a_fact` | open | repeated |
| `why-not-first-only` | Only the first false statement is named.  | missing | `explained.what_was_false` | open | repeated |
| `why-not-no-culprit` | For a failed 'for all' or 'there is' no thing is named.  | missing | `explained.which_one_breaks_a_for_all` | open | repeated |
| `why-not-words` | The sentence for a false statement lacks the value that was found.  | missing | `in_words.why_not_in_words` | open | repeated |
| `watch-private-name` | Watching needs a method with a private name.  | missing | `stepped_into.watch_every_comparison` | open | repeated |
| `watch-python` | Facts that a Python function reads are not seen.  | silently wrong | `stepped_into.which_facts_a_python_function_read` | open | repeated |
| `what-if-python` | A Python function or property still sees the real fact.  | silently wrong | `stepped_into.what_if_inside_a_python_function` | open | repeated |
| `words-and-or` | 'hot, or heavy and checked' and '(hot or heavy) and checked' get the same sentence.  | silently wrong | `in_words.and_before_or` | open | repeated |
| `words-averages` | An average for each machine reads 'For each name'.  | silently wrong | `in_words.averages` | open | judged by reading the sentence |
| `words-rule-tree` | A tree of rules is said as 'Find an Alarm'.  | missing | `in_words.rule_tree` | open | judged by reading the sentence |
| `words-python` | A Python function is said as 'such that a bool, where the part of the bool is the Part'.  | missing | `in_words.python_function` | open | judged by reading the sentence |
| `words-no-reader` | Nothing reads English.  | missing |  | open | judged by looking for it |
| `source-exists-and-sums` | 'There is' and sums cannot be written as source text.  | stops with an error | `in_words.source_text_of_there_is_one` | open | repeated |
| `compare-no-function` | There is no public function for it; the translator for probability models is used.  | missing | `compared.two_ranges_exclude_each_other` | open | repeated |
| `compare-two-of-a-kind` | Two different parts are taken for the same part.  | silently wrong | `compared.two_things_of_one_kind` | open | repeated |
| `compare-truth-value` | `part.checked` alone; `part.checked == True` works.  | stops with an error | `compared.truth_value_named_alone` | open | repeated |
| `compare-text` | Texts.  | stops with an error | `compared.two_texts` | open | repeated |
| `compare-lists` | 'One of a list'.  | stops with an error | `compared.a_choice_of_a_list` | open | repeated |
| `compare-two-attributes` | One attribute compared with another, and sums.  | stops with an error | `compared.two_attributes_compared` | open | repeated |
| `compare-quantifiers` | 'There is' and 'for all'.  | stops with an error | `compared.for_all_against_there_is_one` | open | repeated |
| `compare-python` | Python functions.  | stops with an error | `compared.python_function` | open | repeated |
| `rules-lost-by-limit` | `limit`, `a(...)` or `where` after the rules drops rules.  | silently wrong | `ruled.limit_after_the_rules` | open | repeated |
| `two-conclusions-by-chance` | Of two conclusions of one rule only one comes out, which one is chance. next_rule gives both, see ruled.several_conclusions_for_one_case | silently wrong | `changing_itself.two_conclusions_written_at_once` | open | repeated |
| `many-alternatives` | A tree of 1,000 alternatives ends in Python's limit on nested calls; 200 work. See speed.json. | stops with an error | `ruled.two_hundred_alternatives` | open | repeated |
| `rule-over-rule` | A rule that asks another rule tree directly concludes nothing.  | silently wrong | `ruled.rule_over_the_conclusions_of_another` | #721 | repeated |
| `rule-feeds-itself` | A rule over its own conclusions stops after one step.  | silently wrong | `ruled.rule_that_feeds_itself` | open | repeated |
| `old-rules-break-cases` | A correction that breaks an older case is accepted without a word.  | silently wrong | `learned_in_python.refuses_a_rule_that_breaks_an_older_case` | open | repeated |
| `old-rules-label-sets` | A rule for a new label concludes the older labels too.  | silently wrong | `learned_in_python.several_conclusions_for_one_case` | open | repeated |
| `old-rules-are-text` | A condition is Python text, not parts a program can go through.  | missing | `learned_in_python.ask_a_query_about_the_rules` | open | repeated |
| `old-rules-no-taking-out` | Taking a rule out silently does nothing.  | silently wrong | `learned_in_python.take_a_rule_out` | open | repeated |
| `old-rules-no-watching` | No hook that sees a rule being judged.  | missing |  | open | judged by looking for it |
| `saved-rules-of-symbols` | Rules about a class the engine keeps track of (`Symbol`) cannot be read back from their file.  | stops with an error | `learned_in_eql.saved_and_read_back_when_the_engine_tracks_the_cases` | open | repeated |
| `one-conclusion-only` | Rules in EQL give one conclusion for a case; several labels at once are missing.  | missing |  | open | judged by reading the code |
| `proof-by-hand` | There is no function for a proof; the pieces have to be joined by hand.  | missing | `proved.no_case_is_left_without_an_answer` | open | repeated |
| `proof-steps` | Nothing over steps, loops or sums: 'every step ends in a safe state' stops.  | stops with an error | `proved.every_step_ends_in_a_safe_state` | open | repeated |
| `query-about-queries-private` | The parts of a question have private names, which a question cannot read without a helper.  | missing | `changing_itself.ask_a_query_about_a_query` | open | repeated |
| `change-condition-of-rule-tree` | A condition added to a finished rule tree leaves no answers.  | silently wrong | `changing_itself.add_a_condition_to_a_rule_tree` | open | repeated |
| `change-first-conclusion-late` | The conclusion of the first rule, added after an exception, is lost, so there are too few answers.  | silently wrong | `changing_itself.add_the_first_conclusion_last` | #725 | repeated |
| `change-while-running` | A change made while answers are being taken counts only from the next time on. The answers still to come follow the old question. | timing | `changing_itself.add_a_condition_while_it_runs` | open | repeated |
| `change-no-undo` | A question cannot be copied, so there is no undo but the opposite change.  | stops with an error | `changing_itself.undo` | open | repeated |
| `change-private-names` | Replacing and taking out need private methods.  | missing | `changing_itself.remove_a_rule` | open | repeated |
| `change-around-the-check` | A program that edits a learned rule directly goes past the check of older cases.  | missing | `learned_in_eql.change_a_number_in_a_learned_rule` | open | repeated |
| `older-cases-by-hand` | Rule trees written by hand keep no older cases.  | missing | `changing_itself.a_rule_that_adds_a_rule` | open | judged by reading the code |
| `plan-no-search` | Nothing in the engine searches for a plan.  | missing | `planned.a_step_added_because_a_condition_failed` | open | repeated |
| `plan-is-a-list` | A plan is a Python list, so EQL's own tools do not see it.  | missing | `planned.a_plan_changed_and_checked_again` | open | repeated |
| `twin-by-hand` | Nothing checks that the twin and the function agree.  | missing | `written_symbolically.same_answers` | open | repeated |
| `declared-actions-only` | Predicates cannot declare what holds before and after.  | missing |  | open | judged by looking for it |
