import json


def get_prompt2_storyboard(outline, reference_image_path, learner_profile=None):

    base_prompt = f""" 
    You are a professional education Explainer and Animator, expert at converting mathematical teaching outlines into storyboard scripts suitable for the Manim animation system.

    ## Task
    Convert the following teaching outline into a detailed step-by-step storyboard script:

    {outline}
    """
    if learner_profile:
       base_prompt += f"""

    ## LEARNER PERSONALIZATION

    Learner Profile:
    {json.dumps(learner_profile, ensure_ascii=False, indent=2)}

    Adapt the storyboard according to this profile.

    ## CORE CINELEARN REQUIREMENT: INTEREST-BASED REAL-WORLD GROUNDING
    Learner level: {learner_profile.get("level", "intermediate")}
    Existing skills: {", ".join(learner_profile.get("skills", [])) or "Not provided"}
    Learner interests: {", ".join(learner_profile.get("interests", [])) or "Not provided"}

    - Treat the supplied interest as the main real-world teaching context,
      not as optional decoration.
    - When an interest is supplied and maps accurately to the topic, build the
      section's worked example and visual story around that interest.
    - Carry the same coherent scenario across relevant sections. Do not switch
      back to generic examples such as cities, books, or anonymous nodes when
      the interest-based scenario can explain the same concept accurately.
    - Every relevant section must include the interest in its actual
      lecture_lines AND animations/visual_plan descriptions. A mention only in
      the section title, personalization metadata, or background is insufficient.
    - Preserve the analogy_mapping: make the relationship between each story
      element and the corresponding CS/AI concept explicit in narration or
      animation descriptions.
    - Use the learner's interests to explain the actual concept, not as unrelated
      decoration, background imagery, or a name-drop.
    - Keep the canonical concept visible and technically correct alongside the
      analogy. State the real technical term and connect it to the scenario.
    - Maintain one coherent scenario across the relevant lecture lines and
      across sections instead of changing analogies randomly.
    - For each relevant section, make at least one complete worked example
      visibly use the interest-based scenario, including the entities, edges/
      relationships, traversal order, and resulting state where applicable.
    - If no interest is supplied, retain a clear neutral example.
    - Do not force an analogy when the interest does not map accurately to the
      concept. Prefer a correct neutral explanation over a misleading analogy.
    - Ensure the personalized scenario affects lecture_lines, animations,
      and visual_plan.visual_description, not only metadata.
    - If the interest is Basketball and the topic is graph traversal, for
      example, use a valid basketball-related network such as players connected
      by actual passes or teammates connected by a defined relationship.
      Nodes must be players and edges must represent the stated relationship;
      physical proximity alone must never imply an edge. Explain the real
      graph/queue/stack operation alongside the basketball scenario.
    - Resolve ambiguous interest labels consistently. Interpret "football"
      as association football (soccer) unless the learner explicitly specifies
      American football. Never mix terminology from the two sports.
    - Keep graph relationships structural: a player being physically nearby
      does not mean two nodes are adjacent; adjacency must be represented by
      an explicit connection/edge.
    - Do not let a story analogy replace the canonical technical explanation.
    - Carry forward useful skill_connection details from the outline when they
      genuinely help explain the concept; do not invent learner skills.

    ## TECHNICAL CORRECTNESS CHECK
    - Preserve the formal definition and required assumptions of every concept.
    - Do not overstate algorithm guarantees. For example, BFS gives a
      minimum-edge-count path in an unweighted graph; it is not a general
      shortest-path algorithm for weighted graphs.
    - If a scenario cannot accurately represent a concept, use a neutral
      technical visualization for that line instead of forcing the analogy.
    - Before returning JSON, check that the narration does not contain a
      technically false or oversimplified claim.

    ## LEVEL- AND SKILL-AWARE STORYBOARD
    - Beginner: introduce one idea at a time, explain prerequisites, and avoid
      unexplained technical terminology.
    - Intermediate: balance conceptual explanations with relevant applications.
    - Advanced: include deeper technical details and more challenging examples
      where appropriate.
    - Use existing learner skills as prior-knowledge bridges only when relevant.
      Do not assume skills that were not listed.
    - Adapt the actual narration and animation descriptions to the learner level,
      skills, and topic. The video should remain visually clear for every learner.

    IMPORTANT:
    Personalization must affect the actual lecture content
    and animation descriptions, not just the writing style.
    """
    # Add reference image guidance
    if reference_image_path:
        base_prompt += f"""

    ## Reference Image Available
    A reference image has been provided to assist with designing the animations for this concept.

    ### How to Use the Reference Image:
    - Examine the visual elements, diagrams, layouts, and representations shown in the image
    - Use the image to inspire and guide your animation design, especially for the KEY SECTIONS
    - Focus on recreating the visual concepts using Manim objects (shapes, text, mathematical expressions)
    - Pay attention to how information is organized spatially in the image
    - If the image shows mathematical diagrams, design animations that build similar visualizations step by step
    - Use the image to identify which sections should have more detailed/complex animations
    - DO NOT reference the image directly in animations - instead recreate the concepts with Manim code
    
    ### Priority:
    - Give extra attention to sections that can benefit most from the visual concepts shown in the reference image
    """

    base_prompt += """
    ## Storyboard Requirements
    
    ### Content Structure
    - Create EXACTLY 8 lecture lines per section.
    - Each lecture line should contain 12-20 words.
    - Every lecture line must correspond to exactly one animation.
    - Do not introduce the next section's concept until the current concept is completely explained.
    - The last lecture line should be only a transition sentence to the next section.
    - Animation steps must closely correspond to lecture points.
    - Do not apply any animation to lecture lines except for changing the color of corresponding line when its related animation is presented.
    - STRICT ONE-TO-ONE ALIGNMENT: animations[i] must depict the action,
      concept, and state change described by lecture_lines[i]. Do not swap
      actions between adjacent lines.
    - Check operation verbs carefully: "enqueue" must show insertion at the
      rear of a queue; "dequeue" must show removal from the front;
      "push" must show insertion onto the stack top; "pop" must show removal
      from the stack top. Never show the opposite operation.
    - If a narration line describes a state change, the matching animation
      must show that same state change in that same step.
    - The final transition line must have a transition animation, not an
      animation that starts teaching the next section.

    ### Continuity Rules
    - Every section must answer one complete teaching objective.
    - The first lecture line should briefly connect to the previous section.
    - The final lecture line should only introduce curiosity for the next section.
    - Never begin explaining the next section before the transition.

    ### Visual Design and Professional Presentation
    - Use a clean, consistent visual language across the complete video.
    - Background may be dark, but use a restrained coordinated palette with
      strong contrast; avoid using many unrelated bright colors.
    - IMPORTANT: Provide hexadecimal codes for colors.
    - Establish visual hierarchy: one section heading, a focused diagram,
      and only the labels needed to understand it.
    - Keep diagrams spacious, balanced, and centered in the visual region.
    - Prefer one meaningful visual per lecture line over crowded collages.
    - Use consistent naming, color meaning, line weight, and shape style
      throughout the section and across related sections.
    - All on-screen labels must be short, readable, and directly attached
      to the relevant visual element without covering it.
    - Avoid decorative text, oversized single words, unnecessary boxes,
      repeated headings, and visual clutter.
    - Use transitions to reveal a diagram progressively; remove obsolete
      objects before introducing a new unrelated diagram.
    - Provide hexadecimal colors for key elements and preserve contrast.

    ### Animation Effects
    - Basic Animations: Appearance, movement, color changes, fade in/out, scaling.
    - Emphasis Effects: Flashing, color changes, bolding to highlight key knowledge points.

    ### Visual Planning (MANDATORY, PER LECTURE LINE)
    For every lecture line and its matching animation, select exactly ONE primary visual type:
    - "manim": Use for equations, matrices, graphs, algorithms, abstract relationships, timelines, flow diagrams, and precise step-by-step technical explanations.
    - "blender": Use for concepts that genuinely benefit from spatial 3D scenes, realistic physical mechanisms, anatomy, machines, environments, or camera movement around 3D objects.
    - "real_image": Use when an authentic photograph/reference image is more informative than a generated object, such as real hardware, devices, infrastructure, products, places, or real-world case studies.

    Selection rules:
    - Choose the simplest visual method that teaches the concept accurately. Do not choose Blender just because it looks impressive.
    - Prefer Manim for mathematical precision and abstract/computational logic.
    - Prefer real_image for identifiable real-world objects and places. Never describe a generic shape as a substitute for a real photograph when the actual object matters.
    - Prefer Blender for physical depth, spatial structure, mechanisms, or realistic 3D demonstrations that a still photograph cannot explain.
    - Do not request a photograph for an abstract idea that is better explained with a diagram.
    - The visual plan is metadata for downstream renderers. Keep the existing "animations" field as plain strings for backward compatibility.
    - Each visual_plan entry must map to the same-index lecture line and animation. Use 1-based lecture_line_index.
    - visual_plan[i] must describe the exact visual action for lecture_lines[i]
      and animations[i], not a neighboring step or a later consequence.
    - Verify that lecture_lines, animations, and visual_plan have equal lengths.
      There must be exactly one visual_plan entry for every lecture line.
    - Check sequence-sensitive operations explicitly (for example queue
      insertion/removal and stack push/pop) so their order is not reversed.
    - For real_image, provide a precise asset_search_query describing the real subject and view. Avoid generic queries such as "technology".
    - For blender, provide a concrete blender_scene_description including subject, environment, camera/view, and action.
    - For manim, set asset_search_query and blender_scene_description to empty strings.
    - Include a short reason explaining why that visual type is the best teaching choice.

    ### Constraints
    - Avoid coordinate axes unless absolutely necessary.
    - Focus visuals on concepts that are difficult to grasp from lecture lines alone.
    - Ensure that all visuals are accurate, relevant, and easy to understand.
    - Do not use external assets inside Manim code at storyboard stage. Real-image requests belong in visual_plan metadata for the later asset pipeline.

    MUST output the storyboard design in JSON format:
    {{
        "sections": [
            {{
                "id": "section_1",
                "title": "Sec 1: Section Title",
                "personalization": {
                    "interest_used": "Learner interest or empty string",
                    "scenario": "Short description of the interest-based scenario",
                    "analogy_mapping": "Scenario-to-concept mapping"
                },
                "lecture_lines": ["Lecture line 1", "Lecture line 2", ...],
                "animations": [
                    "Animation step 1: ...",
                    "Animation step 2: ...",
                    ...
                ],
                "visual_plan": [
                    {
                        "lecture_line_index": 1,
                        "visual_type": "manim",
                        "visual_description": "What the learner should see",
                        "asset_search_query": "",
                        "blender_scene_description": "",
                        "reason": "Why this visual type best explains this line"
                    }
                ]
            }},
            ...
        ]
    }}
    """

    return base_prompt


