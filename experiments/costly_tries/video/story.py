"""
The story of costly tries, for its video and its slides.

Every number in it is counted from the saved results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from cases import Source, Task
from experiment_videos.figures import (
    Card,
    CardFigure,
    Curve,
    CurveFigure,
    EndingBars,
    Lead,
    LeadFigure,
)
from experiment_videos.page import Ink
from experiment_videos.scene_choice import SceneRole
from experiment_videos.story import Chapter, FigureChapter, FilmChapter, Story
from krrollywood.deck.elements import Paragraph
from krrollywood.deck.slides import BulletSlide
from krrollywood.narration import NarratedLine

from costly_tries.video.look import ArmShapes
from costly_tries.video.measures import Measures
from costly_tries.video.panels import FilmMaker
from costly_tries.video.words import MethodName, describe_source

# %% the story


@dataclass(kw_only=True)
class CostlyTriesStory:
    """
    Tells costly tries: a failure, the robots compared, the same cases side by side, the
    numbers, and what did not hold.
    """

    picture_folder: Path
    """
    Where drawn pictures of the robot are kept.
    """

    arm_shapes: ArmShapes
    """
    The shapes of the arm.
    """

    measures: Measures = field(default_factory=Measures)
    """
    The numbers.
    """

    films: FilmMaker = field(init=False)
    """
    What makes the films.
    """

    def __post_init__(self) -> None:
        self.films = FilmMaker(
            picture_folder=self.picture_folder,
            arm_shapes=self.arm_shapes,
            measures=self.measures,
        )

    @property
    def case_count(self) -> int:
        """
        :return: How many cases were counted.
        """
        return len(self.measures.trees)

    @property
    def simple_rivals(self) -> tuple[MethodName, ...]:
        """
        :return: The simple rules that need no cause.
        """
        return (MethodName.SYMPTOM_ORDER, MethodName.FIXED_ORDER, MethodName.CAREFUL)

    def tell(self) -> Story:
        """
        :return: The whole story.
        """
        title = "Does it pay to know why a robot failed?"
        return Story(
            title=title,
            opening_words=f"An experiment in simulation: {self.case_count} cases, two "
            "tasks, one robot arm. December 2026.",
            chapters=[
                self.tell_problem(),
                self.tell_causes(),
                self.tell_methods(),
                self.tell_practice(),
                self.tell_difference(),
                self.tell_success(),
                self.tell_failure(),
                self.tell_moment_of_failure(),
                self.tell_endings(),
                self.tell_costs(),
                self.tell_lead(),
                self.tell_judge(),
                self.tell_answer(),
            ],
            credits=self.list_credits(),
        )

    # %% the problem and the robots

    def tell_problem(self) -> Chapter:
        """
        :return: A first try that fails.
        """
        return FilmChapter(
            title="A robot fails",
            subtitle="",
            film=self.films.make_first_try(
                title="A robot fails",
                subtitle="A counted run, simulated again. It should put a cup with a drink on a tray.",
                speed=1.5,
            ),
            lines=(
                NarratedLine(
                    written="This robot should put a cup with a drink on a tray. "
                    "It closes its fingers and lifts, and the cup slides out. "
                    "Something is wrong, but the robot does not know what."
                ),
            ),
            take_away="The robot sees that it failed, but not why",
        )

    def tell_causes(self) -> Chapter:
        """
        :return: What can be wrong, and the question.
        """

        def list_words(*, sources: tuple[Source, ...]) -> tuple[str, ...]:
            return tuple(describe_source(source=source) for source in sources)

        return FigureChapter(
            title="Many causes look the same to the robot",
            subtitle="A program built one or two of these causes into every case.",
            figure=CardFigure(
                cards=[
                    Card(
                        heading="Cup onto a tray",
                        rows=list_words(sources=Source.told(task=Task.CUP)),
                        color=Ink.TEXT,
                    ),
                    Card(
                        heading="Open a drawer",
                        rows=list_words(sources=Source.told(task=Task.DRAWER)),
                        color=Ink.TEXT,
                    ),
                    Card(
                        heading="Causes no test looks for",
                        rows=list_words(
                            sources=Source.untold(task=Task.CUP)
                            + Source.untold(task=Task.DRAWER)
                        ),
                        color=Ink.UNDECIDED,
                    ),
                ],
                footer="A second try can fix it, or break the cup for good.",
                text_size=34,
            ),
            lines=(
                NarratedLine(
                    written="The cause can be a shifted camera, a bent hand, a slippery cup, "
                    "or something no test looks for. A second try can fix it, "
                    "or break the cup. So does it pay to know the cause first?"
                ),
            ),
            take_away="The question: does it pay to know the cause before trying again?",
        )

    def tell_methods(self) -> Chapter:
        """
        :return: The robots that are compared.
        """
        return FigureChapter(
            title="Three robots with the same sensors and repairs",
            subtitle="Only what they know about the cause differs.",
            figure=CardFigure(
                cards=[
                    Card(
                        heading=MethodName.SYMPTOM_ORDER.words,
                        rows=(
                            "Sees only how the first try ended",
                            "Has one rule for each way to fail",
                            "Example: “cup slid out of the fingers”: use all repairs at once",
                        ),
                        color=MethodName.SYMPTOM_ORDER.color,
                        steps=(
                            "how the first try ended",
                            "rule for this ending",
                            "repair",
                        ),
                    ),
                    Card(
                        heading=MethodName.TESTS.words,
                        rows=(
                            "Runs small tests first, but only where that paid off in practice",
                            "Has one rule for each cause it finds",
                            "Finds nothing? Then it does what the rule robot does",
                        ),
                        color=MethodName.TESTS.color,
                        steps=(
                            "small tests",
                            "causes found",
                            "rules for these causes",
                            "repair",
                        ),
                    ),
                    Card(
                        heading=MethodName.SOURCE_GIVEN.words,
                        rows=(
                            "Is told every true cause, for free",
                            "Has one rule for each cause",
                            "Not a real robot: it asks what knowing the cause is worth",
                        ),
                        color=MethodName.SOURCE_GIVEN.color,
                        steps=(
                            "true causes, given",
                            "rules for these causes",
                            "repair",
                        ),
                    ),
                ],
                text_size=33,
            ),
            lines=(
                NarratedLine(
                    written="We compared robots with the same sensors and the same repairs. "
                    "The rule robot looks only at how the first try ended. "
                    "The testing robot can run small tests to find the cause. "
                    "The told robot gets the true cause for free."
                ),
            ),
            take_away="Same body, same repairs, different knowledge",
        )

    def tell_practice(self) -> Chapter:
        """
        :return: Where the rules came from.
        """
        practice = self.measures.count_practice_cases()
        extra = self.measures.count_untold_practice_cases()
        return FigureChapter(
            title="Where their rules come from",
            subtitle="No rule was changed after the practice.",
            figure=CardFigure(
                cards=[
                    Card(
                        heading="1. Practice",
                        rows=(
                            f"{practice} practice cases",
                            "A program tried orders of repairs and kept those that solved most",
                            f"The told robot also practised on {extra} cases with the causes "
                            "no test looks for",
                        ),
                        color=Ink.TEXT,
                    ),
                    Card(
                        heading="2. Rules are fixed",
                        rows=(
                            "The same rules for the whole count",
                            "Limits for reading the tests are fixed too",
                            "The question and what counts as success were written down before",
                        ),
                        color=Ink.TEXT,
                    ),
                    Card(
                        heading="3. The count",
                        rows=(
                            f"{self.case_count} new cases, the same for every robot",
                            "In each, the first try has failed, but broke nothing",
                            "The next scenes: drawn by lot, one more try left",
                        ),
                        color=Ink.TEXT,
                    ),
                ],
                text_size=38,
            ),
            lines=(
                NarratedLine(
                    written="Their rules come from practice. A program tried the repairs on "
                    f"{practice} practice cases and kept what solved most. Then the rules were "
                    f"fixed, and all robots got the same {self.case_count} new cases. "
                    "The next scenes are drawn by lot, and only one more try is left."
                ),
            ),
            take_away=f"Rules from {practice} practice cases, counted on {self.case_count} new ones",
        )

    # %% the same case side by side

    def tell_difference(self) -> Chapter:
        """
        :return: The case in which rule and told robot differ.
        """
        title = "Here knowing the cause helped"
        solved, heavy = self.measures.count_heavy_cups_solved_slowly()
        return FilmChapter(
            title=title,
            subtitle="",
            film=self.films.make_side_by_side(
                role=SceneRole.METHODS_DIFFER, title=title, speed=5
            ),
            lines=(
                NarratedLine(
                    written="Back to our cup. It is much heavier than usual. The told robot "
                    "knows that, squeezes harder, and succeeds."
                ),
                NarratedLine(
                    written="The rule robot uses all repairs at once, so it also moves slowly. "
                    "The heavy cup slides down and falls. The testing robot finds nothing, "
                    "because no test looks for a heavy cup. It falls back to the same rule, "
                    "and loses the cup too."
                ),
            ),
            take_away=f"A heavy cup and slow motions: {solved} of {heavy} such cases solved",
        )

    def tell_success(self) -> Chapter:
        """
        :return: A case both solved.
        """
        title = "Most often the simple rule was enough"
        pool = self.films.scenes[SceneRole.TYPICAL_SUCCESS].pool_size
        return FilmChapter(
            title=title,
            subtitle="",
            film=self.films.make_side_by_side(
                role=SceneRole.TYPICAL_SUCCESS, title=title, speed=3
            ),
            lines=(
                NarratedLine(
                    written="Most cases look more like this one. The hand is bent and the drawer "
                    "runs hard, and all three robots open it. "
                    f"In {pool} of the {self.case_count} cases, both the rule robot and the told "
                    "robot succeeded."
                ),
            ),
            take_away=f"Rule robot and told robot both solved {pool} of {self.case_count} cases",
        )

    def tell_failure(self) -> Chapter:
        """
        :return: A case both failed.
        """
        title = "Here even the told robot failed"
        return FilmChapter(
            title=title,
            subtitle="",
            film=self.films.make_side_by_side(
                role=SceneRole.TYPICAL_FAILURE, title=title, speed=5
            ),
            lines=(
                NarratedLine(
                    written="And knowing the cause is no guarantee. The camera is shifted, and a "
                    "flat thing is on the tray. Testing robot and told robot both know that, and "
                    "choose the same three repairs. The told robot loses the cup, the testing "
                    "robot succeeds. The rule robot uses all repairs, and squeezes so hard that "
                    "the cup counts as crushed."
                ),
            ),
            take_away="The same repairs worked once and failed once",
        )

    def tell_moment_of_failure(self) -> Chapter:
        """
        :return: The moment the told robot loses the cup.
        """
        title = "The told robot loses the cup"
        return FilmChapter(
            title=title,
            subtitle="",
            film=self.films.make_close_look(
                role=SceneRole.TYPICAL_FAILURE,
                method=MethodName.SOURCE_GIVEN,
                title=title,
                subtitle="The same run as before, a few seconds of it.",
                before=5,
            ),
            lines=(
                NarratedLine(
                    written="Here is that moment at real speed. The cup tilts in the light grip "
                    "and slips out. The testing robot did the same repairs, and kept the cup."
                ),
            ),
            take_away="The testing robot did the same repairs and kept the cup",
        )

    # %% the numbers

    def tell_endings(self) -> Chapter:
        """
        :return: How all cases ended with one try left.
        """
        told, rule, tests = (
            self.measures.count_endings(method=method)
            for method in (
                MethodName.SOURCE_GIVEN,
                MethodName.SYMPTOM_ORDER,
                MethodName.TESTS,
            )
        )
        others = [
            self.measures.count_endings(method=method)
            for method in (
                MethodName.FIXED_ORDER,
                MethodName.LANGUAGE_MODEL,
                MethodName.ALL_TESTS,
                MethodName.CAREFUL,
            )
        ]
        tested = self.measures.count_tested_cases()
        return FigureChapter(
            title="All cases, with one try left",
            subtitle="How the second try ended for every robot.",
            figure=EndingBars(
                counts=[told, rule, tests, *others],
                footer=f"{self.case_count} cases for each robot, rules tuned to solve as many as "
                "possible. One language model of medium size, without examples.",
            ),
            lines=(
                NarratedLine(
                    written=f"Now all {self.case_count} cases with one try left. The told robot "
                    f"solved {told.solved}, the rule robot {rule.solved}, and the testing robot "
                    f"{tests.solved}. The testing robot tested in only {tested} cases. "
                    "In the others, testing had not paid off in practice."
                ),
                NarratedLine(
                    written=f"The rule robot broke more: {rule.damaged}, against {told.damaged} "
                    f"and {tests.damaged}. But that does not prove that tests protect things. "
                    "A careful rule without any test breaks even less, and solves less."
                ),
            ),
            take_away=f"Solved: told {told.solved}, testing {tests.solved}, rule {rule.solved} "
            f"of {self.case_count}",
        )

    def tell_costs(self) -> Chapter:
        """
        :return: Solved cases over what a wrong try costs.
        """
        costs = self.measures.costs
        told = MethodName.SOURCE_GIVEN
        rule_gaps = [
            self.measures.count_solved(method=told, cost=cost)
            - self.measures.count_solved(method=MethodName.SYMPTOM_ORDER, cost=cost)
            for cost in costs
        ]
        told_damaged = self.measures.count_damaged(method=told, cost=costs[0])
        rival_damaged = [
            self.measures.count_damaged(method=rival, cost=costs[0])
            for rival in self.simple_rivals
        ]

        def make_curve(*, method: MethodName, label_shift: float) -> Curve:
            return Curve(
                method_words=method.words,
                values=tuple(
                    self.measures.count_solved(method=method, cost=cost)
                    for cost in costs
                ),
                color=method.color,
                label_shift=label_shift,
                ranges=tuple(
                    self.measures.find_solved_range(method=method, cost=cost)
                    for cost in costs
                )
                if method is told
                else (),
            )

        return FigureChapter(
            title="If a wrong try costs less",
            subtitle="Every robot has 10 minutes. Each wrong try takes some of them away.",
            figure=CurveFigure(
                curves=[
                    make_curve(method=MethodName.CAREFUL, label_shift=0),
                    make_curve(method=MethodName.FIXED_ORDER, label_shift=14),
                    make_curve(method=MethodName.TESTS, label_shift=-10),
                    make_curve(method=MethodName.SYMPTOM_ORDER, label_shift=26),
                    make_curve(method=told, label_shift=-20),
                ],
                steps=tuple(f"{cost / 60:g}" for cost in costs),
                bottom_words="Minutes lost by a wrong try (10: only one try is left)",
                side_words=f"Solved, of {self.case_count} cases",
                marks=(80, 100, 120, 140, 160, 180),
                footer="Shaded: the likely range (95 %) for the told robot. "
                f"Every point is {self.case_count} cases.",
            ),
            lines=(
                NarratedLine(
                    written="What if a wrong try costs less? Then the robots can try again, and "
                    "the best simple rule is at most "
                    f"{self.find_largest_gap_with_cheap_tries()} cases behind the told robot. "
                    "But which rule is best depends on the cost, and our rule robot stays "
                    f"{min(rule_gaps)} to {max(rule_gaps)} cases behind."
                ),
                NarratedLine(
                    written="With free tries the told robot also breaks less: "
                    f"{told_damaged}, against {min(rival_damaged)} to {max(rival_damaged)}."
                ),
            ),
            take_away=f"With free tries the told robot breaks {told_damaged}, simple rules "
            f"{min(rival_damaged)} to {max(rival_damaged)}",
        )

    def find_largest_gap_with_cheap_tries(self) -> int:
        """
        :return: How many cases the best simple rule is behind the told robot at most, while a wrong
            try leaves time for another.
        """
        return max(
            self.measures.count_solved(method=MethodName.SOURCE_GIVEN, cost=cost)
            - max(
                self.measures.count_solved(method=rival, cost=cost)
                for rival in self.simple_rivals
            )
            for cost in self.measures.costs[:-1]
        )

    def tell_lead(self) -> Chapter:
        """
        :return: How large and how firm the lead is.
        """
        told, rule = MethodName.SOURCE_GIVEN, MethodName.SYMPTOM_ORDER
        lead = self.measures.find_lead(
            words="Told robot against rule robot, solved", method=told, rival=rule
        )
        with_price = self.find_smallest_lead_with_price()
        ahead, behind = self.measures.cases_ahead
        more = self.measures.count_solved(method=told) - self.measures.count_solved(
            method=rule
        )
        return FigureChapter(
            title="The lead is small, and not firm",
            subtitle="One try left. Points are cases in 100. Bars are likely ranges (95 %).",
            figure=LeadFigure(
                leads=[
                    lead,
                    self.measures.find_lead(
                        words="The same, without the causes no test looks for",
                        method=told,
                        rival=rule,
                        only_told_sources=True,
                    ),
                    self.measures.find_lead(
                        words="Testing robot against rule robot, solved",
                        method=MethodName.TESTS,
                        rival=rule,
                    ),
                    self.measures.find_lead(
                        words="Told robot against rule robot, solved minus broken*",
                        method=told,
                        rival=rule,
                        price_of_damage=1.0,
                    ),
                    with_price,
                ],
                marks=(-10, -5, 0, 5, 10, 15),
                footer=f"Only the told robot solved {ahead} cases, only the rule robot {behind}. "
                f"Luck alone: {self.measures.corrected_chance * 100:.0f} times in 100, for all "
                f"{len(self.measures.costs)} costs. *All rules tuned again for this.",
            ),
            lines=(
                NarratedLine(
                    written=f"With one try left the told robot solved {more} tasks more than the "
                    f"rule robot. That is {lead.points:.1f} points in 100, and the likely range "
                    f"goes from {lead.low:.1f} to {lead.high:.1f}. We looked at "
                    f"{len(self.measures.costs)} costs, so this is a hint and not a proof."
                ),
                NarratedLine(
                    written="Our testing robot had no clear gain. And if a broken object costs one "
                    "solved task, and all rules are tuned for that, the lead over the best "
                    "simple rule is not clear either."
                ),
            ),
            take_away=f"{more} tasks more of {self.case_count}: a hint, not a proof",
        )

    def find_smallest_lead_with_price(self) -> Lead:
        """
        :return: The lead of the told robot over its best simple rival in solved minus broken.
        """
        return min(
            (
                self.measures.find_lead(
                    words="Told robot against best simple rule, solved minus broken*",
                    method=MethodName.SOURCE_GIVEN,
                    rival=rival,
                    price_of_damage=1.0,
                )
                for rival in self.simple_rivals
            ),
            key=lambda lead: lead.points,
        )

    # %% what held

    def tell_judge(self) -> Chapter:
        """
        :return: What an independent judge found.
        """
        told, rule = MethodName.SOURCE_GIVEN, MethodName.SYMPTOM_ORDER
        more = self.measures.count_solved(method=told) - self.measures.count_solved(
            method=rule
        )
        untold = self.measures.untold_cases_ahead
        solvable = {task: self.measures.count_solvable(task=task) for task in Task}
        all_repairs = {
            task: self.measures.count_solved_by_all_repairs(task=task) for task in Task
        }
        return FigureChapter(
            title="What held, and what did not",
            subtitle="An independent judge counted all numbers again and simulated 16 cases again.",
            figure=CardFigure(
                cards=[
                    Card(
                        heading="Held",
                        rows=(
                            "Every number, and all 16 cases simulated again",
                            "No robot could peek at the true cause",
                            "With one try left the told robot solved most",
                        ),
                        color=Ink.GOOD,
                    ),
                    Card(
                        heading="Went too far, now corrected",
                        rows=(
                            f"“Firm lead”: {untold} of the {more} cases come from causes no "
                            "test can find",
                            "“Tests save objects”: with one try left, a careful rule breaks fewer",
                            "“Language models do not pay”: we asked one, without examples",
                        ),
                        color=Ink.BAD,
                    ),
                    Card(
                        heading="Why the gain is small",
                        rows=(
                            f"Drawer: all repairs at once solve {all_repairs[Task.DRAWER]}, and "
                            f"no single try can solve more than {solvable[Task.DRAWER]}",
                            f"Cup: they solve {all_repairs[Task.CUP]}, and "
                            f"{solvable[Task.CUP]} are possible",
                            "So it is mostly our tasks, not robots in general",
                        ),
                        color=Ink.TEXT,
                    ),
                ],
                text_size=37,
            ),
            lines=(
                NarratedLine(
                    written="An independent judge counted everything again, and simulated "
                    "16 cases again. The numbers held, but seven of our statements went too far, and we corrected them. "
                    f"For example, {untold} of the {more} more tasks come from causes that no "
                    "test of ours can find."
                ),
                NarratedLine(
                    written="And our drawer was too easy a question. Using all repairs at once "
                    "was already as good as any single try can be."
                ),
            ),
            take_away="The numbers held; seven statements were corrected",
        )

    def tell_answer(self) -> Chapter:
        """
        :return: The answer and what comes next.
        """
        return FigureChapter(
            title="Knowing the cause helped little here",
            subtitle="Simulation only: two tasks, one arm, strengths and costs chosen by us.",
            figure=CardFigure(
                cards=[
                    Card(
                        heading="What we can say",
                        rows=(
                            "A good rule for how a try ended goes a long way",
                            "Knowing the cause may help when only one try is left",
                            "With cheap tries, knowing the cause broke fewer things",
                        ),
                        color=Ink.TEXT,
                    ),
                    Card(
                        heading="What comes next",
                        rows=(
                            "Tasks where the right repair for one cause does harm for another",
                            "The price of a broken object is fixed first",
                            "New cases, and one main comparison named before",
                        ),
                        color=Ink.TEXT,
                    ),
                ],
                text_size=42,
            ),
            lines=(
                NarratedLine(
                    written="So here, knowing the cause helped to solve only a few tasks more. "
                    "With cheap tries it also broke fewer things. Next we need new cases, "
                    "a price for broken objects that is fixed first, and tasks where the right "
                    "repair for one cause does harm for another."
                ),
            ),
            take_away="Next: tasks where the wrong repair does harm",
        )

    @staticmethod
    def list_credits() -> BulletSlide:
        """
        :return: Where everything comes from.
        """
        return BulletSlide(
            title="How this was made",
            paragraphs=Paragraph.bullet_points(
                texts=[
                    "The scenes are counted runs, simulated again from their saved seeds. "
                    "Every report of a replay equals the saved one, or it is not shown.",
                    "The cases were drawn by lot, one from each of three groups: both solved it, "
                    "neither solved it, only one solved it. The failure had to come from the other "
                    "task than the success, so here from the cup.",
                    "The rule for the lot was written after the results were known, but before "
                    "any case was drawn.",
                    "All numbers are counted from the saved results by the program that drew "
                    "these pictures.",
                    "Simulation: MuJoCo. Shapes of the UR10e arm: MuJoCo Menagerie "
                    "(BSD-3-Clause). Video, voice and slides: krrollywood with Kokoro.",
                ]
            ),
        )
