## krrollywood-repository (plan krrollywood), from #472 video-core

Plan:
- Build the repository from #472's head ecdf83325 (claude/pensive-albattani-2j50zr); #472 (upstream cram2#742) is not merged.

Done on #472:
- Package renamed crollywood (ee1e7bdad), answering upstream round 1: renames, SoundChannel, Kokoro StrEnums, NDArray, full_view.
- Fork round 4 (ecdf83325): venue limits out of the package (to experiments/video with #429); VideoProduction.size_allowed_for is the hook. 143 tests passed.
- #471 lists the API changes #429 and manim-scenes must follow.

Open, carried over:
- Upstream cram2#742: tomsch420's re-review; how a timeline scene is modelled.
- submission.py thread stays open until the limits land in experiments/video (#429).
- Fork threads waiting on the owner: AxisAlignedBox as Bounds, tuples, presentation library, Framing box, InsetStill/FootageScene names, test literals, SemDT depth/width, cache constants, LICENSE, voices str, Video vs Film.
