"""Auto-generated EQL-RDR rule tree.

Edit only to keep the existing rules working: a changed API or domain model is a
reason to edit a rule. Do not change the tree's structure, and do not add rules.
"""
from krrood.entity_query_language.factories import add, alternative, and_, entity, refinement, variable
from practice_cases import Ending, FailedGrasp, Repair

failedGrasp = variable(FailedGrasp, domain=[])
query = entity(failedGrasp).where(failedGrasp.ending == Ending.TOUCHED_ON_THE_WAY)
with query:
    add(failedGrasp.repair, Repair.MOVE_SLOWLY)
    with alternative(failedGrasp.ending == Ending.SLID_OUT):
        add(failedGrasp.repair, Repair.MOVE_SLOWLY)
        with refinement(and_(failedGrasp.cup_seen_at_y > -107.05, failedGrasp.cameras_apart > 4.65)):
            add(failedGrasp.repair, Repair.LOOK_CLOSER)
            with refinement(and_(failedGrasp.opening_after_closing != None, failedGrasp.opening_after_closing > 66.9)):
                add(failedGrasp.repair, Repair.SQUEEZE_HARDER)
        with refinement(and_(failedGrasp.cup_seen_at_y < -153.65, and_(failedGrasp.load_in_small_lift != None, failedGrasp.load_in_small_lift > 3.5))):
            add(failedGrasp.repair, Repair.NONE)
            with refinement(failedGrasp.cameras_apart > 16.2):
                add(failedGrasp.repair, Repair.LOOK_CLOSER)
        with refinement(and_(failedGrasp.cup_seen_at_y < -184.6, failedGrasp.fingers_off > 10.55)):
            add(failedGrasp.repair, Repair.RECALIBRATE_HAND)
            with refinement(and_(and_(failedGrasp.opening_after_closing != None, failedGrasp.opening_after_closing < 63.55), failedGrasp.cameras_apart > 5.35)):
                add(failedGrasp.repair, Repair.LOOK_CLOSER)
        with refinement(failedGrasp.cameras_apart > 15.25):
            add(failedGrasp.repair, Repair.LOOK_CLOSER)
    with alternative(failedGrasp.ending == Ending.CLOSED_ON_NOTHING):
        add(failedGrasp.repair, Repair.LOOK_CLOSER)
        with refinement(failedGrasp.cup_seen_at_x > 601.85):
            add(failedGrasp.repair, Repair.NONE)
            with refinement(and_(failedGrasp.cup_seen_at_y > -174.15, and_(failedGrasp.opening_change_in_small_lift != None, failedGrasp.opening_change_in_small_lift > -0.7))):
                add(failedGrasp.repair, Repair.LOOK_CLOSER)
            with refinement(failedGrasp.cameras_apart > 17.6):
                add(failedGrasp.repair, Repair.LOOK_CLOSER)
    with alternative(failedGrasp.ending == Ending.SEEMED_FINE):
        add(failedGrasp.repair, Repair.CHECK_PLACE)
    with refinement(failedGrasp.arm_shaking > 2.1):
        add(failedGrasp.repair, Repair.NONE)
        with refinement(and_(failedGrasp.cup_seen_at_y < -141.85, failedGrasp.fingers_off > 1.95)):
            add(failedGrasp.repair, Repair.MOVE_SLOWLY)
    with refinement(failedGrasp.cameras_apart > 11.65):
        add(failedGrasp.repair, Repair.LOOK_CLOSER)
        with refinement(failedGrasp.cup_seen_at_y < -244.45):
            add(failedGrasp.repair, Repair.RECALIBRATE_HAND)
            with refinement(and_(failedGrasp.cup_seen_at_y < -218.1, and_(failedGrasp.load_in_small_lift != None, failedGrasp.load_in_small_lift > 3.95))):
                add(failedGrasp.repair, Repair.NONE)
    with refinement(and_(failedGrasp.fingers_off > 9.1, failedGrasp.shaking_after_swing > 3.25)):
        add(failedGrasp.repair, Repair.RECALIBRATE_HAND)
query.build()

