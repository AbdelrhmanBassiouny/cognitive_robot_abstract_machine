# Should each oven job state and check what it needs? A look at others, and a harder test

27 December 2026. Nothing was run for this. It follows [the first oven chain](first_chain.md) and [the return to the start posture](start_posture_between_jobs.md).

## Recommendation

**Do not make "each job states and checks its conditions" a research step.** The idea is from 1972 and well tested. On our chain it has nothing left to win: with the simple repair, 5 of 5 chains were done once the food was on the tray. Instead:

1. **Use the known part now, as engineering.** Before and after every job, the robot checks all goals reached so far and redoes a lost one.
2. **Run the harder test below only if you want numbers** on whether stated *needs* add to that. I expect yes in one situation and no in the other.
3. **The food job is the bigger loss.** It ended 5 of the last 10 chains, 4 of them because the food was too wide. No condition makes it fit.

## The real problem behind the rack

As far as the replays show, the rack failed mainly for one reason. The robot chooses where to stand with its torso *as the last job left it* (`oven.py:125`; `stands.py:210` moves only the base while it tests places). The push then lowers the torso to 2 cm (`oven_rack_push.py:137`). So free space is tested in one posture and used in another. Testing it with the lowered torso should remove this cause; I have not tried it.

Stated conditions would not have found this: somebody must first know that the torso matters, and then can simply repair it.

## What is solved, partly open, and not found

**Solved, simply use it**
- Stating needs and results, checking after each action, then going back or skipping ahead: PLANEX, behaviour trees, RLDS.
- Resting the arm after each skill. M3 calls this common.
- Checking a step and retrying: 11 % to 25 % in LADDER, 30 % with a perfect check.

**Partly open**
- **Wrong checks.** In TP-VQA, a planner that never looked beat two methods with poor checks.
- **Putting the scene back.** In the skill seams study, homing the arm hardly helped; restoring drawers and objects did. For us homing was enough; their skills are learned from images, ours are not.
- **Retry or repair?** In the same study, repair made some chains worse. In Goal2Skill, repair after a diagnosis beat plain retry, 28 % to 17.5 %, on only two tasks.
- **Needs nobody wrote down.** RecoveryChaining calls learned ones brittle and did better without them.

**Not found in what I read**
- A comparison of stated needs against re-checking all goals, with the same skills and tries.
- A count of what a person had to write, or home robots measured over weeks.

Not found does not mean new.

**Against the idea:** in RLDS, checking all the time did no better than replanning (both 100 %, 10 trials). In LADDER, even a perfect check reached only 30 %, because the skills failed. There, work undone later was at most about 8 % of all steps, though 13 to 24 % of what the best system lost.

## What this repository has

| What | Where | What is missing |
| --- | --- | --- |
| Needs checked before an action, with an error in words | `sink_actions.py:510`, `:539` | used only at the sink |
| A result checked after an action | `sink_actions.py:900` | one action, written by hand |
| Needs *and* effects of an action, for planning | `assertive_knowledge_action.py:58`, `:65` (krrood) | used only in krrood and its tests, by no robot action |
| Start and fail conditions of every step | `cramph/node.py:1917`, `:1999` | they are about steps of one plan, not what a job leaves behind |
| Trying again, or inserting a repair | `failure_handling.py:204`, `plan_transformation.py:324` | they start only after an *error*; the unnoticed failures raised none |
| The oven state each job starts from | `oven_chain.py:70` | only sets up the test |
| Whether a job is done | `oven_chain.py:295` | only for the report; the robot never asks |

## A fair, harder test

Stated needs could matter where a need is **nobody's goal**, where a goal must be **undone on purpose** to repair another, or where the robot **holds something** and cannot safely go home. I leave out the last: it needs a new skill for putting things down, whose failures would hide the answer.

**Situations:** a person changes something between two jobs.

- **Door shut.** Before the food job, somebody pushes the rack in and shuts the oven, as people do. The food job needs both open, and that is no job's goal. This can favour stated needs.
- **Rack out.** After the rack job, somebody draws the rack out, as our robot's own hand did in 5 replays. Re-checking goals should be enough here.
- **Nothing happens.** To count false reports and needless work.

