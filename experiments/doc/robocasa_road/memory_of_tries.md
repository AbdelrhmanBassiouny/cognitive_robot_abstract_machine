# A memory of tries: design, nothing built

**In short.** The robot keeps every try and learns from them how force, size, weight and success hang together. For a
door it never met it then says what it expects, how sure it is, and whether to try. Each part is known practice,
and the arm that gives way with the repaired door step may already do most of the job. So I propose a cheap test
first, which may end the idea.

![The loop of a try](memory_of_tries.svg)

## The design

**Kept after each try.** *Seen:* turns or slides, hinge side, distance from hinge to handle, size, guessed weight. *Done:* where
held, direction, speed, highest force allowed. *Felt:* the force at every centimetre. *Came of it:* open, blocked and
where, slipped off, knocked something. *Expected:* what the memory said before the try, and how sure it was.

**What it can feel.** Only the net force at the hand, through the arm's joints. A force that cancels inside the hand is not
felt: one fingertip caught on the oven handle pressed with 901 N while the arm felt 25 N. So the memory cannot learn
or limit it, and must not claim a grip is gentle. Only the simulation sees it: we report it, the memory never gets it.
To learn it, the robot needs feeling fingertips.

**What is learned.** Two relations over continuous values, not a table of numbers:

1. *How hard should it feel here?* Force = friction + spring + weight × lever + something that sticks at the start. What
   these four usually are is learned over all things; what they are for *this* door is learned from its own tries.
2. *Will this way of doing it work?* The chance of each outcome, given what is seen, done and felt so far.

**A door never met.** What is seen gives a first guess with a wide range. The first centimetres are pulled gently and
narrow it. A force outside the range means "blocked or locked": stop and say so. "Not possible" is never stored as a
fact. It is a low chance that later tries can raise again.

**How it grows.** Every try is added, failed or not, and the relations are worked out anew. Among ways that look
equally good, it takes the one it knows least about.

**How it takes something back.** Tries stay, conclusions do not. If outcomes often fall outside the range it gave, the
range widens. If one thing suddenly feels different, its own older tries count less. A faulty measurement is marked
and left out.

**Never try just to learn:** more than 70 N net at the hand; going on after the thing has stopped; anything with a loose or
breakable thing in or on it; anything near a person; any job nobody asked for.

**Reused.** From `grasp_learning`: the store of tries, the learner, picking what most likely works, a share of random tries,
the stopping rule. From the oven jobs: trial records, and an honest "blocked" (#771). From
`confidence_aware_eql`: saying "I do not know this". **Missing:** the force along the way, learning across
kinds, and keeping what was expected.

## What others did

| Work | What it shows | I read |
| --- | --- | --- |
| [Jain and Kemp 2013](https://repository.gatech.edu/entities/publication/c9a05d95-646c-4116-9eae-a918926d5f79) | Forces of 26 real doors, under 5 N to about 60 N. Knowing the kind of door finds a blocked one with less extra force; one earlier try of the same door helps more | in full |
| [Moses and others 2020](https://arxiv.org/abs/2006.03979) | Learns over many simulated doors which pull works, knows how unsure it is, corrects itself on a new one | nearly in full |
| [Noseworthy and others 2021](https://arxiv.org/abs/2107.00683) | Learns which plans are possible from the tries that teach most, 400 on a real arm | abstract |
| [Xiong and others 2024](https://arxiv.org/abs/2401.14403) | Real doors and drawers: 50 to 95 % after under an hour of practice on each | abstract, parts |
| [AdaManip](https://arxiv.org/abs/2502.11124), [DoorBot](https://arxiv.org/abs/2504.09358), [Buchanan](https://arxiv.org/abs/2601.01438), 2025 to 2026 | Trying out hidden locks; feeling the way through unseen doors; a first guess by sight, corrected by touch | abstracts |

**Known:** both relations, being unsure, choosing tries that teach, correcting on the new thing. **Perhaps new:** one memory
that gives both answers in readable terms and takes conclusions back when a hinge changes. My search was small.

## Can RoboCasa test it? Not as it is

I read the joints of its ovens, stoves, dishwashers, fridges and toaster ovens:

- **All 330 sliding parts (racks, trays, drawers) need the same slow pull, 1.0 N.** There is nothing to learn.
- The 209 turning doors differ more, by weight and size. In every kind, half of them need under about 20 N. Some
  pull down with over 300 N, which looks unreal.
- Shapes, sizes and handles do vary, so RoboCasa can give the looks.

We would have to add what cannot be seen: friction (up to the 60 N of Jain and Kemp), sticky seals, springs, blocks, locks.
**We then test a world we made**, and our four terms fit it too well. So some hidden forces must follow another
rule, written by someone who does not know the design.

## The test that could prove it useless

**First only a hand on a handle**, no whole robot: today the robot opens one oven. One try should take seconds.

- **Learning:** 150 tries on 50 things, the same for all ways.
- **Exam:** 120 things never seen: a third free, a third hard to move, a third blocked or locked. One whole kind, the
  dishwashers, is never shown before. Afterwards some hinges change, to see if conclusions are taken back.
- **Main measure:** right at the first try: opened, or stopped and said so where it cannot open, never above 70 N.
  Second: the extra force before saying "blocked".

| Way | My forecast, right at the first try |
| --- | --- |
| no memory: the arm that gives way, and "it stopped" | 65 % |
| plain tuning: one best force limit for all | 70 % |
| nearest stored try | 75 % |
| expected force from other doors of its kind (Jain and Kemp) | 80 % |
| this memory, four readable terms | 83 % |
| the same memory without the terms (the learner we have) | 80 % |

These are guesses. With 120 things, a lead of about 10 points can be told from chance.

- **Useless if** it is not 10 points ahead of the best rival. By my own forecast it fails this.
- **The readable terms are a guess too.** I expect them to help only on sizes outside what was learned.

## The strongest reason not to build it

With an arm that eases off at 70 N and a step that notices "it no longer moves", a wrong guess costs a few newtons and
seconds. Our failures came from where the robot stands, what the arm bumps into and how the hand lets go, not from
not knowing the force. In earlier work here plain notes did beat no memory by 40 points, but being told the true facts
added only about 3 more (branch `experiment/growing-rules`; that control had an error).

**So I would start with relation 2**, *which way of doing it works*: direction and grip are the choices, the expected force is
one of its signs. Moses and others then joins the rivals.

## Questions for you

1. Which first: *which way of doing it works* (my advice), or *how hard should it feel*?
2. May we add hidden friction, seals, blocks and locks to RoboCasa's doors, since it has almost none of its own?
3. Is the cheap test with only a hand all right as the first step, with a stop if it does not win by 10 points?
4. Is the "never try" list right, and is 70 N the right limit for learning, or should it be lower?
