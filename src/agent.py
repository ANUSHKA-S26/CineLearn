import re
import argparse
import json
import time
import random
import subprocess
from typing import List, Dict, Any, Optional, Tuple, Callable
from dataclasses import dataclass
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed, ThreadPoolExecutor
from urllib import response
import sys
from pathlib import Path

# Add the CineLearn project root to Python's module search path
PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from gpt_request import *
from prompts import *
from utils import *
from scope_refine import *
from external_assets import process_storyboard_with_assets
from visual_planner import normalize_visual_plan, build_visual_plan_document
from pathlib import Path

from tts import text_to_speech
from alignment import synchronize_audio
import os
import hashlib

PROJECT_ROOT = Path(__file__).resolve().parent.parent

@dataclass
class Section:
    id: str
    title: str
    lecture_lines: List[str]
    animations: List[str]
    visual_plan: Optional[List[Dict[str, Any]]] = None
    personalization: Optional[Dict[str, Any]] = None


@dataclass
class TeachingOutline:
    topic: str
    target_audience: str
    sections: List[Dict[str, Any]]


@dataclass
class VideoFeedback:
    section_id: str
    video_path: str
    has_issues: bool
    suggested_improvements: List[str]
    raw_response: Optional[str] = None


@dataclass
class RunConfig:
    api: Callable = None
    duration: int = 5
    use_feedback: bool = True
    use_assets: bool = True
    feedback_rounds: int = 2
    iconfinder_api_key: str = ""
    max_code_token_length: int = 10000
    max_fix_bug_tries: int = 2
    max_regenerate_tries: int = 2
    max_feedback_gen_code_tries: int = 3
    max_mllm_fix_bugs_tries: int = 3

    # Learner personalization
    learner_level: str = "intermediate"
    learner_skills: str = ""
    learner_interests: str = ""
    planning_only: bool = False


