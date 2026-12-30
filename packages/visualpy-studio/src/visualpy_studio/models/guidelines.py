"""Smart snapping, OS HIG margin matching, and 4-way container-relative guidelines engine."""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QRect
from visualpy.hig import OSHigProfile
from visualpy.schema import LayoutProps


@dataclass(frozen=True)
class GuideLine:
    """A single visual guide line rendered by the canvas overlay."""

    x1: int
    y1: int
    x2: int
    y2: int
    kind: str  # "edge" | "hig_edge" | "hig_spacing" | "center" | "align"
    side: str  # "left" | "right" | "top" | "bottom" | "h_center" | "v_center" | "sibling"
    label: str = ""
    is_hig_match: bool = False


@dataclass
class RelativeGuideResult:
    """Computed snapped rectangle, 4-way distances, visual guides, and inferred anchors."""

    snapped_rect: QRect
    dist_left: int
    dist_right: int
    dist_top: int
    dist_bottom: int
    hig_left: bool = False
    hig_right: bool = False
    hig_top: bool = False
    hig_bottom: bool = False
    snapped_h_center: bool = False
    snapped_v_center: bool = False
    lines: list[GuideLine] = field(default_factory=list)


def _ranges_overlap(a1: int, a2: int, b1: int, b2: int, pad: int = 8) -> bool:
    return not (a2 + pad < b1 or b2 + pad < a1)


