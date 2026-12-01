"""CineLearn offline visual asset pipeline.

Reads the saved visual_plan.json produced by Gemini, downloads real photographs
from Wikimedia Commons, and optionally renders photo-based Blender clips.
This module makes NO Gemini/API calls. Re-running it reuses cached images.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

try:
    from blender_photo_renderer import render_photo_scene, find_blender_executable
except ImportError:  # supports `python -m src.visual_pipeline` as well
    from .blender_photo_renderer import render_photo_scene, find_blender_executable

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "CineLearnEducationalVideo/1.0 (educational project; asset attribution saved locally)"


def slugify(value: str, max_length: int = 70) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "_", str(value)).strip("_").lower()
    return (value[:max_length].strip("_") or "visual")


def stable_id(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:10]


def _commons_search(query: str, session: requests.Session) -> List[Dict[str, Any]]:
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}",
        "gsrnamespace": 6,
        "gsrlimit": 12,
        "prop": "imageinfo",
        "iiprop": "url|size|extmetadata",
        "iiurlwidth": 1800,
    }
    response = session.get(COMMONS_API, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()
    pages = list((data.get("query", {}).get("pages") or {}).values())
    # Prefer large photographic files and skip tiny icons/logos.
    pages.sort(key=lambda p: (p.get("imageinfo", [{}])[0].get("width", 0), p.get("imageinfo", [{}])[0].get("height", 0)), reverse=True)
    return pages


def download_real_image(query: str, output_dir: Path, session: Optional[requests.Session] = None) -> Dict[str, Any]:
    """Download one relevant Commons photograph and return attribution metadata."""
    query = str(query or "").strip()
    if not query:
        raise ValueError("Image search query is empty.")

    output_dir.mkdir(parents=True, exist_ok=True)
    cache_stem = f"{slugify(query)}_{stable_id(query)}"
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        cached = output_dir / f"{cache_stem}{ext}"
        metadata_path = cached.with_suffix(".json")
        if cached.is_file() and metadata_path.is_file():
            return json.loads(metadata_path.read_text(encoding="utf-8"))

    own_session = session is None
    session = session or requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    try:
        pages = _commons_search(query, session)
        for page in pages:
            info = (page.get("imageinfo") or [{}])[0]
            width, height = int(info.get("width", 0)), int(info.get("height", 0))
            source_url = info.get("url")
            if not source_url or width < 640 or height < 360:
                continue
            ext = Path(source_url.split("?")[0]).suffix.lower()
            if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
                continue
            image_response = session.get(source_url, timeout=45, stream=True)
            image_response.raise_for_status()
            content_type = image_response.headers.get("Content-Type", "").lower()
            if not content_type.startswith("image/"):
                continue
            data = image_response.content
            if len(data) < 10_000:
                continue
            output_path = output_dir / f"{cache_stem}{ext}"
            output_path.write_bytes(data)
            metadata = info.get("extmetadata") or {}
            result = {
                "query": query,
                "file_path": str(output_path.resolve()),
                "commons_file_title": page.get("title", ""),
                "source_page": info.get("descriptionurl", ""),
                "source_image_url": source_url,
                "width": width,
                "height": height,
                "artist": _meta_value(metadata, "Artist"),
                "license": _meta_value(metadata, "LicenseShortName"),
                "license_url": _meta_value(metadata, "LicenseUrl"),
                "credit": _meta_value(metadata, "Credit"),
                "attribution_required": True,
            }
            output_path.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            return result
        raise RuntimeError(f"No suitable Wikimedia Commons photograph found for: {query}")
    finally:
        if own_session:
            session.close()


def _meta_value(metadata: Dict[str, Any], key: str) -> str:
    value = metadata.get(key, {})
    if isinstance(value, dict):
        return re.sub(r"<[^>]+>", "", str(value.get("value", ""))).strip()
    return str(value or "").strip()


def _load_sections(plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    sections = plan.get("sections", [])
    if not isinstance(sections, list):
        raise ValueError("visual_plan.json must contain a 'sections' array.")
    normalized = []
    for section_index, section in enumerate(sections, start=1):
        visuals = section.get("visuals") or section.get("visual_plan") or []
        normalized.append({
            "section_id": section.get("section_id") or section.get("id") or f"section_{section_index}",
            "section_title": section.get("section_title") or section.get("title") or "",
            "visuals": visuals,
        })
    return normalized


def process_visual_plan(
    case_dir: str | Path,
    blender_exe: Optional[str] = None,
    blender_duration: float = 5.0,
    render_blender: bool = True,
) -> Dict[str, Any]:
    """Download images and render Blender photo clips for one saved case."""
    case_dir = Path(case_dir).resolve()
    plan_path = case_dir / "visual_plan.json"
    if not plan_path.is_file():
        raise FileNotFoundError(f"Could not find {plan_path}. Generate/save the storyboard visual plan first.")

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    sections = _load_sections(plan)
    images_dir = case_dir / "visual_assets" / "real_images"
    blender_dir = case_dir / "visual_assets" / "blender_clips"
    scripts_dir = case_dir / "visual_assets" / "blender_scripts"
    images_dir.mkdir(parents=True, exist_ok=True)
    blender_dir.mkdir(parents=True, exist_ok=True)
    scripts_dir.mkdir(parents=True, exist_ok=True)

    blender_path = find_blender_executable(blender_exe) if render_blender else None
    if render_blender and not blender_path:
        print("WARNING: Blender executable not found. Photographs will still download; Blender clips will be skipped.")

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    manifest: Dict[str, Any] = {
        "schema_version": 1,
        "case_dir": str(case_dir),
        "gemini_api_calls": 0,
        "sections": [],
        "notes": [
            "real_image entries are downloaded photographs with source/licence metadata.",
            "blender entries are photo-based 2.5D camera animations, not fully modelled 3D objects.",
            "manim entries remain with the existing Manim renderer.",
        ],
    }

    try:
        for section in sections:
            section_result = {
                "section_id": section["section_id"],
                "section_title": section["section_title"],
                "visuals": [],
            }
            for item_index, item in enumerate(section["visuals"], start=1):
                visual_type = str(item.get("visual_type", "manim")).lower().strip()
                record = {
                    "lecture_line_index": item.get("lecture_line_index", item_index),
                    "lecture_line": item.get("lecture_line", ""),
                    "visual_type": visual_type,
                    "visual_description": item.get("visual_description", ""),
                    "status": "skipped",
                }
                if visual_type == "manim":
                    record["status"] = "handled_by_existing_manim_pipeline"
                elif visual_type in {"real_image", "blender"}:
                    query = item.get("asset_search_query") or item.get("visual_description") or item.get("blender_scene_description") or item.get("lecture_line")
                    try:
                        image_info = download_real_image(query, images_dir, session=session)
                        record["image"] = image_info
                        record["status"] = "image_downloaded"
                        if visual_type == "blender":
                            if render_blender and blender_path:
                                output_name = f"{slugify(section['section_id'])}_line_{item_index:02d}.mp4"
                                clip_path = blender_dir / output_name
                                render_photo_scene(
                                    image_path=image_info["file_path"],
                                    output_path=clip_path,
                                    duration=blender_duration,
                                    blender_exe=blender_path,
                                )
                                record["blender_clip"] = str(clip_path.resolve())
                                record["status"] = "blender_clip_rendered"
                            else:
                                record["status"] = "image_downloaded_blender_not_rendered"
                    except Exception as exc:
                        record["status"] = "asset_failed"
                        record["error"] = str(exc)
                        print(f"WARNING: {section['section_id']} line {item_index}: {exc}")
                else:
                    record["status"] = "unknown_visual_type_fallback_to_manim"
                section_result["visuals"].append(record)
            manifest["sections"].append(section_result)
    finally:
        session.close()

    manifest_path = case_dir / "visual_assets_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nVisual asset processing complete. Manifest: {manifest_path}")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Download real photos and render Blender photo scenes from visual_plan.json")
    parser.add_argument("--case", required=True, help="Path to one generated CASES output folder")
    parser.add_argument("--blender-exe", default=None, help="Full path to blender.exe; optional if Blender is on PATH")
    parser.add_argument("--blender-duration", type=float, default=5.0, help="Duration in seconds for each Blender photo clip")
    parser.add_argument("--images-only", action="store_true", help="Download photographs but do not invoke Blender")
    args = parser.parse_args()
    try:
        process_visual_plan(
            case_dir=args.case,
            blender_exe=args.blender_exe,
            blender_duration=args.blender_duration,
            render_blender=not args.images_only,
        )
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
