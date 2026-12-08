"""Deterministic physical plausibility checks for Roblox-style Shorts scenes.

This module deliberately stays conservative: it flags clear contradictions and
missing placement cues, but does not rewrite a story or infer hidden intent.
"""
import re

_INTERIOR = re.compile(
    r"\b(room|bedroom|living room|kitchen|classroom|office|hospital|"
    r"shop|store|cafe|café|restaurant|library|museum|laboratory|"
    r"hallway|corridor|interior|indoors)\b",
    re.IGNORECASE,
)
_VEHICLE = re.compile(r"\b(car|vehicle|bus|truck|van|motorcycle)\b", re.IGNORECASE)
_DOOR = re.compile(r"\b(door|doorway|doorframe|door frame)\b", re.IGNORECASE)
_CLOCK = re.compile(r"\b(clock|wall clock|watch)\b", re.IGNORECASE)


def scene_physical_issues(scene, index):
    """Return only high-confidence staging defects for one scene."""
    if not isinstance(scene, dict):
        return [f"Scene {index}: scene data is not an object."]

    visual = str(scene.get("visual", "")).strip()
    action = str(scene.get("action", "")).strip()
    location = str(scene.get("location", "")).strip()
    props = scene.get("props", [])
    props_text = " ".join(str(item) for item in props) if isinstance(props, list) else ""
    context = " ".join((visual, action, location, props_text))
    issues = []

    is_interior = bool(_INTERIOR.search(location))
    vehicle_present = bool(_VEHICLE.search(props_text) or _VEHICLE.search(visual))
    explicit_exception = bool(re.search(
        r"\b(toy|miniature|model car|parking garage|garage|showroom|"
        r"drives? into|crashes? into|through the wall)\b",
        context, re.IGNORECASE,
    ))
    if is_interior and vehicle_present and not explicit_exception:
        issues.append(
            f"Scene {index}: vehicle is staged in an interior; move it outdoors "
            "or explicitly establish a garage, showroom, toy or miniature."
        )

    if _DOOR.search(context):
        anchored = bool(re.search(
            r"\b(doorframe|door frame|hinge|hinged|attached to the wall|"
            r"set into the wall|built into the wall|in the doorway|wall-mounted)\b",
            context, re.IGNORECASE,
        ))
        if not anchored:
            issues.append(
                f"Scene {index}: door has no wall/frame/hinge placement; "
                "anchor it in a real doorway instead of the middle of the room."
            )

    if _CLOCK.search(context):
        scaled_or_mounted = bool(re.search(
            r"\b(wall-mounted|mounted on the wall|small clock|compact clock|"
            r"table clock|desk clock|wristwatch)\b",
            context, re.IGNORECASE,
        ))
        oversized = bool(re.search(r"\b(giant|huge|oversized|massive) clock\b", context, re.IGNORECASE))
        if oversized or not scaled_or_mounted:
            issues.append(
                f"Scene {index}: clock scale or mounting is unclear; use a small "
                "wall-mounted clock, compact desk clock or wristwatch."
            )

    return issues
