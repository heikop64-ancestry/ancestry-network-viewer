"""PDF renderer using the same geometry as the GUI and SVG output."""
from __future__ import annotations
from i18n import tr

from pathlib import Path

from PySide6.QtCore import QSizeF, QMarginsF, Qt
from PySide6.QtGui import QColor, QFont, QPageSize, QPageLayout, QPainter, QPdfWriter, QPen, QBrush

from .layout_model import LayoutInput, LayoutResult
from .route_rendering import (mrca_partner_segment_styles, mrca_route_edge_ids,
                              mrca_secondary_route_edge_ids,
                              partnership_route_segment_keys,
                              node_fill_color,
                              visible_connection_points, visible_route_segments)


def write_pdf(path: str | Path, layout: LayoutInput, geometry: LayoutResult,
              title: str | None = None) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(destination))
    writer.setTitle(title if title is not None else tr('Ahnen-Netz-Betrachter'))
    writer.setCreator(tr('Ahnen-Netz-Betrachter'))
    writer.setResolution(72)
    segments = visible_route_segments(layout, geometry)
    highlighted_edge_ids = mrca_route_edge_ids(layout)
    secondary_mrca_edge_ids = mrca_secondary_route_edge_ids(layout)
    red_partner_segments, teal_partner_segments = mrca_partner_segment_styles(
        layout, geometry
    )
    partner_segments = partnership_route_segment_keys(layout, geometry)
    points = visible_connection_points(layout, geometry, segments=segments)
    padding = max(layout.options.child_edge_width, layout.options.partner_edge_width,
                  3.0, layout.options.junction_point_diameter) / 2.0
    xs = [0.0, geometry.canvas_width]
    ys = [0.0, geometry.canvas_height]
    for _xref, rect in geometry.node_rects:
        xs.extend((rect.x - padding, rect.x + rect.width + padding))
        ys.extend((rect.y - padding, rect.y + rect.height + padding))
    for _color, _dashed, first, second, _ids in segments:
        xs.extend((first.x - padding, first.x + padding, second.x - padding, second.x + padding))
        ys.extend((first.y - padding, first.y + padding, second.y - padding, second.y + padding))
    for point in points:
        xs.extend((point.x - padding, point.x + padding))
        ys.extend((point.y - padding, point.y + padding))
    left, top = min(xs), min(ys)
    # The genealogy is one continuous drawing, so export it to one custom
    # page rather than splitting it into tiles. PDF 1.4 viewers commonly cap
    # page coordinates at 14,400 pt. Uniformly scale larger vector drawings.
    page_width = max(100.0, max(xs) - left + 40.0)
    page_height = max(100.0, max(ys) - top + 40.0)
    scale = min(1.0, 14400.0 / max(page_width, page_height))
    writer.setPageSize(QPageSize(QSizeF(page_width * scale, page_height * scale), QPageSize.Point))
    writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Point)
    painter = QPainter(writer)
    painter.setRenderHint(QPainter.Antialiasing)
    nodes = {node.xref: node for node in layout.nodes}
    rects = dict(geometry.node_rects)
    margin = 20.0
    painter.save()
    painter.scale(scale, scale)
    painter.translate(margin - left, margin - top)
    for color, dashed, first, second, edge_ids in segments:
        segment_key = tuple(sorted((
            (round(first.x, 3), round(first.y, 3)),
            (round(second.x, 3), round(second.y, 3)),
        )))
        highlighted = bool(highlighted_edge_ids.intersection(edge_ids))
        secondary_mrca = bool(secondary_mrca_edge_ids.intersection(edge_ids))
        highlighted = highlighted or segment_key in red_partner_segments
        secondary_mrca = secondary_mrca or segment_key in teal_partner_segments
        line_color = (layout.options.mrca_edge_color if highlighted
                      else "#168b8b" if secondary_mrca else color)
        is_partner = segment_key in partner_segments
        base_width = (layout.options.partner_edge_width if is_partner
                      else layout.options.child_edge_width)
        line_width = (max(base_width, 3.0) if highlighted
                      else max(base_width, 2.0) if secondary_mrca
                      else base_width)
        pen = QPen(QColor(line_color), line_width)
        if dashed:
            pen.setStyle(Qt.DashLine)
        painter.setPen(pen)
        painter.drawLine(first.x, first.y, second.x, second.y)
    for xref, rect in geometry.node_rects:
        node = nodes[xref]
        box = (rect.x, rect.y, rect.width, rect.height)
        painter.setPen(QPen(QColor("#1f5a8a" if node.is_start else "#526273"), 1.5 if node.is_start else 0.8))
        painter.setBrush(QBrush(QColor(node_fill_color(layout, node))))
        painter.drawRoundedRect(*box, 7.0, 7.0)
        painter.setPen(QPen(QColor("#17212b")))
        font = QFont("Arial")
        font.setPointSizeF(9.0 * layout.options.node_scale)
        painter.setFont(font)
        painter.drawText(*box, Qt.AlignCenter | Qt.TextWordWrap, node.label or xref)
    # Use the same target-port and branch markers as the preview/SVG.
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(QColor("#000000")))
    point_diameter = layout.options.junction_point_diameter
    for point in points:
        radius = point_diameter / 2.0
        painter.drawEllipse(point.x - radius, point.y - radius,
                            point_diameter, point_diameter)
    painter.restore()
    painter.end()
    return destination
