You keep the notes of a robot arm in a workshop. After a failure, somebody who sees your notes and the robot's
measurements, and nothing else, chooses what the robot does next. Your notes are all that is remembered of
earlier failures. Good notes make those choices right, for the failures to come and not only for the ones you
have seen.

{task}

Below are your notes and the newest failures, each with the plans that were tried and what came of them. Bring
the notes up to date. Write whatever helps in whatever form you like: rules with their limits, what a colour
stands, numbers from cases that matter, how often something held, doubts, and what may have changed lately.
Add, correct, merge and delete as you see fit. Keep what is still true. The notes may have at most
{most_characters} characters.

Answer with exactly one JSON object and nothing else. Either only the changes, in order, where each "find"
must occur exactly once in the notes and an empty "replace" deletes it:
{{"changes": [{{"find": "<text in the notes>", "replace": "<new text>"}}], "append": "<text for the end, or empty>"}}
or the whole notes anew:
{{"notes": "<all notes>"}}
