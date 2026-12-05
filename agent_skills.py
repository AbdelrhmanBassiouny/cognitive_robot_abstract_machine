"""
The skills of this repository, which ``krrood skills`` writes into
``.claude/skills/<name>/SKILL.md``.
"""

from __future__ import annotations

from pathlib import Path

from krrood.development_tools.agents.rule import Section
from krrood.development_tools.agents.skill import AgentTool, Skill
from krrood.patterns.classproperty import classproperty

# %% CRAM live session


class WorkingLoopRules(Section):
    """
    How each step of a live session goes.
    """

    ONE_STEP_PER_INSTRUCTION = (
        "**One step per instruction.** Do what the developer asked, then stop and "
        "wait. Never chain further robot steps on your own, even when the next one "
        'seems obvious. An instruction with several parts ("open the gripper, put a '
        'finger left of the lever, push right") is one step; perform its parts in '
        "one cell"
    )

    SHOW_THE_CODE_FIRST = (
        "**Show the code before you perform it.** Every motion cell goes into the "
        "chat as a code block first, then gets performed. Measuring code may be "
        "summarised in a sentence"
    )

    REPORT_FROM_THE_REPORTS = (
        "**Report from the reports.** Every cell ends with "
        "`session.report(label=..., outcome=...)`; quote the status, measure where "
        "the robot got to when the step is about reaching somewhere, and say in a "
        "sentence what that means for the instruction "
        "(reached, stopped short by how much, what failed)"
    )

    DIAGNOSE_BEFORE_RETRYING = (
        "**When a step fails, diagnose before retrying.** Measure with a raw run "
        "(what is near, which joint is at its limit, which body blocks) and offer "
        "the developer concrete options with a recommendation. Do not loop through "
        "blind retries"
    )

    UNDO_INSTEAD_OF_REBUILDING = (
        "**Undo instead of rebuilding.** To retry a step, "
        "`session.revert_last_cell()`; to show steps again, "
        "`session.replay(first_cell=i, namespace=globals())`. Name a checkpoint the "
        "developer will want to come back to with `session.take_snapshot(name=...)`"
    )

    KEEP_THE_DEVELOPERS_WORDS = (
        "**Keep the developer's words.** Cell titles say what the developer asked "
        "for, in their words; they are what the history shows"
    )


class SettingUpRules(Section):
    """
    How a live session is started.
    """

    WHERE_THE_KERNEL_RUNS = (
        "The kernel runs in a container with CRAM and MuJoCo on a server reachable by "
        "ssh. `scripts/live_kernel.py` drives it from this machine; run it with the "
        "project's Python interpreter. Every option of it defaults to the `LIVE_*` "
        "environment variable of the same name (`--server` to `LIVE_SERVER`), and "
        "the defaults fit the CRAM docker image (CRAM in `/opt/cram`, environment "
        "`/entrypoint.sh`)"
    )

    ASK_FOR_THE_SERVER = (
        "Ask the developer for `LIVE_SERVER`, `LIVE_CONTAINER` and "
        "`LIVE_EXCHANGE_ON_SERVER`, the server's side of a directory mounted into the "
        "container at `LIVE_EXCHANGE_IN_CONTAINER`"
    )

    START_THE_SESSION = (
        "`live_kernel.py start` starts the kernel in the container and runs "
        "`templates/robocasa_session.py` in it: that loads a RoboCasa kitchen with a "
        "PR2, starts the physics, defines `run(*actions) -> PlanOutcome` and creates "
        "`session` with a snapshot `composed`. For another scene or robot, copy the "
        "template to your scratchpad, change its first cell and pass it with "
        "`--template`"
    )

    START_AGAIN_AFTER_A_RESTART = (
        "If the kernel runs already, `start` leaves it alone; set the session up "
        "again with `live_kernel.py raw TEMPLATE`. After a kernel restart everything "
        "in it is gone, snapshots included"
    )


class PerformingStepsRules(Section):
    """
    How a cell is written and performed.
    """

    WRITE_THE_CELL_TO_A_FILE = (
        "Write the cell to a file in your scratchpad, starting with "
        "`# %% cell <title>` and ending with "
        '`session.report(label="...", outcome=outcome)`'
    )

    PERFORM_IT = (
        "Perform it with `live_kernel.py perform FILE`, several cells of a file with "
        "`--cells 2:4`. The output streams back as the kernel prints it. A run still "
        "going after `LIVE_WAIT_SECONDS` keeps running; follow it with "
        "`live_kernel.py wait NAME`"
    )

    MEASURE_WITH_RAW_RUNS = (
        "Use `live_kernel.py raw FILE` for measuring and for set up code: a raw run "
        "is not kept in the history, so replays do not repeat it"
    )


class CRAMLiveSessionSkill(Skill):
    """
    Driving a simulated CRAM robot cell by cell from a persistent IPython kernel.
    """

    @classproperty
    def path(cls) -> Path:
        return Path(".claude/skills/cram-live-session/SKILL.md")

    @classproperty
    def description(cls) -> str:
        return (
            "Drive a simulated CRAM robot step by step from a persistent IPython "
            "kernel while the developer says what the next step is. Use when the "
            'developer wants to "work in the IPython workflow", "tell you each '
            'step", replay or undo a step, or debug an action (e.g. in a RoboCasa '
            "kitchen) interactively."
        )

    @classproperty
    def allowed_tools(cls) -> list[AgentTool]:
        return [AgentTool.BASH, AgentTool.READ, AgentTool.WRITE, AgentTool.EDIT]

    @classproperty
    def introduction(cls) -> str:
        return (
            "The developer says what the robot does next. You write each step as a "
            "*cell*, show its code, perform it in a kernel that stays alive between "
            "steps, and report what happened. The kernel keeps the world, the robot, "
            "the simulation and every moment before a cell, so a step can be undone, "
            "retried or replayed in seconds instead of rebuilding the scene.\n\n"
            "The data structures live in CRAM (`experiments.live_session`, and the "
            "snapshot of a stepped MuJoCo simulation in "
            "`semantic_digital_twin.adapters.multi_sim`); read them, and the "
            "actions and helpers a step needs, in the codebase. The scripts next to "
            "this file drive the kernel. Code you write in cells follows `@AGENTS.md` "
            "only loosely: cells are throwaway, but anything that proves itself "
            "moves into the codebase under the full rules."
        )

    @classproperty
    def sections(cls) -> list[type[Section]]:
        return [
            WorkingLoopRules,
            SettingUpRules,
            PerformingStepsRules,
        ]


