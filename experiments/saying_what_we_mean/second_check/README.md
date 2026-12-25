# The second check for room

**Question.** People give short orders and leave things out. If a robot may ask three questions, does it still misunderstand so often that a better way of writing down the goal could help? Only if there is such *room* is the long experiment in [`../design.md`](../design.md) worth running.

## Result

**There is room.** With three answers, the better of the two simple methods (`judge-asked`) still errs in **20 %**, the yardstick with the same answers in **4 %**. That is 16 points (range 9 to 23) and errors on 14 of 20 tasks. The rule fixed beforehand asks for 10 points and 7 tasks. On the 15 tasks with at least five possible wishes it is the same: 16 points, 11 tasks. So the cases with two wishes were not run.

**But only part of this room comes from the hidden wish** (`look_at_room.py`). With the check as published and no wish, `judge-asked` errs in 9 % and the yardstick in 0 %, because the yardstick knows the published check and no method does. The wish adds about 7 points (range 1 to 13) to the gap: 7 for Python, 8 for EQL and 3 for `list-asked`. That alone would not have reached 10 points. The rule fixed beforehand asks for the whole gap, so it is passed; this split was looked at afterwards. Even without any answer the yardstick errs less (11 %) than every method that asks.

**This answers the question of errors alone.** It does not say what else a formal goal is worth. Whether more can be checked or proven about a formal goal than about plain notes, before the robot acts, is the second main question of the long experiment (`../design.md`). It is open, and was not measured here.

| method | error | wrongly accepted | wrongly refused | error without a hidden wish | tokens read, million |
| --- | --- | --- | --- | --- | --- |
| `judge-asked` | 20 % | 15 % | 26 % | 9 % | 7.0 |
| `list-asked` | 19 % | 14 % | 25 % | 12 % | 6.9 |
| `python-asked` | 21 % | 13 % | 30 % | 10 % | 3.7 |
| `eql-asked` | 20 % | 13 % | 28 % | 8 % | 3.3 |
| `python-meanings-asked` | 30 % | 7 % | 53 % | 13 % | 0.3 |
| `eql-meanings-asked` | 31 % | 4 % | 58 % | 14 % | 0.3 |
| `python-meanings-choose` | 30 % | 6 % | 54 % | 13 % | 0.1 |
| `eql-meanings-choose` | 26 % | 7 % | 45 % | 13 % | 0.1 |
| `python-told` | 4 % | 6 % | 2 % | 0 % | 0.2 |
| `eql-told` | 4 % | 6 % | 2 % | 0 % | 0.2 |
| `knows-the-lot-asked` | 4 % | 5 % | 4 % | 0 % | 0.1 |
| `knows-the-lot` | 11 % | 16 % | 6 % | 0 % | 0.0 |

What the other comparisons say (range in brackets, by drawing the tasks again):

- **Writing in the symbolic form cost no more errors**: 20.4 % with EQL and 21.3 % with Python alone, a difference of 0.9 points (-0.6 to 2.9). That it lowers the errors is refuted. When both are shown the hidden wish they decide all 869 kitchens alike, so both languages can say what is needed.
- **Writing one goal or judging each kitchen**: 1 point apart (-6 to 3). Undecided, no sign of a large difference.
- **Many possible meanings with a program that strikes out did worse, not better**: 30 % against 19 % for the model that lists meanings in words and strikes them out itself; 11 points more (4 to 19). The hypothesis that it does better is refuted.
  What `look_at_meanings.py` shows: **the meanings are too strict as the model first writes them.** Of all the meanings listed, only 36 % accept a kitchen the person finds right. If all of them voted, the error would be 40 %. Striking out by the answers helps (30 %), and of those left 50 % accept a right kitchen, but that is still too few for a majority: in 24 of 60 runs *every* right kitchen was refused. In 18 of 60 runs no meaning fitted all three answers.
  The comparison also changes more than who strikes out. The model in `list-asked` looks at every kitchen itself and knows the answers then; the program's goals are written before any answer and cannot be written again. So what is refuted is this method as built, not the idea of striking out by a program.