**Arms.** All include the simple repair; the last three may do two extra jobs per chain.

| Arm | What it adds |
| --- | --- |
| Repair | nothing |
| Retry | checks the job's own goal afterwards, one retry |
| Goal list | checks all goals so far before and after each job, redoes a lost one. **The strongest simple rival** |
| Stated needs | also checks each job's needs, and does the job that brings about a missing one |

Two hand-written lines in the food job ("if the door is shut, open it; if the rack is in, pull it out") would do the same here. So the test can show that needs must be written *somewhere*, not that our way of writing them is better.

**Measures:** whole chain done, by the rules used before; failures noticed, missed and wrongly reported; damage, now also presses on door and rack; conditions and lines a person wrote. The robot checks from the positions it is told, never with RoboCasa's judge.

**Wide food:** only seeds whose food fits the gripper (7.9 cm), decided before any run. Skipped seeds are listed.

**Seeds:** the first 15 that fit, from 50 on, the same for all arms. The exact McNemar test needs 6 seeds that all differ the same way (p = 0.03). If stated needs work on 53 % of seeds and the goal list on none, 15 seeds show it with 90 % chance.

**First a gate:** opening the door and pulling the rack out, 10 seeds each. I found no counted measure of either, and a test of the pull fails on one machine (pull request #755). Below 8 of 10, repair the skill first.

**What I expect**, chains done of 15:

| Situation | Repair | Retry | Goal list | Stated needs |
| --- | --- | --- | --- | --- |
| Door shut | 0 | 0 | 0 | 8 (5 to 11) |
| Rack out | 0 | 0 to 2 | 12 | 12 |
| Nothing happens | 12 | 12 | 12 | 12 |

The 12: the food job worked on 5 of the last 6 seeds that fitted. The 8: I assume 80 % each for opening and pulling. My guesses: 65 % chance that stated needs win by 6 seeds or more with the door shut, 5 % with the rack out, and under 5 % that the result is new to the field.

**Not worth it if** stated needs win by fewer than 6 seeds with the door shut, or lose more than 2 chains to the goal list elsewhere, or report more than 1 false failure in 15 quiet runs.

**Cost:** four small pull requests (goal checks and rivals; changes by a person and presses; stated needs; measure and results). Up to 180 runs of 6 to 22 minutes, three at a time: 6 to 22 hours of computing.

## Limits

- One kitchen, one robot. I chose the situations, and "door shut" is built so that a goal list cannot solve it.
- The robot is told every position, so its checks are almost never wrong. In a home they would be. **If you want research here, that is the better question:** when does checking do more harm than good?
- I read most sources only in part, as the table says.

## Sources

"Parts" means the abstract and searched passages. "–" means I did not see it in what I read.

| Source | States | Checks while running | Who writes the conditions | Recovers by | Numbers | Where it breaks | Read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [PLANEX, in Nilsson's Shakey report](https://ai.stanford.edu/~nilsson/OnlinePubs-Nils/shakey-the-robot.pdf) (1984; the 1972 paper did not open) | needs and effects of each action | after each action, which rest of the plan can still run | a person | an earlier or later action, else replanning | – | trusts its model of the world | parts |
| [Behaviour trees with backchaining](https://arxiv.org/abs/1611.00230) (2018) | needs and results | all the time | a person | adds the action that brings about the missing need | two simulated scenes, no rates | assumes an order without conflicts exists | parts |
| [RLDS](https://arxiv.org/abs/1908.01896) (2019) | needs, run conditions, effects | all the time | a person | the best action that can run now | drawer disturbed: 0 % without replanning, 100 % with it, 100 % reactive (10 trials) | assumes skills that converge | parts |
| [Task and motion planning, survey](https://arxiv.org/abs/2010.01083) (2020) | needs and effects, with geometry | mostly nothing, it plans | a person | – | survey | names uncertainty as a central open issue | abstract, one section |
| [Neuro-symbolic skills](https://arxiv.org/abs/2206.10680) (2022) | needs and effects | – | learned; the words are given | – | beats six others in four domains | needs demonstrations and given words | abstract |
| [T-STAR](https://arxiv.org/abs/2111.07999) (2021) | nothing in words; learns start and end states | nothing | learned | none; trains skills to end where the next can start | 0 to 56 %, 59 to 87 % | retrains the skills | parts |
| [STAP](https://arxiv.org/abs/2210.12250) (2022) | how likely each skill works | – | learned | plans the skills together | 97 % on one problem | hidden or changing scenes | parts |
| [Habitat 2.0](https://arxiv.org/abs/2106.14405) (2021) | needs and effects for a perfect planner | – | a person | none | names the "hand-off problem" | one skill leaves the next badly placed | parts |
| [M3](https://arxiv.org/abs/2209.02778) (2022) | start states of each skill | – | set in training | none; rests the arm after each skill and widens start states | 71 % against 57 %; 55 % against 31 % in new layouts | too wide start states make skills worse | parts |
| [RecoveryChaining](https://arxiv.org/abs/2410.13979) (2025) | nothing in words | a failure detector | nobody; learned by trying | a learned move back to where a skill works | 70 to 90 %, 51 to 83 %, 38 to 57 % | needs many simulated tries | parts |
| [BOSS](https://arxiv.org/abs/2502.15679) (2025) | what earlier skills changed | – | the benchmark | none | skills lose 34 to 67 % after a change | more data did not solve it | parts |
| [Skill seams](https://arxiv.org/abs/2610.10810) (2026) | nothing in words | learned progress | nobody | learned repair of the scene | 8 to 27 %; home and retry 13 %; perfect reset 52 % | made some chains worse; loose objects stay open | most |
| [Inner Monologue](https://arxiv.org/abs/2207.05608) (2022) | nothing fixed | success and objects, after each step | a language model reads the feedback | retry or new plan | real kitchen: 31 to 60 % | depends on the skills and detectors | parts |
| [DoReMi](https://arxiv.org/abs/2307.00329) (2024) | conditions during a step | every 0.2 s | a language model | new plan at once | hardest stacking: 31 % none, 75 % check after the step, 86 % check during it | a wrong or late detector | parts |
| [Code-as-Monitor](https://arxiv.org/abs/2412.04455) (2025) | conditions as code | all the time | a vision-language model | new plan | 28.7 % higher success under strong disturbance | – | parts |
| [CAPE](https://arxiv.org/abs/2211.09935) (2024) | needs | before each action | a person | a language model is told which need failed | correct plans 29 to 50 % | assumes failed needs are recognised | parts |
| [TP-VQA](https://arxiv.org/abs/2304.08587) (2023) | needs and effects | before and after each action | a person; a vision model answers | new plan | answers on effects right 60 to 79 % | wrong answers: two checking methods did worse than no check | parts |
| [MoMaStage](https://arxiv.org/abs/2603.08383) (2026) | needs and changes of place and grippers | the robot's own joints always, the scene when needed | a person | repairs the rest of the plan | real robot: 6 of 10 long tasks | things out of reach | parts |
| [Goal2Skill](https://arxiv.org/abs/2604.13942) (2026) | results of each step | at intervals, and the whole goal at the end | a vision-language model and rules | retry, adjust or replan | 28 % against 17.5 % with plain retry (two tasks) | low rates overall | parts |
| [LADDER](https://arxiv.org/abs/2610.18053) (2026) | a goal for each step | compares ways of checking | the benchmark | advance, retry or replan | 11 % none, 25 % check and retry, 30 % perfect check, 62 % best system | the skills; retries use up the time | parts |
| [RoboCasa365](https://arxiv.org/abs/2603.04356) (2026) | goals only | nothing | the benchmark | none | best model: 43 % single tasks, 10 % combined, 4 % new combined; after more training 69, 41 and 42 % | long tasks | parts |
