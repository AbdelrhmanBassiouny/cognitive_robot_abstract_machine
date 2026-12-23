# Judge report: physical causes pilot

Verdict: the attribution counts stand. "Attribution is worth it" does not.

## Scripts

Run them from this folder.

`recompute_pilot_numbers.py` needs only Python. It reads `../results` and writes the rules again
without `score.py`.

    python recompute_pilot_numbers.py

`rerun_recoveries.py` simulates. It needs robosuite 1.5.2, mujoco 3.3.1, numpy 1.26.4 and
scikit-learn (used here: Python 3.13.18, scikit-learn 1.10.0), 4 processes and a few minutes.

    python rerun_recoveries.py new_recoveries new_recoveries.json
    python rerun_recoveries.py probing probing.json

`new_recoveries.json` and `probing.json` are the results the numbers below come from. The re-run covers
the 28 solvable one-fault runs and the 9 successful runs with at most one fault.

## Numbers

All of the pilot's numbers were recomputed and match: threshold rule 39/54, with probes 49/54, language
model 26 single answers right and 48 first-named right, 28 solvable, probe then recover 26 in 34.2 s,
everything 26 in 52.3 s, three retries 0.

Recoveries on the 28 solvable runs, re-run:

| Recovery | solved | mean robot time |
|---|---|---|
| everything at normal speed (new) | 21 (21 with a second noise seed) | 23.6 s |
| normal speed, then everything if that failed (new) | 26 | 36.5 s |
| everything | 26 | 52.3 s |
| probe, then the suited recovery | 24 | 34.2 s |

## What falls

1. **The time gain.** Trying normal speed first and everything after a failure needs no attribution and
   solves 26 of 28 in 36.5 s. Against it, probing saves about 6 %, not 35 %; the decision rule asked for
   25 %. Everything at normal speed alone misses all 5 sluggish-arm runs.
2. **"Solves as many as everything" is fragile.** Re-run, probing solves 24 and everything 26: 7 points
   apart, outside the 5-point bar. All 37 first attempts had the pilot's outcome, but none had identical
   evidence, so one or two runs either way is noise.

## The success check accepts a lying can

`judge_success` never checks that the can is upright. In the saved pilot, p003, p022, p057 (no fault)
and p009 (missing "open") end with the can's centre at 0.845, which is lying (standing is 0.86); so do
f001 and d059. So 5 of the 8 fault-free runs left the can standing, and "a missing open step did no
harm" is doubtful. The recovery counts barely change. The study should say whether lying counts.

## Weaker than written

- **The source can mostly be told apart.** The count stands, but 9 of the 54 are read off the robot's
  own settings: a wrong plan is compared with the correct reference plan, and a wrong closing width shows
  in the commanded value. Without them the rule is right in 30 of 45 (67 %, under the 70 % bar) and with
  probes in 40 of 45 (89 %).
- **Probing helps.** The 19 points hold. The perception probe relies on a wrist camera that by
  construction always names objects rightly and is untouched by every perception fault.
- **Retries solve none.** True, but built in: every fault but the external ones is permanent.
- **Language model 26 against rule 39** mostly measures hedging: by first guess it is 48 against 49 with
  probes, and it had no development runs and no probes. Acting on its first guess alone solves 21 of 28
  in 27.7 s, so probing buys about 5 runs.

## Fixed before the pilot?

Git shows the thresholds committed (cf4129e3a) before the pilot's results. It is one author and one
morning with self-reported times, so it cannot show that no pilot seed was run earlier. Changed after
pilot runs were seen: the drive home before probes and recoveries (a real bug, disclosed), the reader
prompt and the who-caused-it table.

Not said in the study: the fix flipped the outcome. With the stuck arm, probing solved 16 of 25 and
then 19 of 28 against everything's 23 and 24, so decision rule 4 failed. Source naming hardly moved
(48-49).

## What the methods see

Neither a fault, a seed nor the true state reaches `evidence.py`, the trace or the probes, and run names
are shuffled. The exceptions are the reference plan and the ideal wrist camera above. "Factory
parameters" restores a nearly true calibration (disclosed).

## Faults the rule would get wrong

The faults and the rules have one author, which says little about generality. From reading the code, not
run:

- perception: the camera sees nothing at the end (called external); a height or orientation error, or a
  shift under 2 cm that still spoils the grasp (no matching rule)
- parameter: wrong goal compartment (no source); wrong grip force (called capability or object); wrong
  grasp height
- object: a can wider than 5.3 cm (called capability)
- external: a push during the lift or transfer that knocks the can out of the hand (likely called object)
- control: a fault that starts after the move above the can (the lag test never sees it)
- plan: the right steps with a wrong target (`plan_differs` stays 0)

One case did happen: the weakest weak gripper (p049) is called object.

## Could not check

- `results/pilot/score.txt`, the traces and `example_of_success.txt` are not committed (`*.txt` is
  ignored), though the study cites them. So what the language model and coraplex read, and "155 of 155
  citations", cannot be verified from the repository.
- How the language model readers were kept blind is not recorded.
- Everything at normal speed was measured on the 28 solvable and the successful runs only, not on the
  other failed ones.
