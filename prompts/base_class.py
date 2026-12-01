base_class = """
class TeachingScene(Scene):
    SAFE_MARGIN = 0.45

    # Left side is reserved for lecture text.
    TEXT_WIDTH = config.frame_width * 0.34

    # Right side is reserved for animations.
    VISUAL_WIDTH = config.frame_width * 0.52

    def setup_layout(self, title_text, lecture_lines):
        self.camera.background_color = "#000000"

        # ============================================================
        # TITLE
        # ============================================================
        self.title = Text(
            str(title_text),
            font_size=30,
            color=WHITE,
            weight=BOLD,
        )
        title_max_width = config.frame_width - 2 * self.SAFE_MARGIN
        if self.title.width > title_max_width:
            self.title.scale(title_max_width / self.title.width)
        self.title.to_edge(UP, buff=0.35)
        self.add(self.title)

        # ============================================================
        # LAYOUT ANCHORS
        # ============================================================
        self.left_anchor = LEFT * (
            config.frame_width / 2
            - self.TEXT_WIDTH / 2
            - self.SAFE_MARGIN
        )

        self.visual_anchor = RIGHT * (
            config.frame_width * 0.22
        )

        # ============================================================
        # 6 x 6 VISUAL GRID
        # ============================================================
        self.grid = {}

        rows = ["A", "B", "C", "D", "E", "F"]
        cols = ["1", "2", "3", "4", "5", "6"]

        # Keep the first visual row below the animation-heading band.
        # The heading itself is centered over the right-side visual region.
        start_x = 1.6
        start_y = 1.55

        dx = 0.82
        dy = 0.82

        for i, row in enumerate(rows):
            for j, col in enumerate(cols):
                self.grid[f"{row}{col}"] = np.array(
                    [
                        start_x + j * dx,
                        start_y - i * dy,
                        0,
                    ]
                )

        # Center point of the complete right-side visual grid.
        self.visual_center_x = start_x + (len(cols) - 1) * dx / 2

        # Store visual objects that have already been positioned.
        self.visual_objects = []

        # Current lecture caption and optional animation heading.
        self.caption = None
        self.animation_heading = None


    # ================================================================
    # ANIMATION HEADING
    # ================================================================
    def show_animation_heading(
        self,
        text,
        font_size=25,
        color=YELLOW,
    ):
        # Show a centered heading above the right-side animation area.
        # The main video title remains at the top of the frame. This heading
        # is restricted to the visual column, above the animation grid.
        if not text or not str(text).strip():
            return None

        heading = Text(
            str(text).strip(),
            font_size=font_size,
            color=color,
            weight=BOLD,
            font="Arial",
        )

        # Keep long headings inside the right-side visual column.
        max_width = config.frame_width * 0.46
        if heading.width > max_width:
            heading.scale(max_width / heading.width)

        heading.move_to(
            np.array([self.visual_center_x, 2.35, 0])
        )
        self._keep_inside_frame(heading)

        # Replace an earlier animation heading instead of stacking titles.
        if self.animation_heading is not None:
            self.remove(self.animation_heading)

        self.animation_heading = heading
        self.add(heading)
        return heading

    # ================================================================
    # LECTURE TEXT
    # ================================================================
    def show_caption(self, text):
        # Render narration captions in a fixed-size, left-aligned text area.
        import textwrap

        text = str(text).strip()
        if not text:
            return

        # A fixed font size prevents short lines from being enlarged to fill
        # the column. Wrapping is based on words, not proportional stretching.
        wrapped = textwrap.fill(text, width=34, break_long_words=False)
        caption = Paragraph(
            wrapped,
            font_size=24,
            color=WHITE,
            alignment="left",
            line_spacing=0.85,
        )

        max_width = self.TEXT_WIDTH
        if caption.width > max_width:
            caption.scale(max_width / caption.width)

        max_height = config.frame_height * 0.52
        if caption.height > max_height:
            caption.scale(max_height / caption.height)

        # Keep captions in a dedicated left column, below the main title.
        caption.move_to(np.array([self.left_anchor[0], 1.15, 0]))
        self._keep_inside_frame(caption)

        if self.caption is None:
            self.play(FadeIn(caption), run_time=0.25)
        else:
            self.play(ReplacementTransform(self.caption, caption), run_time=0.25)

        self.caption = caption

    # ================================================================
    # FRAME SAFETY
    # ================================================================
    def _keep_inside_frame(self, mobject):

        # Prevent an object from extending outside the visible frame.

        frame_left = -config.frame_width / 2 + self.SAFE_MARGIN
        frame_right = config.frame_width / 2 - self.SAFE_MARGIN

        frame_bottom = -config.frame_height / 2 + self.SAFE_MARGIN
        frame_top = config.frame_height / 2 - self.SAFE_MARGIN

        # Shrink oversized objects uniformly before attempting to reposition.
        available_width = frame_right - frame_left
        available_height = frame_top - frame_bottom
        if mobject.width > available_width or mobject.height > available_height:
            scale_factor = min(
                available_width / max(mobject.width, 1e-6),
                available_height / max(mobject.height, 1e-6),
                1.0,
            )
            mobject.scale(scale_factor)

        left = mobject.get_left()[0]
        right = mobject.get_right()[0]
        bottom = mobject.get_bottom()[1]
        top = mobject.get_top()[1]

        shift_x = 0
        shift_y = 0

        if left < frame_left:
            shift_x = frame_left - left

        elif right > frame_right:
            shift_x = frame_right - right

        if bottom < frame_bottom:
            shift_y = frame_bottom - bottom

        elif top > frame_top:
            shift_y = frame_top - top

        if shift_x != 0 or shift_y != 0:

            mobject.shift(
                RIGHT * shift_x
                + UP * shift_y
            )

        return mobject

    # ================================================================
    # OVERLAP CHECK
    # ================================================================
    def _has_visual_overlap(self, mobject):

        # Check whether the new object overlaps an already
        # positioned visual object.

        if not self.visual_objects:
            return False

        new_left = mobject.get_left()[0]
        new_right = mobject.get_right()[0]

        new_bottom = mobject.get_bottom()[1]
        new_top = mobject.get_top()[1]

        for existing in self.visual_objects:

            existing_left = existing.get_left()[0]
            existing_right = existing.get_right()[0]

            existing_bottom = existing.get_bottom()[1]
            existing_top = existing.get_top()[1]

            horizontal_overlap = (
                new_left < existing_right
                and new_right > existing_left
            )

            vertical_overlap = (
                new_bottom < existing_top
                and new_top > existing_bottom
            )

            if horizontal_overlap and vertical_overlap:
                return True

        return False

    # ================================================================
    # REGISTER VISUAL OBJECT
    # ================================================================
    def _register_visual_object(self, mobject):

        if mobject not in self.visual_objects:
            self.visual_objects.append(mobject)

        return mobject

    # ================================================================
    # GRID PLACEMENT
    # ================================================================
    def place_at_grid(
        self,
        mobject,
        grid_pos,
        scale_factor=1.0
    ):

        # Scale the object first.
        mobject.scale(scale_factor)

        # Move to requested grid location.
        mobject.move_to(
            self.grid[grid_pos]
        )

        # Keep the object visible.
        self._keep_inside_frame(mobject)

        # Register it for future overlap checking.
        self._register_visual_object(mobject)

        return mobject

    # ================================================================
    # AREA PLACEMENT
    # ================================================================
    def place_in_area(
        self,
        mobject,
        top_left,
        bottom_right,
        scale_factor=1.0
    ):

        tl = self.grid[top_left]
        br = self.grid[bottom_right]

        # Calculate center of requested grid region.
        center = (tl + br) / 2

        # Calculate maximum allowed dimensions.
        width = abs(
            br[0] - tl[0]
        ) + 0.75

        height = abs(
            tl[1] - br[1]
        ) + 0.75

        # Apply requested scale.
        mobject.scale(scale_factor)

        # ------------------------------------------------------------
        # Automatically shrink objects that are too wide.
        # ------------------------------------------------------------
        if mobject.width > width:

            mobject.scale(
                width / mobject.width
            )

        # ------------------------------------------------------------
        # Automatically shrink objects that are too tall.
        # ------------------------------------------------------------
        if mobject.height > height:

            mobject.scale(
                height / mobject.height
            )

        # Position in the requested region.
        mobject.move_to(center)

        # ------------------------------------------------------------
        # Keep the complete object inside the frame.
        # ------------------------------------------------------------
        self._keep_inside_frame(mobject)

        # Register object for overlap checking.
        self._register_visual_object(mobject)

        return mobject

    # ================================================================
    # SAFE TEXT CREATION
    # ================================================================
    def make_safe_text(
        self,
        text,
        max_width=3.5,
        font_size=24,
        color=WHITE
    ):

        # Wrap long text and preserve the requested font size.
        import textwrap
        wrapped = textwrap.fill(str(text), width=28, break_long_words=False)
        obj = Paragraph(
            wrapped,
            font_size=font_size,
            color=color,
            alignment="center",
        )

        # Shrink only when necessary; never enlarge short labels.
        if obj.width > max_width:
            obj.scale(max_width / obj.width)

        # Keep text inside the visible frame.
        self._keep_inside_frame(obj)

        return obj

    # ================================================================
    # SAFE LABEL
    # ================================================================
    def make_safe_label(
        self,
        text,
        reference_object,
        direction=DOWN,
        buff=0.15,
        font_size=20,
        color=WHITE
    ):

        label = Text(
            text,
            font_size=font_size,
            color=color
        )

        # If the label is too wide, shrink it.
        max_width = 2.4

        if label.width > max_width:

            label.scale(
                max_width / label.width
            )

        # Place label near its reference object.
        label.next_to(
            reference_object,
            direction,
            buff=buff
        )

        # Keep label visible.
        self._keep_inside_frame(label)

        return label
"""
