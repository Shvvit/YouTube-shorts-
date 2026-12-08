"""Deterministic world geometry and placement constraints for Shorts scenes.

Coordinate convention: x = left/right, y = up, z = depth. Room floors sit at y=0.
Room dimensions and object dimensions use consistent scene units (meter-like).
This module is pure Python and is not connected to the production renderer.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable

from .contracts import ContractError


_WALLS = {"north", "south", "east", "west"}
_VEHICLE_ZONES = {"road", "driveway", "parking", "garage"}
_VALID_ZONES = _VEHICLE_ZONES | {"room", "outdoor"}
_EPSILON = 1e-6


def _number(value: object, field: str, *, minimum: float = 0.0,
            maximum: float = 1000.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ContractError(f"{field} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise ContractError(f"{field} must be a finite number")
    if not minimum <= result <= maximum:
        raise ContractError(f"{field} must be between {minimum} and {maximum}")
    return result


def _id(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 64:
        raise ContractError(f"{field} must be a non-empty ID")
    return value.strip()


def _vec3(value: object, field: str, *, positive: bool = False) -> tuple[float, float, float]:
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ContractError(f"{field} must contain exactly [x, y, z]")
    low = _EPSILON if positive else -10000.0
    return tuple(_number(v, field, minimum=low, maximum=10000.0) for v in value)


@dataclass(frozen=True)
class Opening:
    id: str
    wall: str
    offset: float
    width: float
    height: float
    sill: float = 0.0


@dataclass(frozen=True)
class Room:
    id: str
    width: float
    depth: float
    height: float
    openings: tuple[Opening, ...] = ()


@dataclass(frozen=True)
class Door:
    id: str
    opening_id: str
    width: float
    height: float


@dataclass(frozen=True)
class Zone:
    id: str
    kind: str
    min_x: float
    max_x: float
    min_z: float
    max_z: float


@dataclass(frozen=True)
class WorldObject:
    id: str
    kind: str
    category: str
    position: tuple[float, float, float]
    size: tuple[float, float, float]
    zone_id: str = "room"
    attached_wall: str | None = None
    blocks_movement: bool = True


@dataclass(frozen=True)
class ActorPlacement:
    actor_id: str
    position: tuple[float, float, float]
    radius: float = 0.35


@dataclass(frozen=True)
class WorldPlan:
    room: Room
    zones: tuple[Zone, ...] = ()
    doors: tuple[Door, ...] = ()
    objects: tuple[WorldObject, ...] = ()
    actors: tuple[ActorPlacement, ...] = ()


def _validate_room(room: Room) -> None:
    _id(room.id, "room.id")
    width = _number(room.width, "room.width", minimum=1.0, maximum=100.0)
    depth = _number(room.depth, "room.depth", minimum=1.0, maximum=100.0)
    height = _number(room.height, "room.height", minimum=2.0, maximum=30.0)
    seen: set[str] = set()
    for opening in room.openings:
        _id(opening.id, "opening.id")
        if opening.id in seen:
            raise ContractError(f"duplicate opening ID {opening.id!r}")
        seen.add(opening.id)
        if opening.wall not in _WALLS:
            raise ContractError(f"opening {opening.id!r} has invalid wall")
        offset = _number(opening.offset, "opening.offset", minimum=-100.0, maximum=100.0)
        ow = _number(opening.width, "opening.width", minimum=0.2, maximum=20.0)
        oh = _number(opening.height, "opening.height", minimum=0.2, maximum=20.0)
        sill = _number(opening.sill, "opening.sill", minimum=0.0, maximum=height)
        span = width if opening.wall in {"north", "south"} else depth
        if abs(offset) + ow / 2 > span / 2 + _EPSILON:
            raise ContractError(f"opening {opening.id!r} extends beyond its wall")
        if sill + oh > height + _EPSILON:
            raise ContractError(f"opening {opening.id!r} exceeds room height")


def _inside_room(position: tuple[float, float, float],
                 size: tuple[float, float, float], room: Room) -> bool:
    x, y, z = position
    sx, sy, sz = size
    return (x - sx / 2 >= -room.width / 2 - _EPSILON
            and x + sx / 2 <= room.width / 2 + _EPSILON
            and z - sz / 2 >= -room.depth / 2 - _EPSILON
            and z + sz / 2 <= room.depth / 2 + _EPSILON
            and y - sy / 2 >= -_EPSILON
            and y + sy / 2 <= room.height + _EPSILON)


def _inside_zone(position: tuple[float, float, float],
                 size: tuple[float, float, float], zone: Zone) -> bool:
    x, _, z = position
    sx, _, sz = size
    return (x - sx / 2 >= zone.min_x - _EPSILON
            and x + sx / 2 <= zone.max_x + _EPSILON
            and z - sz / 2 >= zone.min_z - _EPSILON
            and z + sz / 2 <= zone.max_z + _EPSILON)


def _overlap_2d(a: WorldObject, b: WorldObject) -> bool:
    ax, _, az = a.position
    bx, _, bz = b.position
    aw, _, ad = a.size
    bw, _, bd = b.size
    return (abs(ax - bx) < (aw + bw) / 2 - _EPSILON
            and abs(az - bz) < (ad + bd) / 2 - _EPSILON)


def validate_world(plan: WorldPlan) -> None:
    """Validate room, openings, doors, semantic zones, props and actor clearance."""
    _validate_room(plan.room)
    zone_ids: set[str] = set()
    zones: dict[str, Zone] = {}
    for zone in plan.zones:
        _id(zone.id, "zone.id")
        if zone.id in zone_ids:
            raise ContractError(f"duplicate zone ID {zone.id!r}")
        if zone.kind not in _VALID_ZONES:
            raise ContractError(f"unsupported zone kind {zone.kind!r}")
        min_x = _number(zone.min_x, "zone.min_x", minimum=-10000.0, maximum=10000.0)
        max_x = _number(zone.max_x, "zone.max_x", minimum=-10000.0, maximum=10000.0)
        min_z = _number(zone.min_z, "zone.min_z", minimum=-10000.0, maximum=10000.0)
        max_z = _number(zone.max_z, "zone.max_z", minimum=-10000.0, maximum=10000.0)
        if min_x >= max_x or min_z >= max_z:
            raise ContractError(f"zone {zone.id!r} has invalid bounds")
        zone_ids.add(zone.id)
        zones[zone.id] = zone

    opening_by_id = {opening.id: opening for opening in plan.room.openings}
    door_ids: set[str] = set()
    for door in plan.doors:
        _id(door.id, "door.id")
        if door.id in door_ids:
            raise ContractError(f"duplicate door ID {door.id!r}")
        door_ids.add(door.id)
        opening = opening_by_id.get(door.opening_id)
        if opening is None:
            raise ContractError(f"door {door.id!r} must reference a room wall opening")
        dw = _number(door.width, "door.width", minimum=0.2, maximum=10.0)
        dh = _number(door.height, "door.height", minimum=0.2, maximum=20.0)
        if dw > opening.width + _EPSILON or dh > opening.height + _EPSILON:
            raise ContractError(f"door {door.id!r} does not fit opening {opening.id!r}")
        if opening.sill > _EPSILON:
            raise ContractError(f"door {door.id!r} opening must start at floor level")

    object_ids: set[str] = set()
    objects: list[WorldObject] = []
    for obj in plan.objects:
        _id(obj.id, "object.id")
        if obj.id in object_ids:
            raise ContractError(f"duplicate object ID {obj.id!r}")
        object_ids.add(obj.id)
        _id(obj.kind, "object.kind")
        if obj.category not in {"vehicle", "clock", "furniture", "prop", "fixture"}:
            raise ContractError(f"unsupported object category {obj.category!r}")
        position = _vec3(obj.position, f"object {obj.id} position")
        size = _vec3(obj.size, f"object {obj.id} size", positive=True)
        if obj.category == "vehicle":
            zone = zones.get(obj.zone_id)
            if zone is None or zone.kind not in _VEHICLE_ZONES:
                raise ContractError(f"vehicle {obj.id!r} must be placed in a road, driveway, parking or garage zone")
            if not _inside_zone(position, size, zone):
                raise ContractError(f"vehicle {obj.id!r} does not fit its zone")
        elif obj.zone_id == "room":
            if not _inside_room(position, size, plan.room):
                raise ContractError(f"object {obj.id!r} is outside room bounds")
        elif obj.zone_id not in zones or not _inside_zone(position, size, zones[obj.zone_id]):
            raise ContractError(f"object {obj.id!r} does not fit zone {obj.zone_id!r}")

        if obj.category == "clock":
            if obj.attached_wall not in _WALLS:
                raise ContractError(f"clock {obj.id!r} must be attached to a wall")
            if size[0] > 0.9 or size[1] > 0.9 or size[2] > 0.25:
                raise ContractError(f"clock {obj.id!r} exceeds believable wall-clock dimensions")
            if position[1] < 1.2:
                raise ContractError(f"clock {obj.id!r} is mounted too low")
        elif obj.attached_wall is not None and obj.attached_wall not in _WALLS:
            raise ContractError(f"object {obj.id!r} has invalid wall attachment")
        objects.append(obj)

    for index, first in enumerate(objects):
        if not first.blocks_movement:
            continue
        for second in objects[index + 1:]:
            if (second.blocks_movement and first.zone_id == second.zone_id
                    and _overlap_2d(first, second)):
                raise ContractError(f"objects {first.id!r} and {second.id!r} overlap")

    actor_ids: set[str] = set()
    for actor in plan.actors:
        _id(actor.actor_id, "actor.id")
        if actor.actor_id in actor_ids:
            raise ContractError(f"duplicate actor placement {actor.actor_id!r}")
        actor_ids.add(actor.actor_id)
        position = _vec3(actor.position, f"actor {actor.actor_id} position")
        radius = _number(actor.radius, "actor.radius", minimum=0.05, maximum=2.0)
        footprint = (radius * 2, 1.8, radius * 2)
        x, y, z = position
        if (x - radius < -plan.room.width / 2 - _EPSILON
                or x + radius > plan.room.width / 2 + _EPSILON
                or z - radius < -plan.room.depth / 2 - _EPSILON
                or z + radius > plan.room.depth / 2 + _EPSILON
                or y < -_EPSILON or y + footprint[1] > plan.room.height + _EPSILON):
            raise ContractError(f"actor {actor.actor_id!r} is outside room bounds")
        for obj in objects:
            if obj.blocks_movement and obj.zone_id == "room":
                ox, oy, oz = obj.position
                sx, sy, sz = obj.size
                if (abs(position[0] - ox) < radius + sx / 2 - _EPSILON
                        and abs(position[2] - oz) < radius + sz / 2 - _EPSILON
                        and position[1] < oy + sy / 2 - _EPSILON
                        and position[1] + 1.8 > oy - sy / 2 + _EPSILON):
                    raise ContractError(f"actor {actor.actor_id!r} collides with object {obj.id!r}")
