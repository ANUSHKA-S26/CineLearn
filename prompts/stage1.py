def get_prompt1_outline(
    knowledge_point,
    duration=5,
    reference_image_path=None,
    learner_profile=None
):
    base_prompt = f"""
    You are an expert instructional designer. Create a logically ordered,
    step-by-step teaching outline for a clear educational video.

    Knowledge Point: {knowledge_point}
    Total Duration: {duration} minutes
    """

    profile = learner_profile or {}
    level = profile.get("level", "intermediate")
    skills = profile.get("skills", [])
    interests = profile.get("interests", [])

    base_prompt += f"""

    ## LEARNER PERSONALIZATION

    Learner Level: {level}
    Existing Skills: {", ".join(skills) if skills else "Not provided"}
    Personal Interests: {", ".join(interests) if interests else "Not provided"}

    Adapt the actual teaching content using only these learner details.

    ## LEVEL-BASED CONTENT DEPTH
    - Beginner: explain prerequisites and foundational terms before advanced ideas.
      Avoid unexplained jargon and use simple, accurate explanations.
    - Intermediate: assume foundational familiarity and emphasize conceptual
      understanding, relationships, and practical applications.
    - Advanced: include deeper technical reasoning, formal details, limitations,
      and more challenging applications where appropriate.
    Match the depth and prerequisite coverage to the selected learner level.

    ## SKILL-AWARE TEACHING
    - Use the learner's listed skills to identify relevant prior knowledge.
    - Connect a new concept to an existing skill only when the connection is
      technically meaningful and helps explain the topic.
    - Build on demonstrated or listed skills; do not assume mastery of skills
      that the learner did not provide.
    - If no skills are supplied, introduce the required prerequisites naturally.
    - Do not change the topic or omit essential concepts because of the skill list.

    ## INTEREST-DRIVEN TEACHING (MANDATORY WHEN AN INTEREST IS PROVIDED)
    - Treat the learner's interest as the CONTEXT for teaching, not as a
      decorative example added after a generic explanation.
    - First identify one coherent, technically valid real-world scenario from
      the learner's interest. Reuse that same scenario across the outline so
      the lesson feels like one connected story.
    - For every section where the interest can accurately explain the concept,
      make the interest-based scenario the main worked example. Do not default
      to generic cities, people A/B/C, books, or unrelated examples.
    - Each such section must include a concrete scenario with named entities,
      relationships, actions, and an outcome. Explain how the scenario maps
      to the technical concept.
    - For sections where the interest is not a sound analogy (for example,
      a formal definition or complexity proof), keep the canonical explanation
      but connect it briefly to the same scenario where appropriate.
    - Do not merely mention the interest in a title, opening sentence, or
      background. It must help explain the concept itself.
    - Explain the actual technical concept explicitly; the analogy must support,
      not replace or distort, the canonical explanation.
    - Validate that entities, relationships, sequence, constraints, and outcomes
      in each analogy accurately map to the technical concept.
    - If no interests are supplied, use neutral, topic-relevant examples.
    - Resolve ambiguous interests consistently. For example, interpret
      "football" as association football unless the learner specifies otherwise.
    - In each section's interest_based_scenario and analogy_mapping fields,
      describe the concrete scenario and explicitly map it to the concept.

    ## TECHNICAL ACCURACY
    - Preserve canonical definitions, assumptions, complexity, and limitations.
    - Never overstate what an algorithm, model, or method guarantees.
    - State the real technical relationship explicitly before or immediately
      after introducing a personalized analogy.

    For each section, include:
    - "interest_based_scenario": a relevant interest-based scenario, or an empty
      string when no suitable analogy is available.
    - "analogy_mapping": a factually accurate mapping from scenario elements
      to the technical concepts.
    - "skill_connection": a short explanation of any relevant existing skill
      used as a bridge, or an empty string when none is appropriate.
    """

    if reference_image_path:
        base_prompt += f"""

    ## Reference Image Available
    A reference image related to this knowledge point is available.
    Examine its concepts and diagrams and use relevant visual ideas when
    designing the outline. Do not let the image replace a complete explanation.
    """

    base_prompt += f"""

    Output valid JSON only, using this structure:

    {{
        "topic": "Topic Name",
        "target_audience": "Target Audience",
        "sections": [
            {{
                "id": "section_1",
                "title": "Section Title",
                "content": "Description of section content",
                "example": "Example",
                "interest_based_scenario": "Interest-grounded scenario or empty string",
                "analogy_mapping": "Scenario-to-technical-concept mapping",
                "skill_connection": "Relevant existing skill connection or empty string"
            }}
        ]
    }}

    Requirements:
    1. The total duration should be around {duration} minutes.
    2. Sections must follow a logical and progressive order.
    3. Create exactly 8 sections for a 6-minute lecture.
    4. Each section should cover one complete idea and be suitable for animation.
    5. Introduce required prerequisites before complex concepts.
    6. Match the actual depth and explanations to the learner's level.
    7. Use existing skills only when they genuinely help explain the topic.
    8. When an interest is supplied, use it as the main teaching context in
       every section where it maps accurately; avoid generic examples there.
    9. Keep the topic itself generic. Adapt examples to the supplied learner
       interest rather than hard-coding any particular domain.
    10. Output valid JSON only.
    """

    return base_prompt
