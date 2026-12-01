"""Validation helpers for per-lecture-line CineLearn visual plans.

This module validates renderer-routing metadata produced by the storyboard model.
It is topic- and domain-independent and keeps legacy Manim fallback behaviour.
"""

from typing import Any, Dict, List

VALID_VISUAL_TYPES = {"manim", "blender", "real_image"}


def _as_text(value: Any) -> str:
    """Convert optional model output to clean text without exposing None."""
    if value is None:
        return ""
    return str(value).strip()


def normalize_visual_plan(section_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return exactly one normalized visual entry per lecture line.

    Entries are matched by their explicit 1-based lecture_line_index when present.
    Legacy list-only plans are matched by position. Missing or invalid entries
    safely fall back to Manim so older saved cases remain usable.
    """
    lecture_lines = section_data.get("lecture_lines") or []
    animations = section_data.get("animations") or []
    raw_plan = section_data.get("visual_plan") or []

    # Support either the current ordered list or a mapping keyed by line index.
    entries_by_index: Dict[int, Dict[str, Any]] = {}
    if isinstance(raw_plan, list):
        for position, entry in enumerate(raw_plan, start=1):
            if not isinstance(entry, dict):
                continue
            try:
                line_index = int(entry.get("lecture_line_index", position))
            except (TypeError, ValueError):
                line_index = position
            if line_index >= 1 and line_index not in entries_by_index:
                entries_by_index[line_index] = entry
    elif isinstance(raw_plan, dict):
        for key, entry in raw_plan.items():
            if not isinstance(entry, dict):
                continue
            try:
                line_index = int(entry.get("lecture_line_index", key))
            except (TypeError, ValueError):
                continue
            if line_index >= 1 and line_index not in entries_by_index:
                entries_by_index[line_index] = entry

    normalized: List[Dict[str, Any]] = []
    for index, lecture_line in enumerate(lecture_lines, start=1):
        raw = entries_by_index.get(index, {})
        visual_type = _as_text(raw.get("visual_type", "manim")).lower()
        if visual_type not in VALID_VISUAL_TYPES:
            visual_type = "manim"

        fallback_animation = animations[index - 1] if index - 1 < len(animations) else ""
        visual_description = (
            _as_text(raw.get("visual_description"))
            or _as_text(fallback_animation)
            or _as_text(lecture_line)
        )
        asset_query = _as_text(raw.get("asset_search_query"))
        blender_description = _as_text(raw.get("blender_scene_description"))
        reason = _as_text(raw.get("reason")) or (
            "Legacy or missing visual-plan entry; defaulted to Manim for compatibility."
        )

        if visual_type == "real_image" and not asset_query:
            asset_query = visual_description or _as_text(lecture_line)
        elif visual_type == "blender" and not blender_description:
            blender_description = visual_description

        if visual_type == "manim":
            asset_query = ""
            blender_description = ""
        elif visual_type == "real_image":
            blender_description = ""

        normalized.append({
            "lecture_line_index": index,
            "lecture_line": _as_text(lecture_line),
            "visual_type": visual_type,
            "visual_description": visual_description,
            "asset_search_query": asset_query,
            "blender_scene_description": blender_description,
            "reason": reason,
        })

    return normalized


def build_visual_plan_document(storyboard: Dict[str, Any]) -> Dict[str, Any]:
    """Build a stable visual_plan.json document for downstream renderers."""
    sections = []
    for section_index, section in enumerate(storyboard.get("sections", []), start=1):
        if not isinstance(section, dict):
            continue
        section_id = _as_text(section.get("id")) or f"section_{section_index}"
        sections.append({
            "section_id": section_id,
            "section_title": _as_text(section.get("title")),
            "visuals": normalize_visual_plan(section),
        })
    return {
        "schema_version": 1,
        "visual_types": sorted(VALID_VISUAL_TYPES),
        "sections": sections,
    }
