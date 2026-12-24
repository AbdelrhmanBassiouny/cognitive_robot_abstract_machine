"""Auto-generated EQL-RDR rule tree.

Edit only to keep the existing rules working: a changed API or domain model is a
reason to edit a rule. Do not change the tree's structure, and do not add rules.
"""
from krrood.entity_query_language.factories import add, alternative, and_, entity, refinement, variable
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
            with refinement(and_(failedGrasp.cameras_apart > 4.7, and_(failedGrasp.load_in_small_lift != None, failedGrasp.load_in_small_lift < 4.15))):
                add(failedGrasp.repair, Repair.LOOK_CLOSER)
                with refinement(and_(failedGrasp.cup_seen_at_y < -158.9, and_(failedGrasp.load_in_small_lift != None, failedGrasp.load_in_small_lift > 3.6))):
                    add(failedGrasp.repair, Repair.NONE)
                    with refinement(failedGrasp.cameras_apart > 15.55):
                        add(failedGrasp.repair, Repair.LOOK_CLOSER)
            with refinement(and_(failedGrasp.cup_seen_at_y < -144.4, failedGrasp.arm_shaking > 1.95)):
                add(failedGrasp.repair, Repair.NONE)
    with alternative(and_(failedGrasp.cup_seen_at_x < 672.25, and_(failedGrasp.load_in_small_lift != None, failedGrasp.load_in_small_lift > 1.65))):
        add(failedGrasp.repair, Repair.LOOK_CLOSER)
        with refinement(failedGrasp.arm_shaking > 2.55):
            add(failedGrasp.repair, Repair.NONE)
        with refinement(and_(failedGrasp.ending == Ending.CLOSED_ON_NOTHING, failedGrasp.cup_seen_at_x < 615.5)):
            add(failedGrasp.repair, Repair.NONE)
            with refinement(and_(failedGrasp.cup_seen_at_x > 593.0, failedGrasp.cameras_apart > 5.8)):
                add(failedGrasp.repair, Repair.LOOK_CLOSER)
        with refinement(and_(failedGrasp.cup_seen_at_y < -228.05, failedGrasp.fingers_off < 7.0)):
            add(failedGrasp.repair, Repair.NONE)
    with alternative(failedGrasp.ending == Ending.SEEMED_FINE):
        add(failedGrasp.repair, Repair.CHECK_PLACE)
    with alternative(failedGrasp.cameras_apart > 16.65):
        add(failedGrasp.repair, Repair.LOOK_CLOSER)
    with refinement(and_(failedGrasp.cameras_apart < 18.25, failedGrasp.fingers_off < 7.4)):
        add(failedGrasp.repair, Repair.NONE)
        with refinement(failedGrasp.cameras_apart > 15.3):
            add(failedGrasp.repair, Repair.LOOK_CLOSER)
        with refinement(failedGrasp.fingers_off < 1.0):
            add(failedGrasp.repair, Repair.LOOK_CLOSER)
    with refinement(failedGrasp.cameras_apart > 14.9):
        add(failedGrasp.repair, Repair.LOOK_CLOSER)
query.build()

