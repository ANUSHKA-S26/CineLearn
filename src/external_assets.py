import json
import requests
import re
from pathlib import Path
from typing import Dict, List, Optional

from prompts import get_prompt_download_assets, get_prompt_place_assets


class SmartSVGDownloader:
    def __init__(self, assets_dir: str, api_function=None, iconfinder_api_key: str = None):
        self.assets_dir = Path(assets_dir)
        self.assets_dir.mkdir(exist_ok=True)
        self.api_function = api_function
        self.iconfinder_api_key = iconfinder_api_key

    def process_storyboard(self, storyboard: Dict) -> Dict:
        storyboard_data = json.loads(json.dumps(storyboard))

        elements = self._analyze_assets_needed(storyboard_data)

        downloaded_assets = {}

        for element in elements:
            cached = self._check_cache(element)

            if cached:
                downloaded_assets[element] = cached
            else:
                path = self._download_element(element)
                if path:
                    downloaded_assets[element] = path
                    print(f"✓ Downloaded: {element} -> {path}")

        prompt = self._build_enhancement_prompt(
            storyboard_data,
            downloaded_assets,
        )

        api_response = self.api_function(prompt, max_tokens=3000)[0]

        return self._parse_api_response(
            api_response,
            storyboard_data,
        )

    def _build_enhancement_prompt(self, storyboard: Dict, downloaded_assets: Dict) -> str:
        asset_mapping = {}

        for element, path in downloaded_assets.items():
            asset_mapping[element] = path

        payload = []

        for idx, section in enumerate(storyboard.get("sections", [])):
            payload.append(
                {
                    "section_index": idx,
                    "section_id": section.get("id"),
                    "lecture_lines": section.get("lecture_lines", []),
                    "animations": section.get("animations", []),
                }
            )

        return get_prompt_place_assets(
            json.dumps(asset_mapping, ensure_ascii=False, indent=2),
            json.dumps(payload, ensure_ascii=False, indent=2),
        )

    def _extract_json_from_markdown(self, text: str) -> str:
        pattern = r"```(?:json)?\s*([\{\[].*?[\}\]])\s*```"
        m = re.search(pattern, text, re.DOTALL)
        return m.group(1) if m else text

    def _parse_api_response(self, response: str, original_storyboard: Dict) -> Dict:
        """Parse API response and update storyboard"""
        try:
            try:
                content = response.candidates[0].content.parts[0].text
            except Exception:
                try:
                    content = response.choices[0].message.content
                except Exception:
                    content = str(response)

            enhanced_animations = json.loads(self._extract_json_from_markdown(content))

            # Create a copy of the storyboard for enhancement
            enhanced_storyboard = json.loads(json.dumps(original_storyboard))

            if isinstance(enhanced_animations, list):
                for anim_data in enhanced_animations:
                    section_index = anim_data.get("section_index")
                    enhanced_anims = anim_data.get("animations", [])

                    if isinstance(section_index, int) and 0 <= section_index < len(enhanced_storyboard.get("sections", [])):
                        enhanced_storyboard["sections"][section_index]["animations"] = enhanced_anims

            return enhanced_storyboard

        except json.JSONDecodeError as e:
            print(f"API response parsing failed: {e}")
            return original_storyboard
        except Exception as e:
            print(f"Error occurred while processing API response: {e}")
            return original_storyboard

    def _analyze_assets_needed(self, storyboard_data) -> List[str]:
        if not storyboard_data:
            return []

        lecture_lines = []

        for section in storyboard_data.get("sections", []):
            lecture_lines.extend(section.get("lecture_lines", []))

        prompt = (
            "For EACH lecture sentence, return exactly one concrete visual keyword.\n"
            "Return JSON array only.\n\n"
            + json.dumps(lecture_lines, ensure_ascii=False)
        )

        try:
            response = self.api_function(prompt, max_tokens=800)[0]

            try:
                content = response.candidates[0].content.parts[0].text
            except Exception:
                content = response.choices[0].message.content

            assets = json.loads(self._extract_json_from_markdown(content))

            cleaned = []

            for item in assets:
                if isinstance(item, str):
                    cleaned.append(item.lower().strip())

            return list(dict.fromkeys(cleaned))

        except Exception:
            return []

    def _check_cache(self, element: str) -> Optional[str]:
        for suffix in [".png", ".svg"]:
            filepath = self.assets_dir / f"{element}{suffix}"
            if filepath.exists():
                return str(filepath.absolute())
        return None

    def _download_element(self, element: str) -> Optional[str]:
        return self._download_iconfinder(element) or self._download_iconify(element)

    def _download_iconfinder(self, element: str) -> Optional[str]:
        try:
            url = f"https://api.iconfinder.com/v4/icons/search?query={element}&count=1&premium=0"
            headers = {"Authorization": f"Bearer {self.iconfinder_api_key}"}
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code != 200:
                return None
            data = resp.json()
            if not data.get("icons"):
                return None
            raster_sizes = data["icons"][0].get("raster_sizes", [])
            size_url = None
            for size in [256, 128, 512]:
                for s in raster_sizes:
                    if s["size"] == size:
                        size_url = s["formats"][0]["preview_url"]
                        break
                if size_url:
                    break
            if not size_url and raster_sizes:
                size_url = raster_sizes[-1]["formats"][0]["preview_url"]
            if size_url:
                img_resp = requests.get(size_url, timeout=10)
                if img_resp.status_code == 200:
                    filepath = self.assets_dir / f"{element}.png"
                    filepath.write_bytes(img_resp.content)
                    return str(filepath.absolute())
        except:
            return None

    def _download_iconify(self, element: str) -> Optional[str]:
        try:
            search_url = f"https://api.iconify.design/search?query={element}&limit=1"
            r = requests.get(search_url, timeout=8)
            if r.status_code == 200 and r.json().get("icons"):
                icon_id = r.json()["icons"][0]
                collection, name = icon_id.split(":", 1)
                svg_url = f"https://api.iconify.design/{collection}/{name}.svg"
                svg_resp = requests.get(svg_url, timeout=8)
                if svg_resp.status_code == 200:
                    filepath = self.assets_dir / f"{element}.svg"
                    filepath.write_text(svg_resp.text, encoding="utf-8")
                    return str(filepath.absolute())
        except:
            return None

    def _enhance_animations(self, animations: List[str], assets: Dict[str, str]) -> List[str]:
        new_animations = []
        for anim in animations:
            for el, path in assets.items():
                if el in anim.lower() and path not in anim:
                    anim += f" [Asset: {path}]"
            new_animations.append(anim)
        return new_animations


def process_storyboard_with_assets(
    storyboard: Dict, api_function, assets_dir: str = "./assets/icon", iconfinder_api_key: str = None
) -> Dict:
    downloader = SmartSVGDownloader(assets_dir, api_function, iconfinder_api_key)
    return downloader.process_storyboard(storyboard)


if __name__ == "__main__":
    from gpt_request import request_gpt41_token

    sb = {
        "sections": [
            {
                "lecture_lines": ["A robot will guide the lesson", "The computer will process the data"],
                "animations": ["Show robot", "Display computer screen"],
            },
            {
                "lecture_lines": ["We will draw circles"],
                "animations": ["Draw blue circles"],
            },
        ]
    }

    downloader = SmartSVGDownloader("./assets/icon", request_gpt41_token, "Your API token")
    result = downloader.process_storyboard(sb)
    print(json.dumps(result, indent=2, ensure_ascii=False))
