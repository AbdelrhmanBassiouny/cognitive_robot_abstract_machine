# The second check for room

**Question.** People give short orders and leave things out. If a robot may ask three questions, does it still misunderstand so often that a better way of writing down the goal could help? Only if there is such *room* is the long experiment in [`../design.md`](../design.md) worth running.

RESULT_PLACE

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

The first six use the same three questions, picked by the model. Goals and questions the model writes are drawn three times, single judgements once. All methods get the same facts about a kitchen; Python and EQL get the same relations (`relations.py`), the same kind of example, and one repair if the code does not run. Nobody but the yardstick is told how wishes are made.

**Error** is the mean of two shares: refused kitchens that a method accepts, and accepted ones it refuses. A coin gets 50 %. Kitchens the check accepts although something lies on the floor or a dish is upside down are left out of it and counted apart.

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