# Stable handles for loading.
RDR_CASE_TYPE = FailedGrasp
RDR_CONCLUSION_ATTRIBUTE = "repair"
RDR_CASE_VARIABLE = failedGrasp
RDR_QUERY = query
RDR_CORNER_CASES = {0: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=683.2, cup_seen_at_y=-208.1, arm_shaking=1.5, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=3.3, fingers_off=14.2, shaking_after_swing=4.1, height_on_place=0.1, load_in_small_lift=2.4, opening_change_in_small_lift=0.6, repair=None), 1: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=573.7, cup_seen_at_y=-67.6, arm_shaking=2.5, height_when_touched=None, opening_after_closing=64.2, load_after_lift=-0.2, opening_after_lift=0.1, height_when_put_down=None, cameras_apart=1.3, fingers_off=19.2, shaking_after_swing=2.9, height_on_place=0.5, load_in_small_lift=-0.0, opening_change_in_small_lift=-62.4, repair=None), 2: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=607.4, cup_seen_at_y=-296.1, arm_shaking=1.3, height_when_touched=None, opening_after_closing=61.0, load_after_lift=0.1, opening_after_lift=0.2, height_when_put_down=None, cameras_apart=6.1, fingers_off=14.7, shaking_after_swing=3.1, height_on_place=1.3, load_in_small_lift=2.5, opening_change_in_small_lift=-0.3, repair=None), 3: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=592.8, cup_seen_at_y=-145.4, arm_shaking=1.8, height_when_touched=None, opening_after_closing=61.0, load_after_lift=-0.1, opening_after_lift=-0.1, height_when_put_down=None, cameras_apart=4.0, fingers_off=13.0, shaking_after_swing=2.6, height_on_place=0.0, load_in_small_lift=None, opening_change_in_small_lift=None, repair=None), 4: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=678.3, cup_seen_at_y=-68.7, arm_shaking=3.2, height_when_touched=None, opening_after_closing=60.9, load_after_lift=-0.2, opening_after_lift=-0.4, height_when_put_down=None, cameras_apart=4.8, fingers_off=1.0, shaking_after_swing=3.6, height_on_place=0.5, load_in_small_lift=4.1, opening_change_in_small_lift=-0.5, repair=None), 5: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=613.9, cup_seen_at_y=-161.9, arm_shaking=2.9, height_when_touched=None, opening_after_closing=63.6, load_after_lift=-0.1, opening_after_lift=-0.6, height_when_put_down=None, cameras_apart=5.0, fingers_off=2.3, shaking_after_swing=3.5, height_on_place=0.7, load_in_small_lift=3.8, opening_change_in_small_lift=-0.6, repair=None), 6: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=529.1, cup_seen_at_y=-235.1, arm_shaking=1.3, height_when_touched=None, opening_after_closing=55.6, load_after_lift=-0.1, opening_after_lift=0.3, height_when_put_down=None, cameras_apart=25.8, fingers_off=1.2, shaking_after_swing=3.8, height_on_place=1.5, load_in_small_lift=3.8, opening_change_in_small_lift=0.5, repair=None), 7: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=554.2, cup_seen_at_y=-154.8, arm_shaking=2.7, height_when_touched=None, opening_after_closing=62.6, load_after_lift=0.1, opening_after_lift=-0.5, height_when_put_down=None, cameras_apart=6.7, fingers_off=3.3, shaking_after_swing=2.7, height_on_place=0.3, load_in_small_lift=4.4, opening_change_in_small_lift=-1.1, repair=None), 8: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=670.2, cup_seen_at_y=-61.5, arm_shaking=2.1, height_when_touched=None, opening_after_closing=-0.4, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=31.2, fingers_off=0.9, shaking_after_swing=3.9, height_on_place=0.1, load_in_small_lift=3.4, opening_change_in_small_lift=-0.7, repair=None), 9: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=610.5, cup_seen_at_y=-61.6, arm_shaking=2.6, height_when_touched=None, opening_after_closing=0.1, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=3.4, fingers_off=1.4, shaking_after_swing=3.5, height_on_place=0.8, load_in_small_lift=3.2, opening_change_in_small_lift=-0.7, repair=None), 10: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=556.7, cup_seen_at_y=-284.4, arm_shaking=2.2, height_when_touched=None, opening_after_closing=-0.2, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=8.7, fingers_off=2.7, shaking_after_swing=3.6, height_on_place=1.1, load_in_small_lift=3.5, opening_change_in_small_lift=-0.5, repair=None), 11: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=593.2, cup_seen_at_y=-60.9, arm_shaking=2.0, height_when_touched=None, opening_after_closing=0.1, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=7.0, fingers_off=2.7, shaking_after_swing=2.6, height_on_place=1.0, load_in_small_lift=2.7, opening_change_in_small_lift=0.1, repair=None), 12: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=657.8, cup_seen_at_y=-228.1, arm_shaking=1.2, height_when_touched=None, opening_after_closing=0.3, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=4.3, fingers_off=1.0, shaking_after_swing=3.8, height_on_place=0.4, load_in_small_lift=4.2, opening_change_in_small_lift=-0.4, repair=None), 13: FailedGrasp(ending=Ending.SEEMED_FINE, cup_seen_at_x=714.9, cup_seen_at_y=-202.2, arm_shaking=1.4, height_when_touched=None, opening_after_closing=67.1, load_after_lift=3.7, opening_after_lift=66.8, height_when_put_down=101.8, cameras_apart=7.0, fingers_off=2.2, shaking_after_swing=3.9, height_on_place=5.4, load_in_small_lift=3.6, opening_change_in_small_lift=-0.3, repair=None), 14: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=724.1, cup_seen_at_y=-173.6, arm_shaking=1.8, height_when_touched=None, opening_after_closing=0.7, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=31.6, fingers_off=0.8, shaking_after_swing=4.1, height_on_place=0.4, load_in_small_lift=3.0, opening_change_in_small_lift=-0.4, repair=None), 15: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=714.6, cup_seen_at_y=-134.0, arm_shaking=1.3, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=5.3, fingers_off=1.8, shaking_after_swing=3.6, height_on_place=1.0, load_in_small_lift=4.3, opening_change_in_small_lift=0.1, repair=None), 16: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=568.4, cup_seen_at_y=-210.2, arm_shaking=1.8, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=17.7, fingers_off=0.8, shaking_after_swing=3.4, height_on_place=1.8, load_in_small_lift=3.5, opening_change_in_small_lift=-0.5, repair=None), 17: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=630.9, cup_seen_at_y=-74.2, arm_shaking=3.5, height_when_touched=118.1, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=4.6, fingers_off=0.6, shaking_after_swing=4.2, height_on_place=0.2, load_in_small_lift=4.2, opening_change_in_small_lift=-0.4, repair=None), 18: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=663.5, cup_seen_at_y=-83.9, arm_shaking=2.3, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=22.8, fingers_off=0.5, shaking_after_swing=3.6, height_on_place=0.1, load_in_small_lift=3.7, opening_change_in_small_lift=0.5, repair=None)}