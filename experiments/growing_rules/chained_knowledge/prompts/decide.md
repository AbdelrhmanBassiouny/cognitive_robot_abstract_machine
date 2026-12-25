{background}

{meaning}

{knowledge}

For each failure you get: which plan do the entries lead to at its station? Answer from the entries as they are, also where you think that a plan is bad.

The measurements have noise. Its size is:

{noise}

There are three kinds of answer:

- the name of the plan that the entries lead to, in exactly the names above;
- "nothing" when they lead to no plan;
- "not certain" when the answer would be another one if some of the measurements were different by up to twice their noise. For example, with a noise of 1 a value of 8 can be anything
  between 6 and 10; if a limit at 9 decides about the plan, the answer is "not certain".

{look_ups}

Your final answer is exactly one JSON object and nothing else, with one item for every failure and the entries that lead to the answer:
{{"answers": [{{"failure": 1, "answer": "SLOW", "entries": [12, 480], "because": "<one short sentence>"}}, ...]}}
