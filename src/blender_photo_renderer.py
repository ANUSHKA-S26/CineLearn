"""Render a real photograph as a short cinematic Blender camera-move clip.

This is a 2.5D photo scene (a textured image plane with camera movement), not a
fully modelled 3D object. It is useful for real-world cutaways and establishing
shots while keeping the source photograph intact.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

BLENDER_SCRIPT = r'''import bpy
import math
import os
import sys

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(args) < 3:
    raise RuntimeError("Expected: image_path output_path duration")
image_path, output_path, duration_text = args[:3]
duration = max(2.0, float(duration_text))
fps = 24

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for datablocks in (bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.meshes):
    # Keep Blender's built-in datablocks safe; the scene is freshly cleared.
    pass

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT" if bpy.app.version >= (4, 2, 0) else "BLENDER_EEVEE"
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.fps = fps
scene.frame_start = 1
scene.frame_end = max(2, int(round(duration * fps)))
scene.render.image_settings.file_format = "PNG"
scene.render.film_transparent = False
scene.world.color = (0.008, 0.012, 0.02)

# Load the actual photograph and put it on a plane facing the camera.
img = bpy.data.images.load(os.path.abspath(image_path), check_existing=True)
img.pack()
aspect = img.size[0] / max(1.0, img.size[1])
frame_h = 4.5
frame_w = 8.0
if aspect >= frame_w / frame_h:
    plane_w, plane_h = frame_w, frame_w / aspect
else:
    plane_h, plane_w = frame_h, frame_h * aspect

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
photo = bpy.context.object
photo.name = "Actual_Photo_Plane"
photo.scale = (plane_w, plane_h, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

mat = bpy.data.materials.new("Photo_Emission_Material")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()
tex = nodes.new("ShaderNodeTexImage")
tex.image = img
emission = nodes.new("ShaderNodeEmission")
emission.inputs["Strength"].default_value = 1.0
output = nodes.new("ShaderNodeOutputMaterial")
links.new(tex.outputs["Color"], emission.inputs["Color"])
links.new(emission.outputs["Emission"], output.inputs["Surface"])
photo.data.materials.append(mat)

# Camera faces the XY image plane from positive Z.
cam_data = bpy.data.cameras.new("CineLearn_Camera")
cam = bpy.data.objects.new("CineLearn_Camera", cam_data)
scene.collection.objects.link(cam)
cam.location = (0, 0, 12)
cam.rotation_euler = (0, 0, 0)
cam_data.type = "ORTHO"
cam_data.ortho_scale = 8.0
scene.camera = cam

# Gentle Ken-Burns-style move. Keep the entire photo readable and avoid cuts.
last = scene.frame_end
cam.location.x = -0.12
cam.location.y = -0.04
cam_data.ortho_scale = 8.0
cam.keyframe_insert(data_path="location", frame=1)
cam_data.keyframe_insert(data_path="ortho_scale", frame=1)
cam.location.x = 0.12
cam.location.y = 0.04
cam_data.ortho_scale = 7.65
cam.keyframe_insert(data_path="location", frame=last)
cam_data.keyframe_insert(data_path="ortho_scale", frame=last)

# Smooth interpolation for natural camera movement.
for obj in (cam,):
    if obj.animation_data and obj.animation_data.action:
        for fcurve in obj.animation_data.action.fcurves:
            for key in fcurve.keyframe_points:
                key.interpolation = "BEZIER"
if cam_data.animation_data and cam_data.animation_data.action:
    for fcurve in cam_data.animation_data.action.fcurves:
        for key in fcurve.keyframe_points:
            key.interpolation = "BEZIER"

# Configure video output. Blender writes an H.264 MP4 directly.
scene.render.image_settings.file_format = "FFMPEG"
scene.render.ffmpeg.format = "MPEG4"
scene.render.ffmpeg.codec = "H264"
scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
scene.render.ffmpeg.ffmpeg_preset = "GOOD"
scene.render.filepath = os.path.abspath(output_path)
scene.render.use_file_extension = True
scene.render.film_transparent = False
scene.view_settings.view_transform = "Standard"
scene.frame_set(1)
bpy.ops.render.render(animation=True)
'''


def find_blender_executable(explicit: Optional[str] = None) -> Optional[str]:
    """Find Blender from an explicit path, PATH, or common Windows locations."""
    if explicit:
        candidate = Path(explicit).expanduser()
        if candidate.is_file():
            return str(candidate.resolve())
        raise FileNotFoundError(f"Blender executable not found: {explicit}")

    found = shutil.which("blender")
    if found:
        return found

    if __import__("os").name == "nt":
        candidates = [
            Path(r"C:\Program Files\Blender Foundation"),
            Path(r"C:\Program Files\Blender Foundation\Blender"),
        ]
        for root in candidates:
            if root.is_file() and root.name.lower().startswith("blender"):
                return str(root)
            if root.is_dir():
                matches = sorted(root.glob("Blender*/blender.exe"), reverse=True)
                if matches:
                    return str(matches[0])
    return None


def render_photo_scene(
    image_path: str | Path,
    output_path: str | Path,
    duration: float = 5.0,
    blender_exe: Optional[str] = None,
) -> str:
    """Render a camera-animated photograph clip using Blender."""
    executable = find_blender_executable(blender_exe)
    if not executable:
        raise FileNotFoundError(
            "Blender was not found. Install Blender or pass --blender-exe with the full blender.exe path."
        )

    image_path = Path(image_path).resolve()
    output_path = Path(output_path).resolve()
    if not image_path.is_file():
        raise FileNotFoundError(f"Image does not exist: {image_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="cinelearn_blender_") as temp_dir:
        script_path = Path(temp_dir) / "render_photo_scene.py"
        script_path.write_text(BLENDER_SCRIPT, encoding="utf-8")
        command = [
            executable,
            "--background",
            "--factory-startup",
            "--python",
            str(script_path),
            "--",
            str(image_path),
            str(output_path),
            str(float(duration)),
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=max(300, int(duration * 60)))
        if result.returncode != 0:
            raise RuntimeError(
                "Blender rendering failed.\n"
                + (result.stderr[-5000:] if result.stderr else result.stdout[-5000:])
            )

    # Blender may append the configured extension automatically.
    if not output_path.exists():
        alternative = output_path.with_suffix(output_path.suffix + ".mp4")
        if alternative.exists():
            alternative.replace(output_path)
    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError("Blender finished but did not create the expected MP4 file.")
    return str(output_path)