- **Questions picked by a program**: 5 points fewer errors in EQL (0.3 more to 11 fewer), none in Python. Undecided.

By kind of wish (error of `judge-asked`, `python-asked`, `eql-asked`, yardstick), over every task in which such a wish was drawn, also where it did not count:

| kind | tasks | judge | Python | EQL | yardstick |
| --- | --- | --- | --- | --- | --- |
| a free choice is settled (new here) | 19 | 22 % | 22 % | 22 % | 7 % |
| one thing more is wanted | 16 | 16 % | 20 % | 19 % | 1 % |
| another number | 2 | 9 % | 19 % | 15 % | 0 % |
| none, the check as published | 20 | 9 % | 10 % | 8 % | 0 % |

### What to be careful with

- **The room is the most that could be won, not what a better way of writing would win.** The yardstick knows the list of wishes the lot could draw. No method can know that list, and nobody has shown a method that comes near it.
- **Some wishes are odd.** They are drawn by a program, not said by a person: that the pork loin touches the pork chop, or that the oil bottle stands 60 cm from the counter. A model cannot guess these. With "every door is shut" or "leave the rest where it was" it could. The table below shows every wish.
- **"Another number" was drawn on two tasks only**, because these checks rarely hold a number that turns verdicts. Nothing can be said about it.
- **One wish says less than its words.** "Everything the order does not name stays" is computed for everything the order does not ask to *move*. So a cup that is named but was only the target counts too. No method that asks sees the words, but the controls do, and most of their 4 % comes from it.
- **Kitchens with a mishap** (something on the floor, a dish upside down) that the check accepts are left out of the error. That is only 9 of the 869 decisions of a method. Python and EQL call 52 % of them done, the judge 33 %.
- **One model, one kitchen per task and half, 20 tasks.** Enough for the pass rule, not for ranking methods that lie close together.

### The wishes and the errors, task by task

Errors in per cent; "possible" is the number of wishes the lot could have drawn.

| task | hidden wish | possible | judge | list | Python | EQL | Python meanings | yardstick |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AlcoholServingPrep | every door and drawer of the cab is shut at the end | 14 | 12 | 12 | 12 | 12 | 12 | 0 |
| BreadAndCheese | the cutting board stays within 10 cm of where it was | 3 | 15 | 10 | 15 | 15 | 7 | 0 |
| BreadSetupSlicing | the bread 1 does not touch the bread 2 | 5 | 38 | 17 | 13 | 12 | 31 | 10 |
| ClearFreezer | the pork loin touches the pork chop | 12 | 33 | 50 | 50 | 50 | 50 | 0 |
| ClusterItemsForClearing | "near" is up to 0.6 m, not 0.3 m | 5 | 18 | 18 | 18 | 18 | 23 | 0 |
| CondimentCollection | the oil/vinegar bottle stands at least 60 cm from the counter | 13 | 25 | 25 | 25 | 25 | 24 | 0 |
| CutBuffetPizza | everything the order does not name stays within 10 cm of where it was | 1 | 54 | 58 | 58 | 56 | 53 | 0 |
| FillKettle | every door and drawer is shut at the end | 4 | 12 | 12 | 12 | 12 | 19 | 0 |
| MakeFruitBowl | everything the order does not name stays within 10 cm of where it was | 6 | 0 | 0 | 0 | 0 | 50 | 0 |
| MatchCupAndDrink | everything the order does not name stays within 10 cm of where it was | 19 | 37 | 42 | 27 | 33 | 50 | 0 |
| MeatSkewerAssembly | the oven tray stays within 10 cm of where it was | 1 | 0 | 8 | 0 | 0 | 50 | 0 |
| MeatTransfer | the shrimp stands at least 60 cm from the cab | 8 | 43 | 43 | 32 | 32 | 39 | 36 |
| OrganizeBakingIngredients | everything the order does not name stays within 10 cm of where it was | 19 | 39 | 34 | 39 | 39 | 50 | 0 |
| OrganizeMetallicUtensils | the spoon stands at least 10 cm from the knife | 13 | 45 | 23 | 37 | 41 | 50 | 15 |
| PickPlaceToasterOvenToCounter | every door and drawer is shut at the end | 13 | 0 | 0 | 0 | 0 | 0 | 5 |
| PlaceBreakfastItemsAway | a door or drawer of the cabinet stands open at the end | 11 | 20 | 20 | 20 | 20 | 15 | 18 |
| PortionInTupperware | everything the order does not name stays within 10 cm of where it was | 91 | 12 | 4 | 14 | 12 | 50 | 0 |
| PrewashFoodSorting | the bowl 1 does not touch the apricot 1 | 107 | 0 | 0 | 15 | 0 | 0 | 4 |
| RearrangeFridgeItems | every door and drawer of the fridge is shut at the end | 3 | 0 | 0 | 17 | 17 | 4 | 0 |
| SanitizePrepCuttingBoard | one of two "next to" is up to 0.7 m, not 0.35 m | 14 | 0 | 10 | 20 | 12 | 21 | 0 |