class TeachingVideoAgent:
    def __init__(
        self,
        idx,
        knowledge_point,
        folder="videos",
        cfg: Optional[RunConfig] = None,
    ):
        """1. Global parameter"""
        self.learning_topic = knowledge_point
        self.idx = idx
        self.cfg = cfg

        self.use_feedback = cfg.use_feedback
        self.use_assets = cfg.use_assets
        self.API = cfg.api
        self.feedback_rounds = cfg.feedback_rounds
        self.iconfinder_api_key = cfg.iconfinder_api_key
        self.max_code_token_length = cfg.max_code_token_length
        self.max_fix_bug_tries = cfg.max_fix_bug_tries
        # Learner personalization settings
        self.learner_profile = {
            "level": cfg.learner_level,
            "skills": [item.strip() for item in cfg.learner_skills.split(",") if item.strip()],
            "interests": [item.strip() for item in cfg.learner_interests.split(",") if item.strip()],
        }
        self.max_regenerate_tries = cfg.max_regenerate_tries
        self.max_feedback_gen_code_tries = cfg.max_feedback_gen_code_tries
        self.max_mllm_fix_bugs_tries = cfg.max_mllm_fix_bugs_tries

        """2. Path for output"""
        self.folder = folder
        base_output_dir = get_output_dir(idx=idx, knowledge_point=self.learning_topic, base_dir=folder)

        # Keep generated content isolated by learner profile. This prevents an outline or
        # storyboard created for one interest profile from being reused for another.
        # The original topic folder is left untouched, so existing videos are preserved.
        profile_payload = json.dumps(
            self.learner_profile, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        profile_hash = hashlib.sha256(profile_payload.encode("utf-8")).hexdigest()[:10]
        has_personalization = bool(
            self.learner_profile.get("skills")
            or self.learner_profile.get("interests")
            or self.learner_profile.get("level") != "intermediate"
        )
        self.profile_hash = profile_hash
        self.output_dir = (
            base_output_dir.parent / f"{base_output_dir.name}__profile_{profile_hash}"
            if has_personalization else base_output_dir
        )
        self.output_dir.mkdir(parents=True, exist_ok=True)

        profile_manifest = self.output_dir / "learner_profile.json"
        if not profile_manifest.exists():
            with open(profile_manifest, "w", encoding="utf-8") as f:
                json.dump(self.learner_profile, f, ensure_ascii=False, indent=2)

        self.assets_dir = PROJECT_ROOT / "assets" / "icon"
        self.assets_dir.mkdir(exist_ok=True)

        """3. ScopeRefine & Anchor Visual"""
        self.scope_refine_fixer = ScopeRefineFixer(self.API, self.max_code_token_length)
        self.extractor = GridPositionExtractor()

        """4. External Database"""
        knowledge_ref_mapping_path = PROJECT_ROOT / "json_files" / "long_video_ref_mapping.json"
        with open(knowledge_ref_mapping_path) as f:
            self.KNOWLEDGE2PATH = json.load(f)
        self.knowledge_ref_img_folder = (
            PROJECT_ROOT / "assets" / "reference"
        )
        self.GRID_IMG_PATH = self.knowledge_ref_img_folder / "GRID.png"

        """5. Data structure"""
        self.outline = None
        self.enhanced_storyboard = None
        self.sections = []
        self.section_codes = {}
        self.section_videos = {}
        self.video_feedbacks = {}

        """6. For Efficiency"""
        self.token_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        self.api_call_count = 0
        self.api_call_breakdown = {
            "text_api_calls": 0,
            "video_api_calls": 0,
            "outline_calls": 0,
            "storyboard_calls": 0,
            "code_generation_calls": 0,
            "code_fix_calls": 0,
            "mllm_calls": 0,
            "feedback_calls": 0,
            "other_calls": 0,
            "asset_calls": 0,
        }
    def _request_api_and_track_tokens(
    self,
    prompt,
    max_tokens=10000,
    call_type="other"
):
        """Make API request and track both tokens and API-call count."""

        self.api_call_count += 1
        self.api_call_breakdown["text_api_calls"] += 1

        if call_type in self.api_call_breakdown:
            self.api_call_breakdown[call_type] += 1
        else:
            self.api_call_breakdown["other_calls"] += 1

        print(
            f"🤖 API CALL #{self.api_call_count} "
            f"[{call_type}]"
        )

        request_started = time.monotonic()
        try:
            response, usage = self.API(prompt, max_tokens=max_tokens)
        except Exception as exc:
            elapsed = time.monotonic() - request_started
            print(f"❌ API request failed [{call_type}] after {elapsed:.1f}s: {type(exc).__name__}: {exc}")
            raise
        elapsed = time.monotonic() - request_started
        print(f"✅ API response received [{call_type}] in {elapsed:.1f}s")

        if usage:
            self.token_usage["prompt_tokens"] += usage.get("prompt_tokens", 0)
            self.token_usage["completion_tokens"] += usage.get("completion_tokens", 0)
            self.token_usage["total_tokens"] += usage.get("total_tokens", 0)

        return response
    def _request_asset_api_and_track_tokens(self, prompt, max_tokens=10000):
        response = self._request_api_and_track_tokens(
            prompt,
            max_tokens=max_tokens,
            call_type="asset_calls"
        )
        return (response, None)
    def _request_video_api_and_track_tokens(
    self,
    prompt,
    video_path,
    call_type="mllm_calls"
):
        """Make video/MLLM API request and track it."""

        self.api_call_count += 1
        self.api_call_breakdown["video_api_calls"] += 1

        if call_type in self.api_call_breakdown:
            self.api_call_breakdown[call_type] += 1

        print(
            f"🤖 VIDEO/MLLM API CALL #{self.api_call_count} "
            f"[{call_type}]"
        )

        response, usage = request_gemini_video_img(
            prompt=prompt,
            video_path=video_path,
            image_path=self.GRID_IMG_PATH
        )

        if usage:
            self.token_usage["prompt_tokens"] += usage.get("prompt_tokens", 0)
            self.token_usage["completion_tokens"] += usage.get("completion_tokens", 0)
            self.token_usage["total_tokens"] += usage.get("total_tokens", 0)

        return response 

    def _get_media_duration(self, path):
        result = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )

        return float(result.stdout.strip())

    def get_serializable_state(self):
        """返回可以序列化保存的Agent状态"""
        return {"idx": self.idx, "knowledge_point": self.learning_topic, "folder": self.folder, "cfg": self.cfg}

    def generate_outline(self) -> TeachingOutline:
        outline_file = self.output_dir / "outline.json"

        if outline_file.exists():
            print("📂 ...")
            with open(outline_file, "r", encoding="utf-8") as f:
                outline_data = json.load(f)
        else:
            """Step 1: Generate teaching outline from topic"""
            refer_img_path = (
                self.knowledge_ref_img_folder / img_name
                if (img_name := self.KNOWLEDGE2PATH.get(self.learning_topic)) is not None
                else None
            )
            prompt1 = get_prompt1_outline(
    knowledge_point=self.learning_topic,
    duration=self.cfg.duration,
    reference_image_path=refer_img_path,
    learner_profile=self.learner_profile
)
            print(f"📝 Generating Outline...")

            for attempt in range(1, self.max_regenerate_tries + 1):
                api_func = self._request_api_and_track_tokens if refer_img_path else self._request_api_and_track_tokens
                response = self._request_api_and_track_tokens(prompt1,max_tokens=self.max_code_token_length,call_type="outline_calls")
                if response is None:
                    print(f"⚠️ Attempt {attempt} failed, retrying...")
                    if attempt == self.max_regenerate_tries:
                        raise ValueError("API requests failed multiple times")
                    continue
                try:
                    content = response.candidates[0].content.parts[0].text
                except Exception:
                    try:
                        content = response.choices[0].message.content
                    except Exception:
                        content = str(response)
                content = extract_json_from_markdown(content)
                try:
                    outline_data = json.loads(content)
                    with open(self.output_dir / "outline.json", "w", encoding="utf-8") as f:
                        json.dump(outline_data, f, ensure_ascii=False, indent=2)
                    break
                except json.JSONDecodeError:
                    print(f"⚠️ Outline format invalid on attempt {attempt}, retrying...")
                    if attempt == self.max_regenerate_tries:
                        raise ValueError("Outline format invalid multiple times, check prompt or API response")

        self.outline = TeachingOutline(
            topic=outline_data["topic"],
            target_audience=outline_data["target_audience"],
            sections=outline_data["sections"],
        )
        print(f"== Outline generated: {self.outline.topic}")
        return self.outline

    def generate_storyboard(self) -> List[Section]:
        """Step 2: Generate teaching storyboard from outline (optionally with asset enhancement)"""
        if not self.outline:
            raise ValueError("Outline not generated, please generate outline first")

        storyboard_file = self.output_dir / "storyboard.json"
        enhanced_storyboard_file = self.output_dir / "storyboard_with_assets.json"

        if enhanced_storyboard_file.exists():
            print("📂 Found enhanced storyboard, loading...")
            with open(enhanced_storyboard_file, "r", encoding="utf-8") as f:
                self.enhanced_storyboard = json.load(f)
        elif storyboard_file.exists():
            print("📂 Found storyboard, loading...")
            with open(storyboard_file, "r", encoding="utf-8") as f:
                storyboard_data = json.load(f)
            if self.use_assets:
                self.enhanced_storyboard = self._enhance_storyboard_with_assets(storyboard_data)
            else:
                self.enhanced_storyboard = storyboard_data
        else:
            print("🎬 Generating storyboard...")
            refer_img_path = (
                self.knowledge_ref_img_folder / img_name
                if (img_name := self.KNOWLEDGE2PATH.get(self.learning_topic)) is not None
                else None
            )

            prompt2 = get_prompt2_storyboard(
                outline=json.dumps(
                    self.outline.__dict__,
                    ensure_ascii=False,
                    indent=2
                ),
                reference_image_path=refer_img_path,
                learner_profile=self.learner_profile
            )

            for attempt in range(1, self.max_regenerate_tries + 1):
                api_func = self._request_api_and_track_tokens
                response = api_func(prompt2,max_tokens=self.max_code_token_length,call_type="storyboard_calls")
                if response is None:
                    print(f"⚠️ Outline format invalid on attempt {attempt}, retrying...")
                    if attempt == self.max_regenerate_tries:
                        raise ValueError("API requests failed multiple times")
                    continue

                try:
                    content = response.candidates[0].content.parts[0].text
                except Exception:
                    try:
                        content = response.choices[0].message.content
                    except Exception:
                        content = str(response)

                try:
                    json_str = extract_json_from_markdown(content)
                    storyboard_data = json.loads(json_str)

                    # Save original storyboard
                    with open(storyboard_file, "w", encoding="utf-8") as f:
                        json.dump(storyboard_data, f, ensure_ascii=False, indent=2)

                    # Enhance storyboard (add assets)
                    if self.use_assets:
                        self.enhanced_storyboard = self._enhance_storyboard_with_assets(storyboard_data)
                    else:
                        self.enhanced_storyboard = storyboard_data
                    break

                except json.JSONDecodeError:
                    print(f"⚠️ Storyboard format invalid on attempt {attempt}, retrying...")
                    if attempt == self.max_regenerate_tries:
                        raise ValueError("Storyboard format invalid multiple times, check prompt or API response")

        # Normalize visual routing metadata while preserving the existing
        # animations list, so the current Manim pipeline remains backward compatible.
        self.sections = []
        for section_data in self.enhanced_storyboard["sections"]:
            visual_plan = normalize_visual_plan(section_data)
            section = Section(
                id=section_data["id"],
                title=section_data["title"],
                lecture_lines=section_data.get("lecture_lines", []),
                animations=section_data["animations"],
                visual_plan=visual_plan,
                personalization=section_data.get("personalization", {}),
            )
            self.sections.append(section)

        visual_plan_file = self.output_dir / "visual_plan.json"
        with open(visual_plan_file, "w", encoding="utf-8") as f:
            json.dump(build_visual_plan_document(self.enhanced_storyboard), f, ensure_ascii=False, indent=2)
        print(f"🧭 Visual plan saved: {visual_plan_file}")
        counts = {"manim": 0, "blender": 0, "real_image": 0}
        for section in self.sections:
            for item in section.visual_plan or []:
                counts[item["visual_type"]] += 1
        print("🧭 Visual plan summary: " + ", ".join(f"{name}={count}" for name, count in counts.items()))

        print(f"== Storyboard processed, {len(self.sections)} sections generated")
        return self.sections

    def _enhance_storyboard_with_assets(self, storyboard_data: dict) -> dict:
        """Enhance storyboard: smart analysis and download assets"""
        print("🤖 Enhancing storyboard: smart analysis and download assets...")

        try:
            enhanced_storyboard = process_storyboard_with_assets(
                storyboard=storyboard_data,
                api_function=self._request_asset_api_and_track_tokens,
                assets_dir=str(self.assets_dir),
                iconfinder_api_key=self.iconfinder_api_key,
            )
            enhanced_storyboard_file = self.output_dir / "storyboard_with_assets.json"
            with open(enhanced_storyboard_file, "w", encoding="utf-8") as f:
                json.dump(enhanced_storyboard, f, ensure_ascii=False, indent=2)
            print("✅ Storyboard enhanced with assets")
            return enhanced_storyboard

        except Exception as e:
            print(f"⚠️ Asset download failed, using original storyboard: {e}")
            return storyboard_data

    def generate_section_code(self, section: Section, attempt: int = 1, feedback_improvements=None) -> str:
        """Generate Manim code for a single section"""
        code_file = self.output_dir / f"{section.id}.py"

        if attempt == 1 and code_file.exists() and not feedback_improvements:
            print(f"📂 Found existing code for {section.id}, reading...")
            with open(code_file, "r", encoding="utf-8") as f:
                code = f.read()
                self.section_codes[section.id] = code
                return code
        # print(f"💻 Generating Manim code for {section.id} (attempt {attempt}/{self.max_regenerate_tries})...")
        regenerate_note = ""
        if attempt > 1:
            regenerate_note = get_regenerate_note(attempt, MAX_REGENERATE_TRIES=self.max_regenerate_tries)

        # Add MLLM feedback and improvement suggestions
        if feedback_improvements:
            current_code = self.section_codes.get(section.id, "")
            try:
                modifier = GridCodeModifier(current_code)
                modified_code = modifier.parse_feedback_and_modify(feedback_improvements)
                with open(code_file, "w", encoding="utf-8") as f:
                    f.write(modified_code)

                self.section_codes[section.id] = modified_code
                return modified_code
            except Exception as e:
                print(f"⚠️ GridCodeModifier failed, falling back to original code: {e}")
                code_gen_prompt = get_feedback_improve_code(
                    feedback=get_feedback_list_prefix(feedback_improvements), code=current_code
                )

        else:
            code_gen_prompt = get_prompt3_code(
                regenerate_note=regenerate_note,
                section=section,
                base_class=base_class,
                learner_profile=self.learner_profile,
            )
        response = self._request_api_and_track_tokens(code_gen_prompt, max_tokens=self.max_code_token_length, call_type="code_generation_calls")
        if response is None:
            print(f"❌ Failed to generate code for {section.id} via API call.")
            return ""

        try:
            code = response.candidates[0].content.parts[0].text
        except Exception:
            try:
                code = response.choices[0].message.content
            except Exception:
                code = str(response)
        if "```python" in code:
            code = code.split("```python")[1].split("```")[0].strip()
        elif "```" in code:
            code = code.split("```")[1].strip()

        # Replace base class
        code = replace_base_class(code, base_class)

        with open(code_file, "w", encoding="utf-8") as f:
            f.write(code)

        self.section_codes[section.id] = code
        return code

    def debug_and_fix_code(self, section_id: str, max_fix_attempts: int = 3) -> bool:
        """Enhanced debug and fix code method"""
        if section_id not in self.section_codes:
            return False

        for fix_attempt in range(max_fix_attempts):
            print(f"🔧 {self.learning_topic} Debugging {section_id} (attempt {fix_attempt + 1}/{max_fix_attempts})")

            try:
                scene_name = f"{section_id.title().replace('_', '')}Scene"
                code_file = f"{section_id}.py"
                cmd = [sys.executable, "-m", "manim", "-ql", str(code_file), scene_name]

                result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.output_dir, timeout=int(os.getenv("CINELEARN_MANIM_TIMEOUT", "180")))

                if result.returncode == 0:
                    video_patterns = [
                        self.output_dir / "media" / "videos" / f"{code_file.replace('.py', '')}" / "480p15" / f"{scene_name}.mp4",
                        self.output_dir / "media" / "videos" / "480p15" / f"{scene_name}.mp4",
                    ]

                    for video_path in video_patterns:
                        if video_path.exists():
                            self.section_videos[section_id] = str(video_path)
                            print(f"✅ {self.learning_topic} {section_id} finished")
                            return True

                current_code = self.section_codes[section_id]
                fixed_code = self.scope_refine_fixer.fix_code_smart(section_id, current_code, result.stderr, self.output_dir)

                if fixed_code:
                    self.section_codes[section_id] = fixed_code
                    with open(self.output_dir / code_file, "w", encoding="utf-8") as f:
                        f.write(fixed_code)
                else:
                    break

            except subprocess.TimeoutExpired:
                limit = os.getenv("CINELEARN_MANIM_TIMEOUT", "180")
                print(f"❌ {self.learning_topic} {section_id} exceeded the {limit}s Manim limit; stopping repair attempts for this render pass.")
                break
            except Exception as e:
                print(f"❌ {self.learning_topic} {section_id} failed with exception: {e}")
                break

        return False

    def get_mllm_feedback(self, section: Section, video_path: str, round_number: int = 1) -> VideoFeedback:
        print(f"🤖 {self.learning_topic} Using MLLM to analyze video ({round_number}/{self.feedback_rounds}): {section.id}")

        current_code = self.section_codes[section.id]
        positions = self.extractor.extract_grid_positions(current_code)
        position_table = self.extractor.generate_position_table(positions)
        analysis_prompt = get_prompt4_layout_feedback(section=section, position_table=position_table)

        def _parse_layout(feedback_content):
            has_layout_issues, suggested_improvements = False, []
            try:
                data = json.loads(feedback_content)
                lay = data.get("layout", {})
                has_layout_issues = bool(lay.get("has_issues", False))
                for it in lay.get("improvements", []) or []:
                    if isinstance(it, dict):
                        prob = str(it.get("problem", "")).strip()
                        sol = str(it.get("solution", "")).strip()
                        if prob or sol:
                            suggested_improvements.append(f"[LAYOUT] Problem: {prob}; Solution: {sol}")

            except json.JSONDecodeError:
                print(f"⚠️ {self.learning_topic} JSON parse failed, fallback to keyword analysis")

                for m in re.finditer(
                    r"Problem:\s*(.*?);\s*Solution:\s*(.*?)(?=\n|$)", feedback_content, flags=re.IGNORECASE | re.DOTALL
                ):
                    suggested_improvements.append(f"[LAYOUT] Problem: {m.group(1).strip()}; Solution: {m.group(2).strip()}")

                if not suggested_improvements:
                    for sol in re.findall(r"Solution\s*:\s*(.+)", feedback_content, flags=re.IGNORECASE):
                        suggested_improvements.append(f"[LAYOUT] Problem: ; Solution: {sol.strip()}")

            return has_layout_issues, suggested_improvements

        try:
            response = self._request_video_api_and_track_tokens(prompt=analysis_prompt,video_path=video_path,call_type="mllm_calls")
            feedback_content = extract_answer_from_response(response)
            has_layout_issues, suggested_improvements = _parse_layout(feedback_content)
            feedback = VideoFeedback(
                section_id=section.id,
                video_path=video_path,
                has_issues=has_layout_issues,
                suggested_improvements=suggested_improvements,
                raw_response=feedback_content,
            )
            self.video_feedbacks[f"{section.id}_round{round_number}"] = feedback
            return feedback

        except Exception as e:
            print(f"❌ {self.learning_topic} MLLM analysis failed: {str(e)}")
            return VideoFeedback(
                section_id=section.id,
                video_path=video_path,
                has_issues=False,
                suggested_improvements=[],
                raw_response=f"Error: {str(e)}",
            )

    def optimize_with_feedback(self, section: Section, feedback: VideoFeedback) -> bool:
        """Optimize the code based on feedback from the MLLM"""
        if not feedback.has_issues or not feedback.suggested_improvements:
            print(f"✅ {self.learning_topic} {section.id} no optimization needed")
            return True

        # === Step 1: back up original code ===
        original_code_content = self.section_codes[section.id]

        for attempt in range(self.max_feedback_gen_code_tries):
            print(
                f"🎯 {self.learning_topic} MLLM feedback optimization {section.id} code, attempt {attempt + 1}/{self.max_feedback_gen_code_tries}"
            )

            # === Step 2: back up original code and apply improvements ===
            if attempt > 0:
                self.section_codes[section.id] = original_code_content

            # === Step 3: re-generate code with feedback ===
            self.generate_section_code(
                section=section, attempt=attempt + 1, feedback_improvements=feedback.suggested_improvements
            )
            success = self.debug_and_fix_code(section.id, max_fix_attempts=self.max_mllm_fix_bugs_tries)
            if success:
                optimized_output_dir = self.output_dir / "optimized_videos"
                optimized_output_dir.mkdir(exist_ok=True)
                optimized_video_path = optimized_output_dir / f"{section.id}_optimized.mp4"

                if section.id in self.section_videos:
                    original_video_path = Path(self.section_videos[section.id])

                    if original_video_path.exists():
                        original_video_path.replace(optimized_video_path)

                        # Update path to optimized video
                        self.section_videos[section.id] = str(optimized_video_path)

                        # NEW: Add narration to the optimized video
                        self.add_audio_to_section(section)

                        print(
                            f"✨ {self.learning_topic} {section.id} optimized narrated video saved: "
                            f"{self.section_videos[section.id]}"
                        )
                    else:
                        print(
                            f"⚠️ {self.learning_topic} {section.id} original video file not found: "
                            f"{original_video_path}"
                        )
                else:
                    print(
                        f"⚠️ {self.learning_topic} {section.id} no optimized video path found"
                    )

                return True

            else:
                print(
                    f"❌ {self.learning_topic} {section.id} MLLM optimization failed, "
                    f"attempt {attempt + 1}/{self.max_feedback_gen_code_tries}"
                )

        return False

    def generate_codes(self) -> Dict[str, str]:
        if not self.sections:
            raise ValueError(f"{self.learning_topic} Please generate teaching sections first")

        def task(section):
            try:
                self.generate_section_code(section, attempt=1)
                return section.id, None
            except Exception as e:
                return section.id, e

        with ThreadPoolExecutor(max_workers=1) as executor:
            futures = {executor.submit(task, section): section for section in self.sections}
            for future in as_completed(futures):
                section_id, err = future.result()
                if err:
                    print(f"❌ {self.learning_topic} {section_id} code generation failed: {err}")

        return self.section_codes

    def add_audio_to_section(self, section: Section):
        """
        Generate narration, make the video match the narration length,
        and replace the stored section video with the synchronized version.
        """

        import subprocess

        if section.id not in self.section_videos:
            raise ValueError(f"No rendered video found for {section.id}")

        video_path = Path(self.section_videos[section.id])

        raw_audio = self.output_dir / f"{section.id}.mp3"
        synced_audio = self.output_dir / f"{section.id}_sync.mp3"
        extended_video = self.output_dir / f"{section.id}_extended.mp4"
        final_video = self.output_dir / f"{section.id}_final.mp4"

        narration = " ".join(section.lecture_lines)

        print(f"🔊 Generating narration for {section.id}...")

        text_to_speech(narration, str(raw_audio))

        # Preserve the original narration exactly
        synchronize_audio(
            str(raw_audio),
            str(video_path),
            str(synced_audio),
        )

        audio_duration = self._get_media_duration(synced_audio)
        video_duration = self._get_media_duration(video_path)

        buffer = 0.3
        target_duration = audio_duration + buffer

        print("=" * 60)
        print(f"SECTION: {section.id}")
        print(f"Audio duration : {audio_duration:.2f}s")
        print(f"Video duration : {video_duration:.2f}s")
        print(f"Target duration: {target_duration:.2f}s")
        print("=" * 60)

        # Extend the video instead of modifying the audio
        # Match video duration to narration without freezing the final frame
        if video_duration < target_duration:
            stretch_factor = target_duration / video_duration

            print(
                f"🎬 Stretching animation by {stretch_factor:.3f}x "
                f"so it continues during the narration."
            )

            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i", str(video_path),
                    "-vf", f"setpts={stretch_factor:.6f}*PTS",
                    "-an",
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    str(extended_video),
                ],
                check=True,
            )

            video_for_merge = extended_video
        else:
            video_for_merge = video_path

        cmd = [
            "ffmpeg",
            "-y",
            "-i", str(video_for_merge),
            "-i", str(synced_audio),
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "48000",
            "-ac", "2",
            "-movflags", "+faststart",
            str(final_video),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            print(result.stderr)
            raise RuntimeError(f"FFmpeg failed for {section.id}")

        self.section_videos[section.id] = str(final_video)
        print(f"✅ Narrated section created: {final_video}")
        
    def render_section(self, section: Section) -> bool:
        section_id = section.id

        try:
            success = False
            for regenerate_attempt in range(self.max_regenerate_tries):
                try:
                    if regenerate_attempt > 0:
                        regenerated_code = self.generate_section_code(
                            section,
                            attempt=regenerate_attempt + 1,
                        )
                        if not regenerated_code:
                            print(f"❌ {section_id}: code regeneration returned empty output; stopping retries.")
                            break

                    success = self.debug_and_fix_code(
                        section_id,
                        max_fix_attempts=self.max_fix_bug_tries,
                    )

                    if success:
                        break

                except Exception as e:
                    print(
                        f"⚠️ {section_id} attempt {regenerate_attempt + 1} exception: {e}"
                    )
            if not success:
                print(f"❌ {section_id} rendering failed.")
                return False

            # ---------- NEW ----------
            self.add_audio_to_section(section)
            # -------------------------

            if self.use_feedback:
                for round_idx in range(self.feedback_rounds):
                    current_video = self.section_videos.get(section_id)
                    if not current_video:
                        break

                    try:
                        feedback = self.get_mllm_feedback(
                            section,
                            current_video,
                            round_number=round_idx + 1,
                        )

                        self.optimize_with_feedback(section, feedback)

                    except Exception as e:
                        print(f"⚠️ Feedback round failed: {e}")

            return True

        except Exception as e:
            print(f"❌ {section_id} render process failed: {e}")
            return False

    def render_section_worker(self, section_data) -> Tuple[str, bool, Optional[str]]:
        section_id = "unknown"
        try:
            section, agent_class, kwargs = section_data
            section_id = section.id
            agent = agent_class(**kwargs)
            success = agent.render_section(section)
            video_path = agent.section_videos.get(section.id) if success else None
            return section_id, success, video_path

        except Exception as e:
            print(f"❌ {self.learning_topic} {section_id} render process exception: {str(e)}")
            return section_id, False, None

    def render_all_sections(self, max_workers: int = 1) -> Dict[str, str]:
        print(f"🎥 Start parallel rendering of all section videos (up to {max_workers} processes)...")

        tasks = []
        for section in self.sections:
            try:
                task_data = (section, self.__class__, self.get_serializable_state())
                tasks.append(task_data)
            except Exception as e:
                print(f"⚠️ Error preparing task data for {section.id}: {str(e)}")
                continue

        if not tasks:
            print("❌ No valid tasks to execute")
            return {}

        results = {}
        successful_count = 0
        failed_count = 0

        try:
            with ProcessPoolExecutor(max_workers=max_workers) as executor:
                future_to_section = {}
                for task in tasks:
                    try:
                        future = executor.submit(self.render_section_worker, task)
                        future_to_section[future] = task[0].id
                    except Exception as e:
                        section_id = task[0].id if task and len(task) > 0 else "unknown"
                        print(f"⚠️ Error submitting task for {section_id}: {str(e)}")
                        failed_count += 1

                for future in as_completed(future_to_section):
                    section_id = future_to_section[future]
                    try:
                        sid, success, video_path = future.result(timeout=300)

                        if success and video_path:
                            results[sid] = video_path
                            successful_count += 1
                            print(f"✅ {sid} video rendered successfully: {video_path}")
                        else:
                            failed_count += 1
                            print(f"⚠️ {sid} video rendering failed")

                    except Exception as e:
                        failed_count += 1
                        print(f"❌ {section_id} video rendering process error: {str(e)}")

        except Exception as e:
            print(f"❌ Critical error in parallel rendering process: {str(e)}")

        # 更新结果并输出统计信息
        self.section_videos.update(results)

        total_sections = len(self.sections)
        print(f"\n📊 Rendering Statistics:")
        print(f"   Total Sections: {total_sections}")
        print(f"   Success Rate: {successful_count/total_sections*100:.1f}%" if total_sections > 0 else "   Success Rate: 0%")

        if successful_count == 0:
            print("❌ All section videos failed to render")
        elif failed_count > 0:
            print(
                f"⚠️ {failed_count} section videos failed to render, but {successful_count} section videos rendered successfully"
            )
        else:
            print("🎉 All section videos rendered successfully!")

        return results

    def build_synced_sections(self):
        """
        Generate narration for every rendered section using the
        audio-driven synchronization pipeline.
        """

        narrated_videos = {}

        transition_time = 0.0

        for section in self.sections:

            self.add_audio_to_section(section)

            final_video = self.section_videos[section.id]

            duration = self._get_media_duration(final_video)

            print(
                f"[TRANSITION] {section.id} ends at "
                f"{transition_time + duration:.2f}s"
            )

            transition_time += duration
            narrated_videos[section.id] = final_video

        return narrated_videos

    @staticmethod    
    def safe_filename(text, max_len=80):
        text = re.sub(r'[<>:"/\\|?*]', "_", text)
        text = re.sub(r"\s+", "_", text)
        return text[:max_len].rstrip("_")

    def merge_videos(self, output_filename: str = None):
        if not self.section_videos:
            raise ValueError("No videos to merge.")

        if output_filename is None:
            interests = self.learner_profile.get("interests", [])
            filename_parts = [self.learning_topic]
            if interests:
                filename_parts.extend(interests)
            output_filename = f"{self.safe_filename('_'.join(filename_parts))}.mp4"

        output_path = self.output_dir / output_filename
        video_list = self.output_dir / "video_list.txt"

        with open(video_list, "w", encoding="utf-8") as f:
            for section in sorted(self.section_videos.keys()):
                path = Path(self.section_videos[section])
                f.write(f"file '{path.resolve()}'\n")

        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(video_list),
                "-c",
                "copy",
                str(output_path),
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            print(result.stderr)
            raise RuntimeError("Video merge failed.")

        print(f"🎉 Final narrated video: {output_path}")

        # Also collect the final MP4 in one central folder, independent of API
        # provider, folder_prefix, or learner-profile working directories.
        videos_dir = PROJECT_ROOT / "videos"
        videos_dir.mkdir(parents=True, exist_ok=True)
        collected_video_path = videos_dir / output_filename
        if output_path.resolve() != collected_video_path.resolve():
            import shutil
            shutil.copy2(output_path, collected_video_path)
        print(f"📁 Final video copied to: {collected_video_path}")

        return str(collected_video_path)

    def GENERATE_VIDEO(self) -> str:
        """Generate complete video with MLLM feedback optimization"""
        try:
            self.generate_outline()
            self.generate_storyboard()

            # Planning-only mode validates personalized planning outputs without
            # generating Manim code, rendering scenes, creating narration, or merging video.
            if self.cfg.planning_only:
                print("\n✅ Planning-only run completed.")
                print(f"📄 Outline: {self.output_dir / 'outline.json'}")
                print(f"📄 Storyboard: {self.output_dir / 'storyboard.json'}")
                print(f"📄 Visual plan: {self.output_dir / 'visual_plan.json'}")
                return str(self.output_dir)

            self.generate_codes()
            self.render_all_sections()
            final_video = self.merge_videos()
            if final_video:
                print(f"🎉 Video generated success: {final_video}")
                return final_video
            else:
                print(f"❌{self.learning_topic}  failed")
                return None
        except Exception as e:
            print(f"❌ Video generation failed: {e}")
            return None


def process_knowledge_point(idx, kp, folder_path: Path, cfg: RunConfig):
    print(f"\n🚀 Processing knowledge topic: {kp}")
    start_time = time.time()

    agent = TeachingVideoAgent(
        idx=idx,
        knowledge_point=kp,
        folder=folder_path,
        cfg=cfg,
    )
    video_path = agent.GENERATE_VIDEO()

    duration_minutes = (time.time() - start_time) / 60
    total_tokens = agent.token_usage["total_tokens"]
    print("\n" + "=" * 60)
    print("📊 API CALL SUMMARY")
    print("=" * 60)

    print(f"Topic: {kp}")
    print(f"Total API calls: {agent.api_call_count}")

    for name, count in agent.api_call_breakdown.items():
        if count > 0:
            print(f"{name}: {count}")

    print("-" * 60)
    print(f"Prompt tokens:     {agent.token_usage['prompt_tokens']}")
    print(f"Completion tokens: {agent.token_usage['completion_tokens']}")
    print(f"Total tokens:      {agent.token_usage['total_tokens']}")
    print(f"Processing time:   {duration_minutes:.2f} minutes")
    print("=" * 60)
    return kp, video_path, duration_minutes, total_tokens


def process_batch(batch_data, cfg: RunConfig):
    """Process a batch of knowledge points (serial within a batch)"""
    batch_idx, kp_batch, folder_path = batch_data
    results = []
    print(f"Batch {batch_idx + 1} starts processing {len(kp_batch)} knowledge points")

    for local_idx, (idx, kp) in enumerate(kp_batch):
        try:
            if local_idx > 0:
                delay = random.uniform(3, 6)
                print(f"⏳ Batch {batch_idx + 1} waits {delay:.1f}s before processing {kp}...")
                time.sleep(delay)
            results.append(process_knowledge_point(idx, kp, folder_path, cfg))
        except Exception as e:
            print(f"❌ Batch {batch_idx + 1} processing {kp} failed: {e}")
            results.append((kp, None, 0, 0))
    return batch_idx, results


def run_Code2Video(
    knowledge_points: List[str], folder_path: Path, parallel=True, batch_size=3, max_workers=8, cfg: RunConfig = RunConfig()
):
    all_results = []

    if parallel:
        batches = []
        for i in range(0, len(knowledge_points), batch_size):
            batch = [(i + j, kp) for j, kp in enumerate(knowledge_points[i : i + batch_size])]
            batches.append((i // batch_size, batch, folder_path))

        print(
            f"🔄 Parallel batch processing mode: {len(batches)} batches, each with {batch_size} knowledge points, {max_workers} concurrent batches"
        )
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(process_batch, batch, cfg): batch for batch in batches}
            for future in as_completed(futures):
                try:
                    batch_idx, batch_results = future.result()
                    all_results.extend(batch_results)
                    print(f"✅ Batch {batch_idx + 1} completed")
                except Exception as e:
                    print(f"❌ Batch {batch_idx + 1} processing failed: {e}")
    else:
        print("🔄 Serial processing mode")
        for idx, kp in enumerate(knowledge_points):
            try:
                all_results.append(process_knowledge_point(idx, kp, folder_path, cfg))
            except Exception as e:
                print(f"❌ Serial processing {kp} failed: {e}")
                all_results.append((kp, None, 0, 0))

    successful_runs = [r for r in all_results if r[1] is not None]
    total_runs = len(all_results)
    if not successful_runs:
        print("\nAll knowledge points failed, cannot calculate average.")
        return

    total_duration = sum(r[2] for r in successful_runs)
    total_tokens_consumed = sum(r[3] for r in successful_runs)
    num_successful = len(successful_runs)

    print("\n" + "=" * 50)
    print(f"   Total knowledge points: {total_runs}")
    print(f"   Successfully processed: {num_successful} ({num_successful/total_runs*100:.1f}%)")
    print(f"   Average duration [min]: {total_duration/num_successful:.2f} minutes/knowledge point")
    print(f"   Average token consumption: {total_tokens_consumed/num_successful:,.0f} tokens/knowledge point")
    print("=" * 50)


def get_api_and_output(API_name):
    mapping = {
        "gpt-41": (request_gpt41_token, "Chatgpt41"),
        "claude": (request_claude_token, "CLAUDE"),
        "gpt-5": (request_gpt5_token, "Chatgpt5"),
        "gpt-4o": (request_gpt4o_token, "Chatgpt4o"),
        "gpt-o4mini": (request_o4mini_token, "Chatgpto4mini"),
        "Gemini": (request_gemini_token, "Gemini"),
    }
    try:
        return mapping[API_name]
    except KeyError:
        raise ValueError("Invalid API model name")


def build_and_parse_args():
    parser = argparse.ArgumentParser()
    # TODO: Core hyperparameters
    parser.add_argument(
        "--API",
        type=str,
        choices=["gpt-41", "claude", "gpt-5", "gpt-4o", "gpt-o4mini", "Gemini"],
        default="gpt-41",
    )
    parser.add_argument(
        "--folder_prefix",
        type=str,
        default="TEST",
    )
    parser.add_argument(
        "--duration",
        type=int,
        default=5,
        help="Target video duration in minutes"
    )
    parser.add_argument("--knowledge_file", type=str, default="long_video_topics_list.json")
    parser.add_argument("--iconfinder_api_key", type=str, default="")

    # Basically invariant parameters
    parser.add_argument("--use_feedback", action="store_true", default=False)
    parser.add_argument("--no_feedback", action="store_false", dest="use_feedback")
    parser.add_argument("--use_assets", action="store_true", default=False)
    parser.add_argument("--no_assets", action="store_false", dest="use_assets")

    parser.add_argument("--max_code_token_length", type=int, help="max # token for generating code", default=10000)
    parser.add_argument("--max_fix_bug_tries", type=int, help="max # tries for SR to fix bug", default=2)
    parser.add_argument("--max_regenerate_tries", type=int, help="max # tries to regenerate", default=2)
    parser.add_argument("--max_feedback_gen_code_tries", type=int, help="max # tries for Critic", default=3)
    parser.add_argument("--max_mllm_fix_bugs_tries", type=int, help="max # tries for Critic to fix bug", default=3)
    parser.add_argument("--feedback_rounds", type=int, default=2)
    parser.add_argument(
        "--planning_only", action="store_true",
        help="Generate/load outline, storyboard, and visual plan only; skip Manim and video rendering"
    )

    parser.add_argument("--parallel", action="store_true", default=False)
    parser.add_argument("--no_parallel", action="store_false", dest="parallel")
    parser.add_argument("--parallel_group_num", type=int, default=3)
    parser.add_argument("--max_concepts", type=int, help="Limit # concepts for a quick run, -1 for all", default=-1)
    parser.add_argument("--knowledge_point", type=str, help="if knowledge_file not given, can ignore", default=None)
    # Personalization arguments
    parser.add_argument(
        "--learner_level",
        type=str,
        choices=["beginner", "intermediate", "advanced"],
        default="intermediate",
        help="Learner's current knowledge level"
    )
    parser.add_argument(
        "--learner_skills",
        type=str,
        default="",
        help="Comma-separated skills the learner already knows, e.g. Python,Mathematics"
    )
    parser.add_argument(
        "--learner_interests",
        type=str,
        default="",
        help="Comma-separated learner interests, e.g. movies,gaming,football"
    )

    return parser.parse_args()


if __name__ == "__main__":
    args = build_and_parse_args()

    api, folder_name = get_api_and_output(args.API)
    folder = PROJECT_ROOT / "videos" / f"{args.folder_prefix}_{folder_name}"

    _CFG_PATH = pathlib.Path(__file__).with_name("api_config.json")
    with _CFG_PATH.open("r", encoding="utf-8") as _f:
        _CFG = json.load(_f)
    iconfinder_cfg = _CFG.get("iconfinder", {})
    args.iconfinder_api_key = iconfinder_cfg.get("api_key")
    if args.iconfinder_api_key:
        print(f"Iconfinder API Key: {args.iconfinder_api_key}")
    else:
        print("WARNING: Iconfinder API key not found in config file. Using default (None).")

    if args.knowledge_point:
        print(f"🔄 Single knowledge point mode: {args.knowledge_point}")
        knowledge_points = [args.knowledge_point]
        args.parallel_group_num = 1
    elif args.knowledge_file:
        with open(PROJECT_ROOT / "json_files" / args.knowledge_file, "r", encoding="utf-8") as f:
        # with open(Path(__file__).resolve().parent / "json_files" / args.knowledge_file, "r", encoding="utf-8") as f:
            knowledge_points = json.load(f)
            if args.max_concepts != -1:
                knowledge_points = knowledge_points[: args.max_concepts]
    else:
        raise ValueError("Must provide --knowledge_point | --knowledge_file")

    cfg = RunConfig(
        api=api,
        duration=args.duration,
        iconfinder_api_key=args.iconfinder_api_key,
        use_feedback=args.use_feedback,
        use_assets=args.use_assets,
        max_code_token_length=args.max_code_token_length,
        max_fix_bug_tries=args.max_fix_bug_tries,
        max_regenerate_tries=args.max_regenerate_tries,
        max_feedback_gen_code_tries=args.max_feedback_gen_code_tries,
        max_mllm_fix_bugs_tries=args.max_mllm_fix_bugs_tries,
        feedback_rounds=args.feedback_rounds,
        learner_level=args.learner_level,
        learner_skills=args.learner_skills,
        learner_interests=args.learner_interests,
        planning_only=args.planning_only,
    )

    run_Code2Video(
        knowledge_points,
        folder,
        parallel=args.parallel,
        batch_size=max(1, int(len(knowledge_points) / args.parallel_group_num)),
        max_workers=get_optimal_workers(),
        cfg=cfg,
    )