# %% trial campaign when stuck


class ProblemKindRules(Section):
    """
    How to tell whether failing trials need other numbers or another structure.
    """

    DECIDE_FIRST = (
        "**Decide first whether it is a numbers problem or a structure problem.** "
        "Before any campaign, read the failed trials and say which one it is, with "
        "the evidence. Never start a structure campaign for what other values of the "
        "existing parameters could fix"
    )

    NUMBERS_PROBLEM = (
        "**A numbers problem** is one where some trials succeed, or the failures "
        "change with the values of the parameters: the causal query of the "
        "`TrialModel` ranks a parameter as a cause, or the failures miss by an "
        "amount that shrinks as a parameter moves"
    )

    STRUCTURE_PROBLEM = (
        "**A structure problem** is one where no values of the parameters help: "
        "every trial fails at the same point, the causal query ranks no parameter, "
        "and the reason the failures give is a step that is missing or comes in the "
        "wrong order, such as a grasp attempted without approaching first"
    )


class NumbersCampaignRules(Section):
    """
    How a campaign over the values of the parameters runs.
    """

    BOUNDED_SPACE = (
        "Describe the parameters in a `ParameterSpace` with bounds the developer "
        "agrees to, and run a `TrialCampaign` with `pilot_trials` first, so a "
        "campaign whose outcome never varies stops early"
    )

    SAME_STARTING_STATE = (
        "Every trial of a campaign starts from the same saved starting state; keep "
        "its `starting_state_id` with the trials, so a later campaign can be "
        "compared on exactly that state"
    )

    DRAW_NEAR_SUCCESSES = (
        "Once some trials succeed, draw the next ones near them with "
        "`TrialModel.registry_near_successes` and report the success rate of each "
        "round"
    )


class StructureCampaignRules(Section):
    """
    The outer loop of a campaign that tries which steps a trial takes.
    """

    DIAGNOSE_THE_FAILURES = (
        "**Diagnose the failed trials.** Say at which step they fail and what the "
        "world looked like there (what is near, which joint is at its limit, what "
        "was not reached); that is the evidence for a new kind of step"
    )

    PROPOSE_A_STEP_CLASS = (
        "**Propose a new kind of step.** A kind of step is a concrete subclass of "
        "the trial's step class, with its parameters as fields; its bounds go into "
        "`StructureSpace.step_conditions`. Name what the step does and why the "
        "diagnosis asks for it"
    )

    ASK_BEFORE_ADDING = (
        "**Ask the developer before adding it.** Show the step class, its "
        "parameters and their bounds, and wait for approval; never add a kind of "
        "step on your own"
    )

    RERUN_AND_COMPARE = (
        "**Rerun on the same saved starting state and compare.** Run a "
        "`TrialCampaign` whose parameter source is a `StructureThenParameters` over "
        "the extended `StructureSpace`, from the `starting_state_id` of the failed "
        "campaign, and compare the success rates of the two campaigns"
    )

    REPORT_THE_STRUCTURE = (
        "**Report the structure that works.** Name the most probable structure of "
        "the successful trials "
        "(`structures_given_success().most_probable_structure()`) "
        "and its success rate. If it does not beat the previous campaign, go back to "
        "the diagnosis instead of adding more kinds of step"
    )


class TrialCampaignWhenStuckSkill(Skill):
    """
    Running a trial campaign when a behaviour keeps failing, over numbers or structure.
    """

    @classproperty
    def path(cls) -> Path:
        return Path(".claude/skills/trial-campaign-when-stuck/SKILL.md")

    @classproperty
    def description(cls) -> str:
        return (
            "Run a trial campaign when a robot behaviour, such as an action in a "
            "RoboCasa kitchen, keeps failing: decide whether other parameter values "
            "or other steps are needed, then try them from the same starting state. "
            'Use when the developer says a behaviour is "stuck", asks for a '
            "campaign, or asks which steps a plan is missing."
        )

    @classproperty
    def allowed_tools(cls) -> list[AgentTool]:
        return [AgentTool.BASH, AgentTool.READ, AgentTool.WRITE, AgentTool.EDIT]

    @classproperty
    def introduction(cls) -> str:
        return (
            "A behaviour keeps failing and trying it by hand stopped helping. You run "
            "*trial campaigns*: many trials of the behaviour from one saved starting "
            "state, each kept with its parameters, measurements and outcome, and a "
            "model of them that says what made trials succeed.\n\n"
            "The data structures live in krrood "
            "(`krrood.parametrization.trials`: `TrialCampaign`, `ParameterSpace`, "
            "`TrialModel`, and for steps `TrialWithSteps`, `StructureSpace` and "
            "`StructureThenParameters`); read them in the codebase."
        )

    @classproperty
    def sections(cls) -> list[type[Section]]:
        return [
            ProblemKindRules,
            NumbersCampaignRules,
            StructureCampaignRules,
        ]