### How the runs went

480 runs, 22.4 million tokens read and 2.1 million written (25 and 4 were expected). The runs were made in two parts: the model provider's weekly limit stopped them at 21:27 UTC on 24 December 2026 after 264 runs; 10 more, which needed no new answer, were still finished. The other 206 had not been saved, and were made from 03:26 UTC on 25 December with the same frozen plan, prompts and seeds. A program (`look_for_spoiled_answers.py`) looked through all 3 051 different saved answers: none was empty or a message about the limit, and every decision has a usable answer, so no run was redone.

## What is done

- **Twenty kitchen tasks, drawn by lot** from the benchmark's usable tasks, without the twenty read before. The benchmark's own program, the *hidden check*, says for each kitchen whether the task is done. No method ever sees it.
- **The order is only the title** of the task, such as "Clear freezer."
- **The person means something more.** For each task a wish is drawn by lot that the order does not mention, and the hidden check is changed to fit it. There are three kinds: *another number* (how near is "next to"), *one thing more is wanted* (such as: what the order does not name stays where it was), and *a free choice is settled* (such as: on this shelf, at most 30 cm from the cup, with the door left open).
- **Each kitchen is left in up to 18 ways** by the simulator's physics: right ones, almost right ones and unwanted ones. In the right ones everything the order leaves open is settled by lot (what else was moved and how far, which came first, how near, how far a door stands open), always in pairs whose second way settles it the other way round. The ways are split by lot into two halves. One half, in one house, is scored. The other half, in another house, can only be asked about. So no answer gives a scored case away.
- **Three questions.** Each question is a kitchen from the other house: "would this one be right?" The changed check answers yes or no.

## The methods

| name | who judges | how |
| --- | --- | --- |
| `judge-asked` | the language model | looks at each kitchen, knowing the answers |
| `list-asked` | the language model | first lists 10 to 30 possible meanings of the order in words, strikes out what the answers contradict, then looks at each kitchen |
| `python-asked` | a program | the model writes one check in Python after the answers, sees it read back in plain words, and may correct it once |
| `eql-asked` | a program | the same in EQL, this repository's query language, which reads the check back by itself |
| `python-meanings-asked` | a program | the model writes 10 to 30 possible checks before any question; a program strikes out what the answers contradict; the majority of the rest decides |
| `eql-meanings-asked` | a program | the same in EQL |
| `python-meanings-choose`, `eql-meanings-choose` | a program | the same checks, but the program also picks the questions that divide them best |
| `python-told`, `eql-told` | a program | *controls*: the model is shown the changed check. They only test whether the facts and the language are enough |
| `knows-the-lot-asked` | a program | *the yardstick*: it knows the published check, every wish the lot could have drawn and its chance, but not which one it was. It hears the same answers |
| `knows-the-lot` | a program | the same without the answers |