def compute_relative_guides(
    proposed_rect: QRect,
    container_rect: QRect,
    hig: OSHigProfile,
    *,
    is_window_root: bool = True,
    sibling_rects: list[QRect] | None = None,
    snap_enabled: bool = True,
    snap_threshold: int = 6,
    resize_handle: str | None = None,
) -> RelativeGuideResult:
    """Snap proposed_rect against OS HIG margins, centerlines, and siblings, and emit guides."""
    siblings = sibling_rects or []
    hig_margin = hig.window_margin if is_window_root else hig.container_margin
    hig_gap = hig.control_spacing

    cx0 = container_rect.left()
    cy0 = container_rect.top()
    cx1 = container_rect.right()
    cy1 = container_rect.bottom()
    cw = max(1, container_rect.width())
    ch = max(1, container_rect.height())

    rect = QRect(proposed_rect)
    # Clamp minimum dimensions
    if rect.width() < 20:
        rect.setWidth(20)
    if rect.height() < 20:
        rect.setHeight(20)

    if resize_handle is None:
        # Clamp move inside container bounds (keeping widget accessible)
        max_x = max(cx0, cx0 + cw - rect.width())
        max_y = max(cy0, cy0 + ch - rect.height())
        rx = max(cx0, min(rect.x(), max_x))
        ry = max(cy0, min(rect.y(), max_y))
        rect.moveTo(rx, ry)

        if snap_enabled:
            # --- Horizontal snap candidates: (delta_abs, priority, new_x) ---
            # Lower priority wins on tie: 0 = HIG margin, 1 = HIG sibling gap, 2 = center, 3 = align
            h_candidates: list[tuple[int, int, int]] = []
            w = rect.width()

            # 1. Left & Right OS HIG margins
            target_left_hig = cx0 + hig_margin
            h_candidates.append((abs(rect.x() - target_left_hig), 0, target_left_hig))

            target_right_hig = cx0 + cw - hig_margin - w
            h_candidates.append((abs(rect.x() - target_right_hig), 0, target_right_hig))

            # 2. Container horizontal center
            target_h_center = cx0 + (cw - w) // 2
            h_candidates.append((abs(rect.x() - target_h_center), 2, target_h_center))

            # 3. Sibling HIG spacing & edge alignments
            for sib in siblings:
                if _ranges_overlap(rect.top(), rect.bottom(), sib.top(), sib.bottom()):
                    # To the right of sibling by hig_gap
                    tx_r = sib.right() + 1 + hig_gap
                    h_candidates.append((abs(rect.x() - tx_r), 1, tx_r))
                    # To the left of sibling by hig_gap
                    tx_l = sib.left() - hig_gap - w
                    h_candidates.append((abs(rect.x() - tx_l), 1, tx_l))
                # Edge alignments (left-to-left, right-to-right, center-to-center)
                h_candidates.append((abs(rect.x() - sib.left()), 3, sib.left()))
                tx_rr = sib.right() - w + 1
                h_candidates.append((abs(rect.x() - tx_rr), 3, tx_rr))
                tx_cc = sib.center().x() - w // 2
                h_candidates.append((abs(rect.x() - tx_cc), 3, tx_cc))

            valid_h = [c for c in h_candidates if c[0] <= snap_threshold]
            if valid_h:
                valid_h.sort(key=lambda c: (c[0], c[1]))
                snapped_x = max(cx0, min(valid_h[0][2], max_x))
                rect.moveLeft(snapped_x)

            # --- Vertical snap candidates ---
            v_candidates: list[tuple[int, int, int]] = []
            h = rect.height()

            target_top_hig = cy0 + hig_margin
            v_candidates.append((abs(rect.y() - target_top_hig), 0, target_top_hig))

            target_bottom_hig = cy0 + ch - hig_margin - h
            v_candidates.append((abs(rect.y() - target_bottom_hig), 0, target_bottom_hig))

            target_v_center = cy0 + (ch - h) // 2
            v_candidates.append((abs(rect.y() - target_v_center), 2, target_v_center))

            for sib in siblings:
                if _ranges_overlap(rect.left(), rect.right(), sib.left(), sib.right()):
                    ty_b = sib.bottom() + 1 + hig_gap
                    v_candidates.append((abs(rect.y() - ty_b), 1, ty_b))
                    ty_t = sib.top() - hig_gap - h
                    v_candidates.append((abs(rect.y() - ty_t), 1, ty_t))
                v_candidates.append((abs(rect.y() - sib.top()), 3, sib.top()))
                ty_bb = sib.bottom() - h + 1
                v_candidates.append((abs(rect.y() - ty_bb), 3, ty_bb))
                ty_cc = sib.center().y() - h // 2
                v_candidates.append((abs(rect.y() - ty_cc), 3, ty_cc))

            valid_v = [c for c in v_candidates if c[0] <= snap_threshold]
            if valid_v:
                valid_v.sort(key=lambda c: (c[0], c[1]))
                snapped_y = max(cy0, min(valid_v[0][2], max_y))
                rect.moveTop(snapped_y)
    else:
        # Resize mode: snap the active edge(s) being dragged to OS HIG margins / siblings
        if snap_enabled:
            if "w" in resize_handle:
                t_left = cx0 + hig_margin
                if abs(rect.left() - t_left) <= snap_threshold and rect.right() - t_left >= 20:
                    rect.setLeft(t_left)
            if "e" in resize_handle:
                t_right = cx1 - hig_margin
                if abs(rect.right() - t_right) <= snap_threshold and t_right - rect.left() >= 20:
                    rect.setRight(t_right)
            if "n" in resize_handle:
                t_top = cy0 + hig_margin
                if abs(rect.top() - t_top) <= snap_threshold and rect.bottom() - t_top >= 20:
                    rect.setTop(t_top)
            if "s" in resize_handle:
                t_bottom = cy1 - hig_margin
                if abs(rect.bottom() - t_bottom) <= snap_threshold and t_bottom - rect.top() >= 20:
                    rect.setBottom(t_bottom)

        # Keep resized rect inside container
        if rect.left() < cx0:
            rect.setLeft(cx0)
        if rect.top() < cy0:
            rect.setTop(cy0)
        if rect.right() > cx1:
            rect.setRight(cx1)
        if rect.bottom() > cy1:
            rect.setBottom(cy1)

    # Compute exact 4-way edge distances
    dist_left = max(0, rect.left() - cx0)
    dist_right = max(0, cx1 - rect.right())
    dist_top = max(0, rect.top() - cy0)
    dist_bottom = max(0, cy1 - rect.bottom())

    hig_left = dist_left == hig_margin
    hig_right = dist_right == hig_margin
    hig_top = dist_top == hig_margin
    hig_bottom = dist_bottom == hig_margin

    expected_h_center = cx0 + (cw - rect.width()) // 2
    expected_v_center = cy0 + (ch - rect.height()) // 2
    snapped_h_center = abs(rect.x() - expected_h_center) <= 1
    snapped_v_center = abs(rect.y() - expected_v_center) <= 1

    lines: list[GuideLine] = []
    mid_y = rect.center().y()
    mid_x = rect.center().x()

    # 4 primary container-edge distance guide lines (always shown during drag/resize!)
    lines.append(
        GuideLine(
            x1=cx0,
            y1=mid_y,
            x2=rect.left(),
            y2=mid_y,
            kind="hig_edge" if hig_left else "edge",
            side="left",
            label=f"{dist_left}px ✓" if hig_left else f"{dist_left}px",
            is_hig_match=hig_left,
        )
    )
    lines.append(
        GuideLine(
            x1=rect.right(),
            y1=mid_y,
            x2=cx1,
            y2=mid_y,
            kind="hig_edge" if hig_right else "edge",
            side="right",
            label=f"{dist_right}px ✓" if hig_right else f"{dist_right}px",
            is_hig_match=hig_right,
        )
    )
    lines.append(
        GuideLine(
            x1=mid_x,
            y1=cy0,
            x2=mid_x,
            y2=rect.top(),
            kind="hig_edge" if hig_top else "edge",
            side="top",
            label=f"{dist_top}px ✓" if hig_top else f"{dist_top}px",
            is_hig_match=hig_top,
        )
    )
    lines.append(
        GuideLine(
            x1=mid_x,
            y1=rect.bottom(),
            x2=mid_x,
            y2=cy1,
            kind="hig_edge" if hig_bottom else "edge",
            side="bottom",
            label=f"{dist_bottom}px ✓" if hig_bottom else f"{dist_bottom}px",
            is_hig_match=hig_bottom,
        )
    )

    # Centerlines when centered in container
    if snapped_h_center:
        ccx = container_rect.center().x()
        lines.append(
            GuideLine(
                x1=ccx,
                y1=cy0,
                x2=ccx,
                y2=cy1,
                kind="center",
                side="h_center",
                label="",
                is_hig_match=False,
            )
        )
    if snapped_v_center:
        ccy = container_rect.center().y()
        lines.append(
            GuideLine(
                x1=cx0,
                y1=ccy,
                x2=cx1,
                y2=ccy,
                kind="center",
                side="v_center",
                label="",
                is_hig_match=False,
            )
        )

    # Sibling HIG spacing & edge alignment guides
    for sib in siblings:
        if _ranges_overlap(rect.top(), rect.bottom(), sib.top(), sib.bottom(), pad=0):
            gap_r = rect.left() - (sib.right() + 1)
            gap_l = sib.left() - (rect.right() + 1)
            overlap_y = (max(rect.top(), sib.top()) + min(rect.bottom(), sib.bottom())) // 2
            if gap_r == hig_gap:
                lines.append(
                    GuideLine(
                        x1=sib.right() + 1,
                        y1=overlap_y,
                        x2=rect.left(),
                        y2=overlap_y,
                        kind="hig_spacing",
                        side="sibling",
                        label=f"{hig_gap}px ✓",
                        is_hig_match=True,
                    )
                )
            elif gap_l == hig_gap:
                lines.append(
                    GuideLine(
                        x1=rect.right() + 1,
                        y1=overlap_y,
                        x2=sib.left(),
                        y2=overlap_y,
                        kind="hig_spacing",
                        side="sibling",
                        label=f"{hig_gap}px ✓",
                        is_hig_match=True,
                    )
                )
        if _ranges_overlap(rect.left(), rect.right(), sib.left(), sib.right(), pad=0):
            gap_b = rect.top() - (sib.bottom() + 1)
            gap_t = sib.top() - (rect.bottom() + 1)
            overlap_x = (max(rect.left(), sib.left()) + min(rect.right(), sib.right())) // 2
            if gap_b == hig_gap:
                lines.append(
                    GuideLine(
                        x1=overlap_x,
                        y1=sib.bottom() + 1,
                        x2=overlap_x,
                        y2=rect.top(),
                        kind="hig_spacing",
                        side="sibling",
                        label=f"{hig_gap}px ✓",
                        is_hig_match=True,
                    )
                )
            elif gap_t == hig_gap:
                lines.append(
                    GuideLine(
                        x1=overlap_x,
                        y1=rect.bottom() + 1,
                        x2=overlap_x,
                        y2=sib.top(),
                        kind="hig_spacing",
                        side="sibling",
                        label=f"{hig_gap}px ✓",
                        is_hig_match=True,
                    )
                )

        # Crisp sibling edge alignment lines
        if rect.left() == sib.left():
            lines.append(
                GuideLine(
                    x1=rect.left(),
                    y1=min(rect.top(), sib.top()),
                    x2=rect.left(),
                    y2=max(rect.bottom(), sib.bottom()),
                    kind="align",
                    side="sibling",
                )
            )
        if rect.right() == sib.right():
            lines.append(
                GuideLine(
                    x1=rect.right(),
                    y1=min(rect.top(), sib.top()),
                    x2=rect.right(),
                    y2=max(rect.bottom(), sib.bottom()),
                    kind="align",
                    side="sibling",
                )
            )
        if rect.top() == sib.top():
            lines.append(
                GuideLine(
                    x1=min(rect.left(), sib.left()),
                    y1=rect.top(),
                    x2=max(rect.right(), sib.right()),
                    y2=rect.top(),
                    kind="align",
                    side="sibling",
                )
            )
        if rect.bottom() == sib.bottom():
            lines.append(
                GuideLine(
                    x1=min(rect.left(), sib.left()),
                    y1=rect.bottom(),
                    x2=max(rect.right(), sib.right()),
                    y2=rect.bottom(),
                    kind="align",
                    side="sibling",
                )
            )

    return RelativeGuideResult(
        snapped_rect=rect,
        dist_left=dist_left,
        dist_right=dist_right,
        dist_top=dist_top,
        dist_bottom=dist_bottom,
        hig_left=hig_left,
        hig_right=hig_right,
        hig_top=hig_top,
        hig_bottom=hig_bottom,
        snapped_h_center=snapped_h_center,
        snapped_v_center=snapped_v_center,
        lines=lines,
    )


