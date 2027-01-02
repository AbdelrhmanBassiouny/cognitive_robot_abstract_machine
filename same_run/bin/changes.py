"""Changes in memory, to test a cause. Each is one function."""
import random, uuid
def same_ids_before_import():
    numbers = random.Random(0)
    uuid.uuid4 = lambda: uuid.UUID(int=numbers.getrandbits(128), version=4)
def same_ids(): "Every start gives the bodies the same ids."
def sorted_checks():
    "The checks are put in the order of the bodies' names, and each check has its bodies in that order."
    from semantic_digital_twin.collision_checking import collision_matrix, pybullet_collision_detector as p
    name = lambda b: (str(b.name), b.id)
    def sort_bodies(self):
        if name(self.body_a) > name(self.body_b): self.body_a, self.body_b = self.body_b, self.body_a
    collision_matrix.CollisionCheck.sort_bodies = sort_bodies
    from itertools import product
    def query(self, *, collision_matrix):
        checks = sorted(collision_matrix.collision_checks, key=lambda c: (name(c.body_a), name(c.body_b)))
        return {pair: c.distance for c in checks for pair in product(*(self.body_to_bullet_objects[b] for b in c.bodies()))}
    p.BulletCollisionDetector.collision_matrix_to_bullet_query = query
def sorted_regions():
    "RoboCasa's counter tops are put in the order of where they are, so a seed always gives the same food and place."
    from robocasa.models.fixtures.counter import Counter
    regions = Counter.get_reset_regions
    Counter.get_reset_regions = lambda self, *a, **k: dict(sorted(regions(self, *a, **k).items(), key=lambda r: [*map(float, r[1]["offset"]), *map(float, r[1]["size"])]))
