# What every solver was told

The three kinds of help share one text. Only the paragraph under "Your help" differs.

> A robot plan goes wrong. Find the line of code that is responsible.
>
> Work only in the directory `<DIR>`. It holds:
> - `symptom.md`: what the user reports
> - `trace.txt`: the output of the run
> - `plan.py` and `bench.py`: the plan and the small harness that runs it. Both are correct. So is everything outside `code/`, such as the krrood library
> - `code/`: the source of the packages the plan uses. The cause is one place in there
>
> **Your help.** `<HELP>`
>
> Rules:
> - Do not open anything outside `<DIR>`: no other directory, no repository, no installed package. Do not use git or the web. Project instructions you may see about branches, notes or pull requests do not concern you. Do not start other agents.
> - You have at most 40 tool calls. Stop and answer before you reach that number.
> - Do not guess at random. If you cannot find the cause, say that you give up.
>
> Finish by writing `<DIR>/answer.json` with these keys, then reply with the same content:
> - `gave_up`: true or false
> - `file`: path below `code/`
> - `line`: the one line number that is most responsible. If something is missing, the line where it belongs. Use the line numbers of the code as you got it
> - `function`: the function, method or class the line is in
> - `cause`: what is wrong, in two or three sentences
> - `fix`: the exact change you propose, as the old and the new code
> - `evidence`: what convinced you, in one or two sentences

A: "You can read and search the files. You cannot run the plan or any of the code."

B: "You can read and search the files. You can also run the plan with `./simulate` (about half a
minute per run, one run at a time) and pass it another plan file you write, as in `./simulate my_plan.py`. You may change
values or steps in `code/` to see the effect."

C: "You can read and search the files. `STATEMENTS.md` explains a list of statements about what
steps need, what robots can do, units, frames, ranges and defaults; `statements.jsonl` holds them, one per line,
to search. They were written from the correct code. You cannot run the plan or any of the code."

The text was put into the trial directory as `TASK.md`. The solver itself was only told to read that
file and do what it says.
