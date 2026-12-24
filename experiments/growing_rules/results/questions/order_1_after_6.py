"""Auto-generated EQL-RDR rule tree.

Edit only to keep the existing rules working: a changed API or domain model is a
reason to edit a rule. Do not change the tree's structure, and do not add rules.
"""
from krrood.entity_query_language.factories import add, alternative, entity, refinement, variable
from practice_cases import Ending, FailedGrasp, Repair

failedGrasp = variable(FailedGrasp, domain=[])
query = entity(failedGrasp).where(failedGrasp.ending == Ending.TOUCHED_ON_THE_WAY)
with query:
    add(failedGrasp.repair, Repair.RECALIBRATE_HAND)
    with alternative(failedGrasp.ending == Ending.SLID_OUT):
        add(failedGrasp.repair, Repair.RECALIBRATE_HAND)
        with refinement(failedGrasp.cup_seen_at_y < -262.05):
            add(failedGrasp.repair, Repair.LOOK_CLOSER)
        with refinement(failedGrasp.fingers_off < 13.6):
            add(failedGrasp.repair, Repair.MOVE_SLOWLY)
query.build()

# Stable handles for loading.
RDR_CASE_TYPE = FailedGrasp
RDR_CONCLUSION_ATTRIBUTE = "repair"
RDR_CASE_VARIABLE = failedGrasp
RDR_QUERY = query
RDR_CORNER_CASES = {0: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=683.2, cup_seen_at_y=-208.1, arm_shaking=1.5, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=3.3, fingers_off=14.2, shaking_after_swing=4.1, height_on_place=0.1, load_in_small_lift=2.4, opening_change_in_small_lift=0.6, repair=None), 1: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=573.7, cup_seen_at_y=-67.6, arm_shaking=2.5, height_when_touched=None, opening_after_closing=64.2, load_after_lift=-0.2, opening_after_lift=0.1, height_when_put_down=None, cameras_apart=1.3, fingers_off=19.2, shaking_after_swing=2.9, height_on_place=0.5, load_in_small_lift=-0.0, opening_change_in_small_lift=-62.4, repair=None), 2: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=607.4, cup_seen_at_y=-296.1, arm_shaking=1.3, height_when_touched=None, opening_after_closing=61.0, load_after_lift=0.1, opening_after_lift=0.2, height_when_put_down=None, cameras_apart=6.1, fingers_off=14.7, shaking_after_swing=3.1, height_on_place=1.3, load_in_small_lift=2.5, opening_change_in_small_lift=-0.3, repair=None), 3: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=592.8, cup_seen_at_y=-145.4, arm_shaking=1.8, height_when_touched=None, opening_after_closing=61.0, load_after_lift=-0.1, opening_after_lift=-0.1, height_when_put_down=None, cameras_apart=4.0, fingers_off=13.0, shaking_after_swing=2.6, height_on_place=0.0, load_in_small_lift=None, opening_change_in_small_lift=None, repair=None)}