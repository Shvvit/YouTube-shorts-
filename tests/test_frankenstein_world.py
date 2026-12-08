import unittest

from frankenstein.contracts import ContractError
from frankenstein.world import (
    ActorPlacement, Door, Opening, Room, WorldObject, WorldPlan, Zone, validate_world,
)


def room(**changes):
    values = {"id": "living-room", "width": 8, "depth": 6, "height": 3,
              "openings": (Opening("front-door", "north", 0, 1.1, 2.1),)}
    values.update(changes)
    return Room(**values)


class WorldValidationTests(unittest.TestCase):
    def test_valid_room_door_and_furniture(self):
        plan = WorldPlan(room(), doors=(Door("door", "front-door", 1, 2),),
                         objects=(WorldObject("sofa", "sofa", "furniture",
                                              (0, 0.45, 1), (2, 0.9, 1)),))
        validate_world(plan)

    def test_door_must_reference_wall_opening(self):
        with self.assertRaisesRegex(ContractError, "wall opening"):
            validate_world(WorldPlan(room(), doors=(Door("door", "missing", 1, 2),)))

    def test_door_must_fit_opening_width(self):
        with self.assertRaisesRegex(ContractError, "does not fit opening"):
            validate_world(WorldPlan(room(), doors=(Door("door", "front-door", 1.2, 2),)))

    def test_door_opening_must_start_at_floor(self):
        raised = room(openings=(Opening("window-like", "east", 0, 1, 2, 0.5),))
        with self.assertRaisesRegex(ContractError, "floor level"):
            validate_world(WorldPlan(raised, doors=(Door("door", "window-like", 0.8, 1.8),)))

    def test_opening_cannot_extend_beyond_wall(self):
        invalid = room(openings=(Opening("bad", "north", 3.8, 1, 2),))
        with self.assertRaisesRegex(ContractError, "extends beyond"):
            validate_world(WorldPlan(invalid))

    def test_vehicle_in_room_is_rejected(self):
        car = WorldObject("car", "car", "vehicle", (0, 0.8, 0), (2, 1.6, 4))
        with self.assertRaisesRegex(ContractError, "vehicle.*must be placed"):
            validate_world(WorldPlan(room(), objects=(car,)))

    def test_vehicle_in_driveway_is_allowed(self):
        driveway = Zone("driveway", "driveway", -2, 2, 4, 10)
        car = WorldObject("car", "car", "vehicle", (0, 0.8, 6), (2, 1.6, 4),
                          zone_id="driveway")
        validate_world(WorldPlan(room(), zones=(driveway,), objects=(car,)))

    def test_vehicle_must_fit_driveway(self):
        driveway = Zone("driveway", "driveway", -1, 1, 4, 8)
        car = WorldObject("car", "car", "vehicle", (0, 0.8, 6), (3, 1.6, 4),
                          zone_id="driveway")
        with self.assertRaisesRegex(ContractError, "does not fit its zone"):
            validate_world(WorldPlan(room(), zones=(driveway,), objects=(car,)))

    def test_clock_must_be_wall_mounted_and_small(self):
        clock = WorldObject("clock", "wall clock", "clock", (0, 2, -2.7),
                            (0.7, 0.7, 0.15), attached_wall="north")
        validate_world(WorldPlan(room(), objects=(clock,)))
        giant = WorldObject("giant-clock", "clock", "clock", (0, 2, -2.7),
                            (2, 2, 0.2), attached_wall="north")
        with self.assertRaisesRegex(ContractError, "believable"):
            validate_world(WorldPlan(room(), objects=(giant,)))

    def test_clock_without_wall_attachment_is_rejected(self):
        clock = WorldObject("clock", "clock", "clock", (0, 2, 0),
                            (0.5, 0.5, 0.1))
        with self.assertRaisesRegex(ContractError, "attached to a wall"):
            validate_world(WorldPlan(room(), objects=(clock,)))

    def test_object_must_fit_room(self):
        table = WorldObject("table", "table", "furniture", (3.8, 0.4, 0),
                            (1, 0.8, 1))
        with self.assertRaisesRegex(ContractError, "outside room bounds"):
            validate_world(WorldPlan(room(), objects=(table,)))

    def test_blocking_objects_cannot_overlap(self):
        a = WorldObject("table-a", "table", "furniture", (0, 0.4, 0),
                        (1.5, 0.8, 1.5))
        b = WorldObject("table-b", "table", "furniture", (0.2, 0.4, 0),
                        (1.5, 0.8, 1.5))
        with self.assertRaisesRegex(ContractError, "overlap"):
            validate_world(WorldPlan(room(), objects=(a, b)))

    def test_actor_cannot_be_placed_inside_furniture(self):
        sofa = WorldObject("sofa", "sofa", "furniture", (0, 0.45, 0),
                           (2, 0.9, 1))
        actor = ActorPlacement("hero", (0, 0, 0))
        with self.assertRaisesRegex(ContractError, "collides"):
            validate_world(WorldPlan(room(), objects=(sofa,), actors=(actor,)))

    def test_actor_must_stay_inside_room(self):
        actor = ActorPlacement("hero", (3.8, 0, 0), radius=0.5)
        with self.assertRaisesRegex(ContractError, "outside room bounds"):
            validate_world(WorldPlan(room(), actors=(actor,)))

    def test_invalid_non_finite_dimensions_are_rejected(self):
        bad = Room("bad", float("nan"), 6, 3)
        with self.assertRaisesRegex(ContractError, "finite number"):
            validate_world(WorldPlan(bad))


if __name__ == "__main__":
    unittest.main()