def apply_guide_result_to_layout(
    layout: LayoutProps,
    guide: RelativeGuideResult,
    *,
    preserve_stretch: bool = True,
    is_new_drop: bool = False,
    resized: bool = False,
) -> None:
    """Update LayoutProps anchors and margins from a finalized RelativeGuideResult."""
    layout.margin_left = guide.dist_left
    layout.margin_right = guide.dist_right
    layout.margin_top = guide.dist_top
    layout.margin_bottom = guide.dist_bottom
    layout.offset_x = 0
    layout.offset_y = 0

    was_h_stretch = preserve_stretch and layout.anchor_left and layout.anchor_right
    was_v_stretch = preserve_stretch and layout.anchor_top and layout.anchor_bottom

    # Horizontal anchoring
    if (is_new_drop and layout.width_mode == "fill") or (
        was_h_stretch and not resized
    ) or (guide.hig_left and guide.hig_right):
        layout.anchor_left = True
        layout.anchor_right = True
        layout.anchor_h_center = False
    elif guide.snapped_h_center and not resized:
        layout.anchor_left = False
        layout.anchor_right = False
        layout.anchor_h_center = True
    elif guide.dist_right < guide.dist_left:
        layout.anchor_left = False
        layout.anchor_right = True
        layout.anchor_h_center = False
    else:
        layout.anchor_left = True
        layout.anchor_right = False
        layout.anchor_h_center = False

    # Vertical anchoring
    if (is_new_drop and layout.height_mode == "fill") or (
        was_v_stretch and not resized
    ) or (guide.hig_top and guide.hig_bottom):
        layout.anchor_top = True
        layout.anchor_bottom = True
        layout.anchor_v_center = False
    elif guide.snapped_v_center and not resized:
        layout.anchor_top = False
        layout.anchor_bottom = False
        layout.anchor_v_center = True
    elif guide.dist_bottom < guide.dist_top:
        layout.anchor_top = False
        layout.anchor_bottom = True
        layout.anchor_v_center = False
    else:
        layout.anchor_top = True
        layout.anchor_bottom = False
        layout.anchor_v_center = False

    if resized:
        if not (layout.anchor_left and layout.anchor_right):
            layout.width_mode = "fixed"
            layout.fixed_width = max(20, guide.snapped_rect.width())
        if not (layout.anchor_top and layout.anchor_bottom):
            layout.height_mode = "fixed"
            layout.fixed_height = max(20, guide.snapped_rect.height())
