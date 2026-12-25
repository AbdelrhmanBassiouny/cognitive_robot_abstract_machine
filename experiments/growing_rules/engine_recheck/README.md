# Did a faulty rule engine spoil our results? Checked on 25 December 2026

**No answer, no published number and no tie changes.** On 25 December 2026 it became known that the rule engine on the main branch often answers wrongly when it is asked about many objects at once and a rule has an exception. In a comparison with random programs it was wrong for 79 of 300 plain rule trees.
Our experiments used an older version with the same kind of fault. So everything they rest on was asked again, without any language model, and compared with a plain Python reading of the same rules.

This page stands beside the finished results. None of their files was changed.

## Which version each experiment used

| experiment | version of the engine |
|---|---|
| rule questions, first run | this branch at `98c80790c3` |
| rule questions, second run | this branch at `182c19b4eb` |
| rule questions, the interactive shell | the branch `D-ui` at `b14ec34008` |
| check for room, growing knowledge, trust test (both parts) | this branch at `182c19b4eb` |
| chained test, until this check | the same |
| chained test, from now on | `experiment/repaired-engine` at `e4085b2a7a`, before any paid call |

Only the last has the repairs of the drafts 721 to 729.

## What was compared

Each line compares the engine with plain Python. Both versions were asked the same 247677 things.

| what | compared | our engine differs | repaired engine differs |
|---|---|---|---|
| rule questions: what the saved rules conclude | 3060 | 0 | 0 |
| rule questions: which rule decides | 3060 | 0 | 0 |
| rule questions: conclusions for one case, where one is right | 3060 | 0 | 0 |
| rule questions: **rows for one case, where one is right** | 3060 | **2295** | 0 |
| rule questions: cases for which a condition holds | 23562 | 0 | 0 |
| rule questions: the same two with the one new rule | 33456 | 0 | 0 |
| rule questions: what the model was shown while it answered | 600 | 0 | 0 |
| rule questions: whether its condition was accepted | 231 | 0 | 0 |
| rule questions: verdicts and counts behind the published table | 810 | 0 | 0 |
| growing knowledge: each entry by itself | 71280 | 0 | 0 |
| growing knowledge: entries named during the runs | 24 | 0 | 0 |
| trust test: each new entry by itself | 43200 | 0 | 0 |
| trust test: the whole saved knowledge | 1200 | 0 | 0 |
| trust test: plans chosen during the runs | 1720 | 0 | 0 |
| trust test: rules said to differ from their words | 144 | 0 | 0 |
| chained test, as prepared: each named conclusion and plan | 58730 | 0 | 0 |
| chained test, as prepared: decisions, against its truth program | 480 | 0 | 0 |

The shell was checked with its own engine: 0 of 3060 conclusions and 0 of 6096 conditions differ. 24 times a condition stopped with an error, which the report on the rule questions already says.

**The language model never saw a wrong answer of the engine** while it worked. So nothing has to be repeated.

## Why the fault did not reach us

- Our programs always ask about **one case at a time**. The bad fault is that an exception that holds for one object also takes the conclusion away from another. With one object there is no other.
- The second fault did occur, 2295 times: the engine gives additional empty rows. Our program looks only at rows with a conclusion, so nothing came of it.

**This is luck of how we ask, not proof that the engine was right.** With many objects at once our version is worse than the main branch: 137 of 300 plain rule trees come out wrong. Nobody should take our results as a sign that the engine is sound.

| random programs that ask about many objects, wrong of 300 | our version | main branch | repaired |
|---|---|---|---|
| plain rule trees | 137 | 79 | 0 |
| rule trees without a first condition | 300 | 300 | 0 |
| rule trees over a query | 130 | 169 | 0 |
| rule trees that are read in turn | 181 | 139 | 51 |
| variables over one query | 148 | 148 | 148 |
| a variable over a query with a limit | 225 | 225 | 225 |

So the repaired version still has open faults. None lies on a way that our tests use. The programs are those of `krrood/scripts/compare_random_eql_programs.py` on the branch `test/eql-random-comparison`.

## What this check cannot show

- The plain Python reading was written by the same author as the experiments. At first it differed from the engine in two places, 161 of 600 and 14 of 16 comparisons; both times the reading was wrong and not the engine: it took the rules of a file in the wrong order, and it looked plans up by a name that came twice.
- It covers the rules that were saved and the cases that were stored, not every rule somebody could write.

## Doing it again

`python recheck.py "<a name for the engine>" <file for the result>` asks the version of the engine that is installed, in one to three minutes. It needs the folders `chained_knowledge`, `growing_knowledge`, `trust_test`, `long_run` and `../costly_tries` on the path for modules, and mujoco.
`shell_rules.py` does the same for the shell and needs the engine of `D-ui`. The results are in the folder [results](results); `test_engine_recheck.py` shows that a wrong conclusion would be noticed.
