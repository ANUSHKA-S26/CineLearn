# MLLM visual feedback prompts


def get_prompt4_layout_feedback(section, position_table):
    return f"""
You are reviewing a rendered educational Manim video. Inspect the actual visual frames and motion.
Do not assume the code is correct just because the video rendered.

1. REQUIRED VISUAL CHECKS
- Main title: horizontally centered at the top of the frame, visible, and not covered.
- Animation heading: if present, horizontally centered above the RIGHT animation column, below the main title. It must not appear in the upper-left corner or collide with the main title.
- Lecture captions: remain in the left column and do not overlap animation visuals.
- Animation visuals: remain in the right column and below the animation-heading band.
- Text and formulas: readable, not clipped, not overlapping shapes, arrows, axes, labels, or other text.
- Motion artifacts: identify stray lines, arrows, shapes, highlights, or objects moving around text without a clear teaching purpose.
- Object lifecycle: identify visual objects that remain after their explanation is finished, suddenly disappear, duplicate, or appear unexpectedly.
- Animation correctness: identify movement that contradicts the teaching explanation or causes confusing visual transitions.
- Frame safety: identify anything outside the visible frame or too close to its edges.
- Consistency: title and lecture-caption size/position must remain stable. Lecture captions may only change color for highlighting.

2. SECTION CONTEXT
- Section title: {section.title}
- Lecture lines: {'; '.join(section.lecture_lines)}
- Current grid occupancy: {position_table}

3. LAYOUT REFERENCE
The left side is reserved for lecture captions. The right side is reserved for visuals.
The animation heading, when present, belongs centered over the right visual column, in a separate band below the main title. Visual objects begin below that band.

4. OUTPUT CONTRACT
Return valid JSON only, with no Markdown fences and no text outside the JSON:
{{
  "layout": {{
    "has_issues": true,
    "improvements": [
      {{
        "problem": "Specific visible problem, including whether it is layout, heading alignment, unwanted motion, overlap, or object lifecycle",
        "solution": "Concrete code-level correction. Refer to the relevant object or animation and use the TeachingScene helper where applicable.",
        "line_number": 1,
        "object_affected": "object or animation name if visible/identifiable"
      }}
    ]
  }}
}}

5. DECISION RULES
- Set has_issues to false and improvements to [] only if no meaningful visual issue is visible.
- List at most 3 highest-impact issues.
- Do not invent code line numbers. If the exact line cannot be identified from the video, use 0.
- Do not claim an animation heading is missing if the section does not need one.
- Be specific. A rendered video is not automatically visually correct just because it plays.
"""


def get_feedback_list_prefix(feedback_improvements):
    return f"""
MLLM FEEDBACK IMPROVEMENTS. Apply these targeted corrections while preserving the teaching content:
{chr(10).join([f"- {improvement}" for improvement in feedback_improvements])}
"""


def get_feedback_improve_code(feedback, code):
    return f"""
You are a Manim Community Edition v0.19.0 educational animation expert.

Update the complete scene code to fix the supplied visual feedback.
MANDATORY RULES:
- Keep the main video title centered at the top.
- If an animation heading is used, call self.show_animation_heading("...") immediately after setup_layout(). This helper centers it above the right-side visual column.
- Never position an animation heading in the upper-left corner or lecture column.
- Keep visuals below the animation-heading band and inside the frame.
- Remove unintended moving lines, duplicate objects, leftover highlights, and unnecessary shapes.
- Prevent text, formulas, labels, and visuals from overlapping.
- Keep lecture captions and main title size/position unchanged. Lecture captions may only be highlighted by color changes.
- Preserve the original teaching content and use the supplied TeachingScene base class.
- Output only the complete updated Python code, without Markdown fences or explanation.

Feedback:
{feedback}

Current code:
```python
{code}
```
"""