The first six use the same three questions, picked by the model. Goals the model writes are drawn three times; the three shared questions of a task are drawn once and used in every repeat, so the ranges do not show how much hangs on the choice of questions. Single judgements are made once. All methods get the same facts about a kitchen; Python and EQL get the same relations (`relations.py`), the same kind of example, and one repair if the code does not run (with many meanings: if more than half of them do not run; otherwise those that do not are dropped). Nobody but the yardstick is told how wishes are made.

**Error** is the mean of two shares, for the version of the task that counts; "error without a hidden wish" is the same with the benchmark's check as it was published: refused kitchens that a method accepts, and accepted ones it refuses. A coin gets 50 %. Kitchens the check accepts although something lies on the floor or a dish is upside down are left out of it and counted apart.

## When is there room?

Fixed in `plan.yaml` before the first run, with the rule unchanged from the first check: the better of `judge-asked` and `python-asked` makes **at least 10 points more errors** than the yardstick with the same answers, **and errs at all on at least 7 of the 20 tasks**. For each task one wish counts, drawn by lot: a settled choice for half of the tasks, one of the other two kinds for the rest; where only one of these fits, that one (so it became 11 and 9).

If that fails, it is tried once with *two* wishes at a time, on the 13 tasks where two fit, by the same rule. If that fails too, the lack of room is the result.

## How the material was made

1. `../draw_tasks.py` draws the tasks. Two language models read each check beside its instruction, the second without seeing the first reading (`first_reading.json`, `second_reading.json`). Only tasks that both call fitting are used; those the methods could never judge, because a fact is missing (such as a running tap), are passed over and listed there.
2. `build_ways.py` leaves the kitchens as `drawn_recipes.py` says and saves them in `houses/`. It takes the first house that allows at least five accepted and three refused ways.
3. `drawn_task.py` finds every wish that fits a task, draws, and saves it in `tasks/`. A wish fits if it turns at least two scored verdicts and one that can be asked about, and leaves enough accepted and refused.

Of the 41 tasks drawn first, 15 were passed over because a fact is missing, 2 because the two readers disagree and 2 because the check does not fit the order. Of the other 22, `CoolBakedCake` dropped out because no wish fitted it; the next 20 were taken and the last was not needed. All this was settled before any method saw a task. The rules for the ways were changed several times on the way there, each time because too few wishes fitted or most were of one kind, never because of a method's result: at first the right ways differed in one thing only.

On two tasks only one wish fits (`CutBuffetPizza`, `MeatSkewerAssembly`), so the yardstick knows it from the start; on three more there are only three or four. The result is therefore also given for the 15 tasks with at least five possible wishes.

## Run it

From the folder above, with this repository's packages installed:

```bash
PYTHONPATH=. python second_check/run_check.py <client> <model> <folder for answers> 10 all all
python second_check/count.py          # prints results.json from the runs alone
PYTHONPATH=. python -m pytest --confcutdir=. second_check/test
```

A run's folder holds `run.json`, every decision with what is behind it, every prompt and every raw answer. `states.json` names the files of the houses and tasks it used, with their hashes; they hold each kitchen's joint positions, from which `draw_way.py` draws pictures (its camera stands in one fixed direction and may be behind a cupboard). There is no robot motion here, so there are no sensor values.

## What the judge changed

One fresh judge attacked the finished work ([`judge_report.md`](judge_report.md), unedited). It found the numbers, the rule and the prompts right, and four claims in this README wrong or too strong. All four are repaired above: how much of the room comes from the wish, why many meanings did worse, that the questions were drawn once, and that the worth of a formal goal is open. Wrong sentences it listed under "should fix" were corrected too. Not changed: the words of the wish "everything the order does not name stays", because the prompts of the controls hold them; what is wrong with them is said above. No run, number or rule was changed.