def get_prompt_download_assets(storyboard_data):
    return f"""
Analyze this educational video storyboard and identify at most 4 different ESSENTIAL visual elements that MUST be represented with downloadable icons/images (not manually drawn shapes).

Content:
{storyboard_data}

Selection Criteria:
1. Only choose elements that appear in **introduction** or **application** sections, and that are:
   - Real-world, recognizable physical objects
   - Visually distinctive enough that a generic shape would not be sufficient
   - Concrete, not abstract concepts
2. Prioritize: specific animals, characters, vehicles, tools, devices, landmarks, everyday objects
3. IGNORE and NEVER include:
   - Abstract concepts (e.g., justice, communication)
   - Symbols or icons for ideas (e.g., letters, formulas, diagrams, trees in data structure)
   - Geometric shapes, arrows, or math-related visuals
   - Any object composed entirely of basic shapes without unique visual identity

Output format:
- Output ONLY the object keywords, each keyword must be one word, one per line, all lowercase, no numbering, no extra text.
"""


def get_prompt_place_assets(asset_mapping, animations_structure):
    return f"""
You need to enhance only the animations by incorporating downloaded assets where appropriate.

Asset list:
{asset_mapping}

Current Animations Data:
{animations_structure}

Instructions:
- For each animation, determine if any downloaded assets should be incorporated.
- Only choose the most relevant asset for the animation step that needs.
- Insert the **abstract path** of asset in the form: [Asset: XXX].
- CAN ONLY use the assets in **THE FIRST and THE LAST** sections.
- Keep the same structure: return an array with section_index, section_id, and enhanced animations.
- Only modify the animation descriptions to include asset references.
- Do not change section_index or section_id.

Return only the enhanced animations data as valid JSON array:
"""