# Stable handles for loading.
RDR_CASE_TYPE = FailedGrasp
RDR_CONCLUSION_ATTRIBUTE = "repair"
RDR_CASE_VARIABLE = failedGrasp
RDR_QUERY = query
RDR_CORNER_CASES = {0: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=561.7, cup_seen_at_y=-174.7, arm_shaking=1.8, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=2.6, fingers_off=2.9, shaking_after_swing=3.4, height_on_place=1.0, load_in_small_lift=3.4, opening_change_in_small_lift=0.2, repair=None), 1: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=592.8, cup_seen_at_y=-145.4, arm_shaking=1.8, height_when_touched=None, opening_after_closing=61.0, load_after_lift=-0.1, opening_after_lift=-0.1, height_when_put_down=None, cameras_apart=4.0, fingers_off=13.0, shaking_after_swing=2.6, height_on_place=0.0, load_in_small_lift=None, opening_change_in_small_lift=None, repair=None), 2: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=678.3, cup_seen_at_y=-68.7, arm_shaking=3.2, height_when_touched=None, opening_after_closing=60.9, load_after_lift=-0.2, opening_after_lift=-0.4, height_when_put_down=None, cameras_apart=4.8, fingers_off=1.0, shaking_after_swing=3.6, height_on_place=0.5, load_in_small_lift=4.1, opening_change_in_small_lift=-0.5, repair=None), 3: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=712.2, cup_seen_at_y=-84.8, arm_shaking=1.9, height_when_touched=None, opening_after_closing=67.7, load_after_lift=0.0, opening_after_lift=-0.4, height_when_put_down=None, cameras_apart=6.2, fingers_off=1.3, shaking_after_swing=3.1, height_on_place=0.7, load_in_small_lift=0.5, opening_change_in_small_lift=-1.2, repair=None), 4: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=613.9, cup_seen_at_y=-161.9, arm_shaking=2.9, height_when_touched=None, opening_after_closing=63.6, load_after_lift=-0.1, opening_after_lift=-0.6, height_when_put_down=None, cameras_apart=5.0, fingers_off=2.3, shaking_after_swing=3.5, height_on_place=0.7, load_in_small_lift=3.8, opening_change_in_small_lift=-0.6, repair=None), 5: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=529.1, cup_seen_at_y=-235.1, arm_shaking=1.3, height_when_touched=None, opening_after_closing=55.6, load_after_lift=-0.1, opening_after_lift=0.3, height_when_put_down=None, cameras_apart=25.8, fingers_off=1.2, shaking_after_swing=3.8, height_on_place=1.5, load_in_small_lift=3.8, opening_change_in_small_lift=0.5, repair=None), 6: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=674.3, cup_seen_at_y=-195.6, arm_shaking=1.5, height_when_touched=None, opening_after_closing=56.9, load_after_lift=0.0, opening_after_lift=-0.3, height_when_put_down=None, cameras_apart=4.6, fingers_off=19.7, shaking_after_swing=4.2, height_on_place=0.6, load_in_small_lift=-0.1, opening_change_in_small_lift=-62.0, repair=None), 7: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=607.4, cup_seen_at_y=-296.1, arm_shaking=1.3, height_when_touched=None, opening_after_closing=61.0, load_after_lift=0.1, opening_after_lift=0.2, height_when_put_down=None, cameras_apart=6.1, fingers_off=14.7, shaking_after_swing=3.1, height_on_place=1.3, load_in_small_lift=2.5, opening_change_in_small_lift=-0.3, repair=None), 8: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=603.6, cup_seen_at_y=-137.4, arm_shaking=2.2, height_when_touched=None, opening_after_closing=58.1, load_after_lift=0.0, opening_after_lift=-0.2, height_when_put_down=None, cameras_apart=23.8, fingers_off=0.9, shaking_after_swing=3.4, height_on_place=1.2, load_in_small_lift=3.6, opening_change_in_small_lift=1.2, repair=None), 9: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=593.2, cup_seen_at_y=-60.9, arm_shaking=2.0, height_when_touched=None, opening_after_closing=0.1, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=7.0, fingers_off=2.7, shaking_after_swing=2.6, height_on_place=1.0, load_in_small_lift=2.7, opening_change_in_small_lift=0.1, repair=None), 10: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=610.5, cup_seen_at_y=-61.6, arm_shaking=2.6, height_when_touched=None, opening_after_closing=0.1, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=3.4, fingers_off=1.4, shaking_after_swing=3.5, height_on_place=0.8, load_in_small_lift=3.2, opening_change_in_small_lift=-0.7, repair=None), 11: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=724.1, cup_seen_at_y=-173.6, arm_shaking=1.8, height_when_touched=None, opening_after_closing=0.7, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=31.6, fingers_off=0.8, shaking_after_swing=4.1, height_on_place=0.4, load_in_small_lift=3.0, opening_change_in_small_lift=-0.4, repair=None), 12: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=670.2, cup_seen_at_y=-61.5, arm_shaking=2.1, height_when_touched=None, opening_after_closing=-0.4, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=31.2, fingers_off=0.9, shaking_after_swing=3.9, height_on_place=0.1, load_in_small_lift=3.4, opening_change_in_small_lift=-0.7, repair=None), 13: FailedGrasp(ending=Ending.SEEMED_FINE, cup_seen_at_x=567.6, cup_seen_at_y=-142.3, arm_shaking=2.0, height_when_touched=None, opening_after_closing=66.1, load_after_lift=2.6, opening_after_lift=66.6, height_when_put_down=101.1, cameras_apart=4.5, fingers_off=0.7, shaking_after_swing=3.3, height_on_place=6.3, load_in_small_lift=2.6, opening_change_in_small_lift=-1.0, repair=None), 14: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=570.9, cup_seen_at_y=-227.0, arm_shaking=2.2, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=6.6, fingers_off=1.5, shaking_after_swing=3.6, height_on_place=1.7, load_in_small_lift=4.1, opening_change_in_small_lift=1.2, repair=None), 15: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=566.3, cup_seen_at_y=-215.0, arm_shaking=2.3, height_when_touched=118.1, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=6.7, fingers_off=2.5, shaking_after_swing=3.9, height_on_place=2.5, load_in_small_lift=2.7, opening_change_in_small_lift=-0.4, repair=None), 16: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=592.0, cup_seen_at_y=-147.9, arm_shaking=1.9, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=16.3, fingers_off=0.4, shaking_after_swing=3.4, height_on_place=0.8, load_in_small_lift=4.1, opening_change_in_small_lift=-0.5, repair=None), 17: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=575.0, cup_seen_at_y=-253.8, arm_shaking=1.5, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=12.1, fingers_off=11.0, shaking_after_swing=3.6, height_on_place=0.6, load_in_small_lift=None, opening_change_in_small_lift=None, repair=None), 18: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=594.3, cup_seen_at_y=-274.3, arm_shaking=2.1, height_when_touched=118.1, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=12.9, fingers_off=4.2, shaking_after_swing=2.9, height_on_place=0.4, load_in_small_lift=4.3, opening_change_in_small_lift=-0.7, repair=None), 19: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=667.6, cup_seen_at_y=-282.8, arm_shaking=0.9, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=5.0, fingers_off=15.5, shaking_after_swing=3.3, height_on_place=0.4, load_in_small_lift=None, opening_change_in_small_lift=None, repair=None)}