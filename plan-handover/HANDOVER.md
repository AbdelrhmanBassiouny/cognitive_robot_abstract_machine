# Plan handover

Instructions for continuing 1 handed-over plan. Each item below is one pull
request's worth of work: what it does, where it stands, what it builds on and what is
already known about it.

If `basstler` is installed, do not follow this file: run `basstler plan-handover import`
from a checkout of your fork of the project, or of the repository below if you push to it,
instead.

| Plan | Items | Underway | Not started |
| --- | --- | --- | --- |
| [krrollywood, the narrated-video package, in its own repository](#plan-krrollywood) | 5 | 1 | 4 |

## Rules

- Read the project's `AGENTS.md` (else `CLAUDE.md`) before changing anything.
- Follow the standing rules of the item's plan. They bind every item as much as its own notes.
- Work one item per session. Plans are listed after the plans they depend on.
- Underway items live on branches of
  [AbdelrhmanBassiouny/cognitive_robot_abstract_machine](https://github.com/AbdelrhmanBassiouny/cognitive_robot_abstract_machine),
  [cram2/crollywood](https://github.com/cram2/crollywood).
  Continuing one means pushing there; without write access, push the branch to your fork
  and open its pull request again from there.
- The sessions that started these items cannot be opened. What they decided is in each
  item's notes, its progress note and its pull request.

## Working an item

1. Check its dependencies: start it once they have merged, else stack it on the branch of
   the one that has not.
2. If it has a branch, check it out and build on it. Read its pull request, its
   description, every unresolved review thread, and its progress note.
3. If it has no branch, cut one from that unmerged dependency's branch, else from the
   default branch, and open a draft pull request.
4. Read the comments on the plan's tracking issue: structural changes to the plan are
   posted there.
5. Plan the change with tests first, implement it, and keep the pull request's
   description and the progress note true to the work.

<a id="plan-krrollywood"></a>
## Plan `krrollywood`: krrollywood, the narrated-video package, in its own repository

Everything krrollywood (crollywood from #472, renamed) needs to stand as its own repository on krrood and krrood_image instead of semantic_digital_twin: krrood.units landed in krrood, the krrood_image domain model, the repository itself, its move onto krrood_image, and the Manim explainer scenes built on it. #472 is never merged.

Tracking issue: [AbdelrhmanBassiouny/cognitive_robot_abstract_machine#624](https://github.com/AbdelrhmanBassiouny/cognitive_robot_abstract_machine/issues/624).
Plan files: [`plans/krrollywood`](plans/krrollywood).

### Standing rules

- krrollywood is the crollywood package of #472 (renamed from cramcorder upstream on cram2#742, then to krrollywood); it lives in its own repository, cram2/crollywood, and #472 is never merged.
- krrollywood depends on krrood, krrood_image and libraries outside this repository; once krrollywood-on-krrimage lands, never on semantic_digital_twin.
- #429 (general-video-production's icra-video-on-core) imports krrollywood: post every API change it must follow on that plan's tracking issue #471, which already lists the earlier ones.
- krrood_image design decisions live in https://claude.ai/artifact/SCiXWvLcV7mequpATSTrsS (shared with domain-models, which builds image extensions on krrimage); read it before starting or resolving krrimage.
- Never duplicate a class to drop a dependency, and never keep two implementations of one concept. A move breaks the old imports: nothing is re-exported from the old module, and the same PR migrates every import in the workspace (cram2#835 review).
- A space is a point set (ImagePlane); values are CoordinateRepresentations of a CoordinateSystem on it. One image plane per sensor, shared by every image it takes; an image is pixels in an ImageCoordinateSystem on it. Where and when an image was taken is a Capture role on the image, never fields of the image.

<a id="krrollywood--krrood-units"></a>
### `krrood-units`: krrood.units (Quantity, DataSize, BitRate) and the exceptions it raises land in krrood

- **Status:** not started
- **Recommended model:** sonnet
- **Branch:** `claude/krrood-units`
- **Depends on:** nothing

krrollywood imports krrood.units, which exists only on #472 (462730291 moved it there: krrood/src/krrood/units.py and its exceptions in krrood/exceptions.py). Land it on main with its tests and promote it to cram2, so the standalone repository depends on a released krrood instead of a branch.

<a id="krrollywood--krrimage"></a>
### `krrimage`: domain_models/krrood_image (images, colours, pixels) with Color moved out of SemDT

- **Status:** in progress
- **Recommended model:** sonnet
- **Branch:** `claude/crollywood-refactor-shared-classes-e8jtm9`
- **Pull request:** [AbdelrhmanBassiouny/cognitive_robot_abstract_machine#524](https://github.com/AbdelrhmanBassiouny/cognitive_robot_abstract_machine/pull/524)
- **Progress note:** [`pr-progress/claude/crollywood-refactor-shared-classes-e8jtm9.md`](pr-progress/claude/crollywood-refactor-shared-classes-e8jtm9.md)
- **Depends on:** nothing
- **Stacked on work not handed over:** This item stacked on work that was not handed over, described in external_dependencies. Whoever continues the item decides whether to repeat, replace, ignore or depend on that work.
  - `domain-models/planar-point-interface`: krrood_spatial_math's casadi-free base (spaces, coordinate systems and frames, points, coordinate changes, SpaceMap) and SemDT's spatial types implementing it, with the folded planar, rename, projection, action, frame-check and world-as-space items (in progress, branch `claude/krrspatial-interfaces`, [pull request](https://github.com/AbdelrhmanBassiouny/cognitive_robot_abstract_machine/pull/527)). Its plan: Shared types move out of SemDT and crollywood into standalone packages under domain_models/. krrood_spatial_math (was krrspatial) holds SemDT's casadi spatial types behind casadi-free frame and change interfaces; krrood_image (was krrimage) holds images, colours and pixels on krrood alone. krrood_image itself (krrimage) and moving krrollywood onto it are the krrollywood plan's. Design decisions: https://claude.ai/artifact/SCiXWvLcV7mequpATSTrsS Its notes: #527: the casadi-free base and SemDT adopting it, the planar, imports, projection, action, frame-check and world-as-space items folded in. Frame kinds name their axes; the inner product is EuclideanSpace's, cross only Vector3Dimensional's. A frame states the embedded_plane it lies on in every state; SemDT derives it from connections. RotationMatrix is an Orientation value; HomogeneousTransformationMatrix3Dimensional is the only 3D change, and T.rotation its rotation-only part. api-break; migration in the PR description. Promoted as cram2#1019.

krrood_image with ImagePlane, ImageCoordinateSystem an AffineFrame, ImagePoint/ImageVector; HSV Color moved keyword-only with every import and call migrated (api-break). Head 9796a142 is 291 commits behind #527's 0e5450d6: it still uses EuclideanSpace2Dimensional, Point[frame, float, vector] and its own arithmetic. Next: merge #527, port to Point[vector] and frame axes, and make ImageVector, ImagePoint and ImageBox generic over the coordinate type (Pixel, PixelBox, Resolution and largest_centred stay numeric), test-first with sm.Scalar.

Blockers:

- Opens to cram2 only after #527 merges there.

<a id="krrollywood--krrollywood-repository"></a>
### `krrollywood-repository`: The krrollywood repository holds #472's crollywood package and tests, renamed krrollywood, with its own CI

- **Status:** not started
- **Recommended model:** sonnet
- **Branch:** `claude/krrollywood-repository`
- **Progress note:** [`pr-progress/claude/krrollywood-repository.md`](pr-progress/claude/krrollywood-repository.md)
- **Depends on:** [`krrood-units`](#krrollywood--krrood-units)

Start from #472's head (claude/pensive-albattani-2j50zr, ecdf83325): crollywood/ and test/crollywood_test become the new repository's package and tests, renamed krrollywood (module, CROLLYWOOD_CACHE), with the narrator extra and a CI running the tests. Still on semantic_digital_twin until krrollywood-on-krrimage. The open review threads in #472's progress note carry over. Creating the repository under cram2 needs someone with rights there.

<a id="krrollywood--krrollywood-on-krrimage"></a>
### `krrollywood-on-krrimage`: krrollywood depends on krrood_image instead of semantic_digital_twin and its own frame types

- **Status:** not started
- **Recommended model:** sonnet
- **Branch:** `claude/krrollywood-on-krrimage`
- **Depends on:** [`krrollywood-repository`](#krrollywood--krrollywood-repository), [`krrimage`](#krrollywood--krrimage)

Color, Point2, PlanarBoundingBox and HomogeneousTransformationMatrix come from krrood_image (or krrood_spatial_math) instead of semantic_digital_twin, which leaves the dependencies; the frame types moved to krrood_image in #524. Post every API change #429 must follow on #471.

<a id="krrollywood--manim-scenes"></a>
### `manim-scenes`: Animated explainer scenes drawn with Manim, narrated and timed by the package

- **Status:** not started
- **Recommended model:** sonnet
- **Branch:** `claude/video-manim-scenes`
- **Depends on:** [`krrollywood-on-krrimage`](#krrollywood--krrollywood-on-krrimage)

An AnimatedScene in krrollywood.animation (its own optional extra, since Manim needs cairo and pango) turns a Manim scene into a TimelineScene's video: the storyboard hands it each NarratedLine's spoken length (replacing timing.json), one beat per line (the beats-used check becomes an exception), no sound or captions of its own, rendered to PNG frames or a lossless clip and read back so the picture is compressed once.

