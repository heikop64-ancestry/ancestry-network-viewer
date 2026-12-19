"""Dependency-free SVG renderer for a completed layout geometry."""
from __future__ import annotations
from i18n import tr

import html
from pathlib import Path

from .layout_model import LayoutInput, LayoutResult
from .route_rendering import (SVG_BOX_BORDER_PT, SVG_START_BORDER_PT,
                              mrca_partner_segment_styles, mrca_route_edge_ids,
                              mrca_secondary_route_edge_ids,
                              partnership_route_segment_keys,
                              node_fill_color,
                              visible_connection_points, visible_route_segments)


def render_svg(layout: LayoutInput, geometry: LayoutResult, title: str | None = None, *, target_mm=None, margins_mm=None, monochrome: bool = False, fixed_strokes=None, print_title=None) -> str:
    """Render nodes and already-routed edges without performing layout work."""
    title = title if title is not None else (print_title.display_text if print_title else tr('Ahnen-Netz-Betrachter'))
    nodes = {node.xref: node for node in layout.nodes}
    rects = dict(geometry.node_rects)
    margin = 20.0
    segments = visible_route_segments(layout, geometry)
    highlighted_edge_ids = mrca_route_edge_ids(layout)
    secondary_mrca_edge_ids = mrca_secondary_route_edge_ids(layout)
    red_partner_segments, teal_partner_segments = mrca_partner_segment_styles(
        layout, geometry
    )
    partner_segments = partnership_route_segment_keys(layout, geometry)
    width = max(1.0, geometry.canvas_width + 2 * margin)
    height = max(1.0, max(geometry.canvas_height,
                          max((max(first.y, second.y) for _c, _d, first, second, _ids
                               in segments), default=0.0)) + 2 * margin)
    group_transform = None
    if target_mm is not None or margins_mm is not None or fixed_strokes is not None or print_title is not None:
        from .pdf_renderer import print_page
        page = print_page(layout, geometry, target_mm, margins_mm=margins_mm, fixed_strokes=fixed_strokes, print_title=print_title)
        dimensions = (f'width="{page.width_mm:.6f}mm" height="{page.height_mm:.6f}mm" '
                      f'viewBox="0 0 {page.width_pt} {page.height_pt}"')
        # Existing SVG coordinates include a logical 20-unit margin.
        tx = page.margins_pt[0] + page.ink_inset_pt - (page.left + margin) * page.scale
        ty = page.margins_pt[1] + page.ink_inset_pt - (page.top + margin) * page.scale
        group_transform = f'translate({tx:.12g} {ty:.12g}) scale({page.scale:.12g})'
    else:
        dimensions = f'width="{width:.1f}" height="{height:.1f}" viewBox="0 0 {width:.1f} {height:.1f}"'
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
        f'{dimensions}>',
        '<title>' + html.escape(title) + '</title>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    if group_transform is not None:
        parts.append(f'<g transform="{group_transform}">')
    parts.append('<g fill="none" stroke-linecap="round" stroke-linejoin="round">')
    for color, dashed, first, second, edge_ids in segments:
        segment_key = tuple(sorted((
            (round(first.x, 3), round(first.y, 3)),
            (round(second.x, 3), round(second.y, 3)),
        )))
        highlighted = bool(highlighted_edge_ids.intersection(edge_ids))
        secondary_mrca = bool(secondary_mrca_edge_ids.intersection(edge_ids))
        highlighted = highlighted or segment_key in red_partner_segments
        secondary_mrca = secondary_mrca or segment_key in teal_partner_segments
        if highlighted:
            color = layout.options.mrca_edge_color
        elif secondary_mrca:
            color = "#168b8b"
        if monochrome:
            color = "#000000"
        is_partner = segment_key in partner_segments
        base_width = (layout.options.partner_edge_width if is_partner
                      else layout.options.child_edge_width)
        stroke_width = (max(base_width, 3.4) if highlighted
                        else max(base_width, 2.2) if secondary_mrca
                        else base_width)
        if fixed_strokes is not None:
            stroke_width = page.logical_stroke('partner' if is_partner else 'child', base_width)
            stroke_width *= 2.0 if highlighted else 1.5 if secondary_mrca else 1.0
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        tooltip_parts = []
        for edge_id in edge_ids:
            edge = next(item for item in layout.edges if item.edge_id == edge_id)
            tooltip_parts.append(
                f"{edge.edge_id}: {edge.relationship_type}; {edge.family_xref}; "
                f"{' ; '.join(edge.provenance)}"
            )
        tooltip = html.escape(" | ".join(tooltip_parts))
        parts.append(
            f'<line x1="{first.x + margin:.2f}" y1="{first.y + margin:.2f}" '
            f'x2="{second.x + margin:.2f}" y2="{second.y + margin:.2f}" '
            f'stroke="{color}" stroke-width="{stroke_width}"{dash}>'
            f'<title>{tooltip}</title></line>'
        )
    branch_points = set(visible_connection_points(layout, geometry,
                                                  segments=segments))
    parts.append('</g>')
    for xref, rect in geometry.node_rects:
        node = nodes[xref]
        x, y = rect.x + margin, rect.y + margin
        fill = "#ffffff" if monochrome else node_fill_color(layout, node)
        stroke, stroke_width = ("#1f5a8a", SVG_START_BORDER_PT) if node.is_start else ("#526273", SVG_BOX_BORDER_PT)
        if fixed_strokes is not None:
            stroke_width = page.logical_stroke('start' if node.is_start else 'box', stroke_width)
        if monochrome:
            stroke = "#000000"
        text_color = "#000000" if monochrome else "#17212b"
        width_text = f'{stroke_width:.12g}' if fixed_strokes is not None else f'{stroke_width:.1f}'
        parts.append(f'<g><title>{html.escape(xref)}</title><rect x="{x:.2f}" y="{y:.2f}" '
                     f'width="{rect.width:.2f}" height="{rect.height:.2f}" rx="7" '
                     f'fill="{fill}" stroke="{stroke}" stroke-width="{width_text}"/>')
        lines = (node.label or xref).splitlines() or [xref]
        font_size = layout.options.font_size_pt
        line_height = 1.2 * font_size
        text_y = y + rect.height / 2.0 - (len(lines) - 1) * line_height / 2.0
        parts.append(f'<text x="{x + rect.width / 2.0:.2f}" y="{text_y:.2f}" '
                     'text-anchor="middle" dominant-baseline="middle" '
                     f'font-family="Arial,sans-serif" font-size="{font_size:.2f}" fill="{text_color}">')
        for index, line in enumerate(lines):
            dy = "0" if index == 0 else f"{line_height:.2f}"
            parts.append(f'<tspan x="{x + rect.width / 2.0:.2f}" dy="{dy}">{html.escape(line)}</tspan>')
        parts.append('</text></g>')
    # Draw junction/child dots last so the node border cannot mask them.
    point_radius = layout.options.junction_point_diameter / 2.0
    if fixed_strokes is not None:
        point_radius = page.logical_stroke('junction', layout.options.junction_point_diameter) / 2.0
    radius_text = f'{point_radius:.12g}' if fixed_strokes is not None else f'{point_radius:.2f}'
    for point in sorted(branch_points):
        parts.append(f'<circle cx="{point.x + margin:.2f}" '
                     f'cy="{point.y + margin:.2f}" r="{radius_text}" '
                     'fill="#000000" stroke="none"/>')
    if group_transform is not None:
        parts.append('</g>')
    if print_title is not None:
        t = page.title_geometry
        family = html.escape(t.title.family, quote=True)
        weight = "bold" if t.title.bold else "normal"
        parts.append(f'<text id="print-title" x="{t.baseline_x:.12g}" y="{t.baseline_y:.12g}" '
                     f'font-family="{family}" font-size="{t.title.font_pt:.12g}" '
                     f'font-weight="{weight}" fill="#000000" xml:space="preserve">')
        if len(t.lines) == 1:
            parts[-1] += html.escape(t.lines[0].text) + '</text>'
        else:
            # Explicit positions keep the same baselines and alignment as the PDF.
            # Do not insert XML indentation/newlines into the preserved text.
            parts[-1] += ''.join(
                f'<tspan x="{line.baseline_x:.12g}" y="{line.baseline_y:.12g}">'
                f'{html.escape(line.text)}</tspan>' for line in t.lines if line.text
            ) + '</text>'
    parts.append('</svg>')
    return "\n".join(parts)


def write_svg(path: str | Path, layout: LayoutInput, geometry: LayoutResult,
              title: str | None = None, *, target_mm=None, margins_mm=None, monochrome: bool = False, fixed_strokes=None, print_title=None) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(render_svg(layout, geometry, title, target_mm=target_mm, margins_mm=margins_mm, monochrome=monochrome, fixed_strokes=fixed_strokes, print_title=print_title), encoding="utf-8")
    return destination
