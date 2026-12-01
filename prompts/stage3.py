import json


def get_prompt3_code(regenerate_note, section, base_class, learner_profile=None):
    animation_description = "; ".join(getattr(section, "animations", None) or [])

    # The structured visual plan is the source of truth when available.
    # Keep the complete plan in the prompt so the model can respect line alignment
    # and modality decisions made by the visual-planning stage.
    visual_plan = getattr(section, "visual_plan", None) or []
    personalization = getattr(section, "personalization", None) or {}
    learner_profile = learner_profile or {}
    if isinstance(visual_plan, list):
        visual_plan_description = json.dumps(
            visual_plan, ensure_ascii=False, indent=2
        )
    else:
        visual_plan_description = json.dumps(
            {"note": "No valid structured visual plan was supplied."},
            ensure_ascii=False,
            indent=2,
        )

    return f"""
You are an expert Manim Community Edition v0.19.0 educational animator.
Generate one complete, executable Manim scene for the supplied teaching section.
{regenerate_note}

1. REQUIRED SCENE STRUCTURE
- Import Manim with: from manim import *
- Use the supplied TeachingScene base class exactly as provided. Do not redefine or modify it.
- Create the scene class named {section.id.title().replace('_', '')}Scene(TeachingScene).
- In construct(), call self.setup_layout(title_text, lecture_lines) exactly once and before creating animation objects.
- Keep the main video title and lecture captions controlled by TeachingScene. Do not create a duplicate main title or duplicate lecture captions.
- Output complete Python code only.

2. GLOBAL HEADING LAYOUT (MANDATORY)
- The main video title is already horizontally centered at the top by setup_layout(). Never add another main title.
- If this section needs a separate heading for its animation, display it by calling:
  self.show_animation_heading("Short animation heading")
- Call show_animation_heading() immediately after setup_layout() and before creating animation objects.
- The animation heading is automatically centered over the RIGHT animation column. Do not position it manually.
- Never put an animation heading in the upper-left corner, at the left edge, or in the lecture-text column.
- Never use Text, Tex, or MathTex as an extra heading positioned with to_corner(UL), to_edge(UP), or custom coordinates.
- Keep the animation heading short. Do not add a separate heading if the visual already explains itself.
- Keep all animation objects below the animation-heading band. The supplied grid has been moved down to reserve this space.
- Do not allow animation objects, labels, arrows, axes, or formulas to overlap either the main title or animation heading.

3. LEFT/RIGHT COLUMN RULES
- The LEFT column is reserved for lecture captions. Do not place animation objects in that column.
- The RIGHT column is reserved for animation visuals and their labels.
- Use the supplied grid placement helpers for every main visual object:
  self.place_at_grid(obj, 'B2', scale_factor=0.8)
  self.place_in_area(obj, 'A1', 'C3', scale_factor=0.7)
- Prefer place_in_area() for objects containing text, diagrams, or multiple
  connected elements; reserve place_at_grid() for small standalone elements.
- Group each diagram and its internal labels into one VGroup before placement.
- Do not position a label independently if it belongs inside a box or diagram.
- Never position two unrelated large groups at the same grid coordinate.
- If a scene becomes crowded, simplify the diagram or split it into sequential
  states; do not compress everything onto one screen.
- The visual grid coordinates are only for the right column. Keep labels close to their related objects without covering them.
- Do not use .to_edge(), .to_corner(), .move_to(), .shift(), or manual coordinates to position visual objects. The only exception is internal movement performed by Manim animations after an object has been placed, when movement is genuinely part of the concept being taught.

4. VISUAL-PLAN ALIGNMENT (MANDATORY)
- The structured visual plan below is authoritative for visual descriptions, modality choices, and lecture-line mapping whenever it is present.
- lecture_line_index is 1-based: index 1 maps to lecture_lines[0], index 2 maps to lecture_lines[1], and so on.
- Match each visual to its exact corresponding lecture line. Do not shift, reorder, merge, or silently renumber visual-plan entries.
- Use the visual_description as the intended visual for that line. The reason field explains the planning rationale; it is not on-screen text.
- Keep the animation synchronized with the narration and the corresponding lecture line.
- If a visual-plan entry has visual_type "manim", implement that entry as a Manim visual.
- If an entry has visual_type "blender" or "real_image", do not imitate it with an invented Manim substitute. Leave that entry to its designated modality pipeline.
- Do not treat asset_search_query as a file path. Only use an asset when an exact existing path is explicitly supplied in the animation description in the form [Asset: path].
- If the structured visual plan is absent or empty, use the Animation Description as a fallback, while still matching the visuals to the lecture lines in order.
- Do not invent a visual for a lecture line when the plan does not specify one. Prioritize conceptual correctness over decorative personalization.

5. ANIMATION AND OBJECT LIFECYCLE
- Every animation must explain the current lecture content. Avoid decorative motion without teaching value.
- Create each object once where practical. Do not accidentally create duplicate lines, arrows, labels, or shapes.
- Before replacing or removing a visual, explicitly use FadeOut, Uncreate, ReplacementTransform, or remove() as appropriate.
- Do not leave temporary guide lines, bounding boxes, highlights, arrows, or construction aids on screen after their purpose is complete.
- Do not animate an object after it has been removed, or animate two conflicting transformations on the same object at the same time.
- Avoid repeated Create/Write calls on the same object unless intentionally rebuilding it.
- Use clear start and end states. Do not leave stray objects at the end of a lecture step.
- Use conservative, readable animation speeds. Avoid unnecessary camera movement, flashing, rapid scaling, or random motion.
- Do not create a line that circles, orbits, or moves around text unless that motion is explicitly required by the teaching concept.

6. TEXT, MATHEMATICS, AND READABILITY (STRICT)
- Use a consistent typography system throughout the scene:
  main title 30, animation heading 25, primary labels 18-22,
  secondary labels 16-18, dense/code labels 14-16.
- Never make a single word or short phrase dramatically larger than surrounding labels.
- Do not use Text or Paragraph font sizes above 30 for ordinary on-screen content.
- Use self.make_safe_text() for short labels and self.make_safe_label()
  for labels attached to objects. For multi-line explanatory text, use
  Paragraph with a fixed font size and wrap it to the available area.
- Never call set_width() on text unless the text is wider than the target;
  set_width() can enlarge short text and create inconsistent typography.
- Do not use .scale() to enlarge text. Shrink text only when required to fit.
- Keep labels concise. Break long explanations into multiple visual steps
  instead of shrinking them into tiny text.
- Use MathTex for mathematical expressions and Text for ordinary labels.
- Do not place text over lines, axes, arrows, shapes, or other labels.
- Keep at least 0.15 scene units between unrelated visual objects and labels.
- Use light, distinguishable colors with sufficient contrast against the black background.
- Each lecture line may be highlighted only through color changes. Do not scale,
  translate, or transform lecture captions.
- Do not create duplicate lecture captions or a second main title.
- Preserve technical meaning. Interest-based scenarios must support, not replace,
  the formal concept.

7. FRAME SAFETY
- Keep all visual elements inside the frame with a safe margin.
- Avoid oversized objects, long labels extending beyond the frame, and objects placed partly off-screen.
- Prefer simple, robust Manim Community Edition APIs. Do not use external libraries or unsupported functions.
- Do not use 3D functions or complex panels unless the animation description explicitly requires them.

8. ASSETS
- If the animation description contains an asset in the form [Asset: XXX/XXX.png], use that asset at the supplied path.
- Do not invent asset paths or use assets not listed in the description.

9. TEACHING CONTENT
- Section title: {section.title}
- Lecture lines: {section.lecture_lines}
- Legacy animation description (fallback/context): {animation_description}

Structured visual plan (JSON):
{visual_plan_description}

10. INTEREST PERSONALIZATION FOR THE GENERATED VISUALS
- Learner profile: {json.dumps(learner_profile, ensure_ascii=False)}
- Section personalization: {json.dumps(personalization, ensure_ascii=False)}
- The lecture lines, animation descriptions, and visual plan are the source
  of truth for the personalized teaching scenario.
- When these inputs specify an interest-based scenario, render that scenario
  as the actual diagram/objects/actions wherever the visual plan calls for it.
  Do not replace it with a generic graph, anonymous nodes, or unrelated shapes
  if the personalized entities can be represented accurately.
- Keep canonical technical labels (such as vertex, edge, queue, stack, BFS,
  and DFS) visible and connect them to the personalized scenario.
- Do not invent extra story details that change graph connectivity or algorithm
  behavior. Follow the exact relationships and traversal states in the storyboard.
- If a line is intentionally formal or abstract, preserve its accurate technical
  visualization rather than forcing a decorative interest element.

11. REQUIRED CODE SHAPE
```python
from manim import *

{base_class}

class {section.id.title().replace('_', '')}Scene(TeachingScene):
    def construct(self):
        self.setup_layout("{section.title}", {section.lecture_lines})
        # Optional, only when a distinct animation heading is useful:
        # self.show_animation_heading("Short animation heading")
        # Create and place visuals below the animation-heading band.
```

Return only the complete Python source code. Do not include Markdown fences or explanations.
"""


def get_regenerate_note(attempt, MAX_REGENERATE_TRIES):
    return f"""
IMPORTANT: This is regeneration attempt {attempt}/{MAX_REGENERATE_TRIES}.
The previous generated code did not render correctly. Generate a complete replacement scene.
- Use simple, well-tested Manim Community Edition v0.19.0 APIs.
- Preserve the supplied TeachingScene layout and the centered animation-heading rule.
- Follow the structured visual plan and its 1-based lecture_line_index mapping exactly.
- Avoid unnecessary moving lines, duplicate objects, overlapping text, and leftover construction aids.
- Check object creation, animation targets, and cleanup before returning the code.
"""
