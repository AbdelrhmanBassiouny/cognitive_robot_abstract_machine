"""Auto-generated EQL-RDR rule tree.

Edit only to keep the existing rules working: a changed API or domain model is a
reason to edit a rule. Do not change the tree's structure, and do not add rules.
"""
from krrood.entity_query_language.factories import add, alternative, and_, entity, refinement, variable
from practice_cases import Ending, FailedGrasp, Repair

failedGrasp = variable(FailedGrasp, domain=[])
query = entity(failedGrasp).where(failedGrasp.ending == Ending.SLID_OUT)
with query:
    add(failedGrasp.repair, Repair.LOOK_CLOSER)
    with alternative(failedGrasp.ending == Ending.TOUCHED_ON_THE_WAY):
        add(failedGrasp.repair, Repair.MOVE_SLOWLY)
        with refinement(failedGrasp.fingers_off < 2.2):
            add(failedGrasp.repair, Repair.LOOK_CLOSER)
            with refinement(and_(failedGrasp.cameras_apart < 4.25, and_(failedGrasp.load_in_small_lift != None, failedGrasp.load_in_small_lift > 2.8))):
                add(failedGrasp.repair, Repair.NONE)
        with refinement(failedGrasp.cup_seen_at_x > 643.4):
            add(failedGrasp.repair, Repair.RECALIBRATE_HAND)
        with refinement(failedGrasp.cameras_apart > 12.2):
            add(failedGrasp.repair, Repair.LOOK_CLOSER)
        with refinement(and_(failedGrasp.cameras_apart < 4.8, and_(failedGrasp.load_in_small_lift != None, failedGrasp.load_in_small_lift > 2.7))):
            add(failedGrasp.repair, Repair.NONE)
    with alternative(failedGrasp.ending == Ending.CLOSED_ON_NOTHING):
        add(failedGrasp.repair, Repair.NONE)
        with refinement(failedGrasp.cup_seen_at_y > -182.35):
            add(failedGrasp.repair, Repair.LOOK_CLOSER)
            with refinement(and_(failedGrasp.opening_after_closing != None, failedGrasp.opening_after_closing < 0.1)):
                add(failedGrasp.repair, Repair.CHECK_PLACE)
                with refinement(and_(failedGrasp.ending == Ending.CLOSED_ON_NOTHING, and_(failedGrasp.load_in_small_lift != None, failedGrasp.load_in_small_lift > 3.55))):
                    add(failedGrasp.repair, Repair.NONE)
                    with refinement(failedGrasp.cameras_apart > 22.7):
                        add(failedGrasp.repair, Repair.LOOK_CLOSER)
                with refinement(and_(failedGrasp.cup_seen_at_x > 586.3, and_(failedGrasp.load_in_small_lift != None, failedGrasp.load_in_small_lift < 1.35))):
                    add(failedGrasp.repair, Repair.SQUEEZE_HARDER)
            with refinement(and_(failedGrasp.cameras_apart < 5.5, failedGrasp.fingers_off > 11.05)):
                add(failedGrasp.repair, Repair.RECALIBRATE_HAND)
            with refinement(and_(failedGrasp.cameras_apart < 4.1, failedGrasp.height_on_place > 0.75)):
                add(failedGrasp.repair, Repair.NONE)
        with refinement(and_(failedGrasp.cup_seen_at_x < 572.95, failedGrasp.cameras_apart > 6.55)):
            add(failedGrasp.repair, Repair.MOVE_SLOWLY)
    with alternative(failedGrasp.height_on_place > 6.85):
        add(failedGrasp.repair, Repair.CHECK_PLACE)
    with refinement(failedGrasp.cameras_apart < 3.7):
        add(failedGrasp.repair, Repair.RECALIBRATE_HAND)
    with refinement(and_(failedGrasp.cup_seen_at_x < 618.25, failedGrasp.height_on_place < 0.75)):
        add(failedGrasp.repair, Repair.NONE)
query.build()

