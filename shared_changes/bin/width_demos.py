"""Old and new width of the objects the coraplex demos grasp, that can be built without ROS packages."""
import sys; sys.path.insert(0, "coraplex/demos/coraplex_tracy_montessori_demo"); sys.path.insert(0, "coraplex/demos")
import numpy as np
from krrood_spatial_math.spatial_types import *
from semantic_digital_twin.grasping.grasp_candidates import GraspCandidate
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.world_entity import Body
from semantic_digital_twin.world_description.shape_collection import ShapeCollection
from semantic_digital_twin.semantic_annotations.semantic_annotations import *
from coraplex_tracy_montessori_demo.demo import ShapeSortingPieceSet, ShapeSortingPiece
def old_width(g):
    b = g.graspable.root.collision.bounding_box_collection_in_frame(reference_frame=g.graspable.root).bounding_box()
    e = np.array([i.upper - i.lower for i in (b.x_interval, b.y_interval, b.z_interval)])
    return float(np.abs(g.grasp_pose.to_np()[:3, 1]) @ e)
for hole, shape in ShapeSortingPieceSet().shapes().items():
    w = World(); b = Body(name=PrefixedName(name=str(hole)))
    shape.origin = HomogeneousTransformationMatrix3Dimensional(reference_frame=b)
    b.collision = ShapeCollection(shapes=[shape], reference_frame=b)
    with w.modify_world():
        w.add_kinematic_structure_entity(kinematic_structure_entity=b)
        p = ShapeSortingPiece(root=b, grasp_height=0.01); w.add_semantic_annotations(semantic_annotations=[p])
    for g in p.grasp_candidates(): print("DEMO montessori", hole, round(old_width(g), 5), round(g.width_along_closing_axis, 5), flush=True)