# Stable handles for loading.
RDR_CASE_TYPE = FailedGrasp
RDR_CONCLUSION_ATTRIBUTE = "repair"
RDR_CASE_VARIABLE = failedGrasp
RDR_QUERY = query
RDR_CORNER_CASES = {0: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=603.6, cup_seen_at_y=-137.4, arm_shaking=2.2, height_when_touched=None, opening_after_closing=58.1, load_after_lift=0.0, opening_after_lift=-0.2, height_when_put_down=None, cameras_apart=23.8, fingers_off=0.9, shaking_after_swing=3.4, height_on_place=1.2, load_in_small_lift=3.6, opening_change_in_small_lift=1.2, repair=None), 1: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=566.3, cup_seen_at_y=-215.0, arm_shaking=2.3, height_when_touched=118.1, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=6.7, fingers_off=2.5, shaking_after_swing=3.9, height_on_place=2.5, load_in_small_lift=2.7, opening_change_in_small_lift=-0.4, repair=None), 2: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=603.2, cup_seen_at_y=-55.6, arm_shaking=2.0, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=18.9, fingers_off=1.9, shaking_after_swing=3.0, height_on_place=1.1, load_in_small_lift=4.1, opening_change_in_small_lift=1.5, repair=None), 3: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=561.9, cup_seen_at_y=-99.9, arm_shaking=2.4, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=4.2, fingers_off=1.5, shaking_after_swing=3.6, height_on_place=0.7, load_in_small_lift=3.0, opening_change_in_small_lift=-0.7, repair=None), 4: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=683.2, cup_seen_at_y=-208.1, arm_shaking=1.5, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=3.3, fingers_off=14.2, shaking_after_swing=4.1, height_on_place=0.1, load_in_small_lift=2.4, opening_change_in_small_lift=0.6, repair=None), 5: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=622.6, cup_seen_at_y=-101.2, arm_shaking=2.1, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=17.4, fingers_off=4.0, shaking_after_swing=3.5, height_on_place=2.4, load_in_small_lift=3.3, opening_change_in_small_lift=-0.7, repair=None), 6: FailedGrasp(ending=Ending.TOUCHED_ON_THE_WAY, cup_seen_at_x=612.6, cup_seen_at_y=-205.9, arm_shaking=1.7, height_when_touched=117.6, opening_after_closing=None, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=3.5, fingers_off=3.0, shaking_after_swing=3.4, height_on_place=1.9, load_in_small_lift=2.9, opening_change_in_small_lift=0.5, repair=None), 7: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=681.8, cup_seen_at_y=-281.2, arm_shaking=1.2, height_when_touched=None, opening_after_closing=0.2, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=6.7, fingers_off=1.6, shaking_after_swing=3.3, height_on_place=0.3, load_in_small_lift=3.6, opening_change_in_small_lift=-0.4, repair=None), 8: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=611.7, cup_seen_at_y=-149.7, arm_shaking=2.1, height_when_touched=None, opening_after_closing=0.2, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=23.1, fingers_off=1.3, shaking_after_swing=3.5, height_on_place=1.0, load_in_small_lift=2.6, opening_change_in_small_lift=0.0, repair=None), 9: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=593.9, cup_seen_at_y=-117.4, arm_shaking=2.3, height_when_touched=None, opening_after_closing=-0.0, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=4.1, fingers_off=2.2, shaking_after_swing=3.5, height_on_place=14.7, load_in_small_lift=2.5, opening_change_in_small_lift=0.4, repair=None), 10: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=556.8, cup_seen_at_y=-87.5, arm_shaking=2.8, height_when_touched=None, opening_after_closing=-0.1, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=4.0, fingers_off=1.6, shaking_after_swing=3.7, height_on_place=1.6, load_in_small_lift=3.8, opening_change_in_small_lift=0.7, repair=None), 11: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=663.0, cup_seen_at_y=-148.5, arm_shaking=1.5, height_when_touched=None, opening_after_closing=-0.3, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=38.7, fingers_off=2.4, shaking_after_swing=3.5, height_on_place=0.1, load_in_small_lift=3.7, opening_change_in_small_lift=-0.1, repair=None), 12: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=598.9, cup_seen_at_y=-112.4, arm_shaking=2.2, height_when_touched=None, opening_after_closing=0.0, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=4.3, fingers_off=0.6, shaking_after_swing=3.8, height_on_place=1.3, load_in_small_lift=0.3, opening_change_in_small_lift=-0.7, repair=None), 13: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=570.4, cup_seen_at_y=-162.5, arm_shaking=3.2, height_when_touched=None, opening_after_closing=0.4, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=4.9, fingers_off=19.3, shaking_after_swing=5.2, height_on_place=1.6, load_in_small_lift=-1.6, opening_change_in_small_lift=-64.2, repair=None), 14: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=610.5, cup_seen_at_y=-61.6, arm_shaking=2.6, height_when_touched=None, opening_after_closing=0.1, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=3.4, fingers_off=1.4, shaking_after_swing=3.5, height_on_place=0.8, load_in_small_lift=3.2, opening_change_in_small_lift=-0.7, repair=None), 15: FailedGrasp(ending=Ending.CLOSED_ON_NOTHING, cup_seen_at_x=572.2, cup_seen_at_y=-217.2, arm_shaking=2.2, height_when_touched=None, opening_after_closing=-0.3, load_after_lift=None, opening_after_lift=None, height_when_put_down=None, cameras_apart=7.1, fingers_off=1.3, shaking_after_swing=3.3, height_on_place=1.7, load_in_small_lift=3.9, opening_change_in_small_lift=-0.3, repair=None), 16: FailedGrasp(ending=Ending.SEEMED_FINE, cup_seen_at_x=634.3, cup_seen_at_y=-188.4, arm_shaking=1.9, height_when_touched=None, opening_after_closing=66.6, load_after_lift=4.4, opening_after_lift=67.3, height_when_put_down=108.4, cameras_apart=4.3, fingers_off=2.8, shaking_after_swing=3.7, height_on_place=12.4, load_in_small_lift=None, opening_change_in_small_lift=None, repair=None), 17: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=573.7, cup_seen_at_y=-67.6, arm_shaking=2.5, height_when_touched=None, opening_after_closing=64.2, load_after_lift=-0.2, opening_after_lift=0.1, height_when_put_down=None, cameras_apart=1.3, fingers_off=19.2, shaking_after_swing=2.9, height_on_place=0.5, load_in_small_lift=-0.0, opening_change_in_small_lift=-62.4, repair=None), 18: FailedGrasp(ending=Ending.SLID_OUT, cup_seen_at_x=613.9, cup_seen_at_y=-161.9, arm_shaking=2.9, height_when_touched=None, opening_after_closing=63.6, load_after_lift=-0.1, opening_after_lift=-0.6, height_when_put_down=None, cameras_apart=5.0, fingers_off=2.3, shaking_after_swing=3.5, height_on_place=0.7, load_in_small_lift=3.8, opening_change_in_small_lift=-0.6, repair=None)}