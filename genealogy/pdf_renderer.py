"""PDF renderer using the same geometry as the GUI and SVG output."""
from __future__ import annotations
from i18n import tr

from pathlib import Path
from dataclasses import dataclass, replace
import math

from PySide6.QtCore import QRectF, QSizeF, QMarginsF, Qt, QPointF
from PySide6.QtGui import QColor, QPageSize, QPageLayout, QPainter, QPdfWriter, QPen, QBrush, QFont, QFontMetricsF

from .layout_model import LayoutInput, LayoutResult
from .person_typography import reference_font, FONT_REFERENCE_PIXELS
from .route_rendering import (PDF_BOX_BORDER_PT, PDF_START_BORDER_PT,
                              SVG_BOX_BORDER_PT, SVG_START_BORDER_PT,
                              mrca_partner_segment_styles, mrca_route_edge_ids,
                              mrca_secondary_route_edge_ids,
                              partnership_route_segment_keys,
                              node_fill_color,
                              visible_connection_points, visible_route_segments)


MM_PER_PT = 25.4 / 72.0
PDF_MAX_PT = 14400.0
DEFAULT_PRINT_MARGINS_MM = (25.0, 25.0, 25.0, 25.0)  # left, top, right, bottom


@dataclass(frozen=True)
class FixedPrintStrokes:
    """Physical print sizes in mm; independent of the drawing scale."""
    child: float = 0.25
    partner: float = 0.25
    box: float = 0.18
    start: float = 0.30
    junction: float = 0.80

    def __post_init__(self):
        if not all(math.isfinite(v) and v > 0 for v in
                   (self.child, self.partner, self.box, self.start, self.junction)):
            raise ValueError(tr('Druck-Linienbreiten und Punktdurchmesser müssen positiv sein.'))

    @property
    def max_ink_mm(self):
        # Include the 2x MRCA highlight, and all other printed strokes/dots.
        return max(2 * self.child, 2 * self.partner, self.box, self.start, self.junction)


@dataclass(frozen=True)
class PrintTitle:
    """Text block in physical print points, positioned inside the margins."""
    text: str
    family: str = "Arial"
    font_pt: float = 36.0
    x_percent: float = 50.0
    y_percent: float = 0.0
    bold: bool = True
    alignment: str = "center"

    @property
    def lines(self):
        return tuple(line.strip() for line in
                     self.text.replace('\r\n', '\n').replace('\r', '\n').replace('::', '\n').split('\n'))

    @property
    def display_text(self):
        return '\n'.join(self.lines)

    def __post_init__(self):
        if not any(self.lines):
            raise ValueError(tr('Bitte einen Titel eingeben.'))
        if self.alignment not in ('center', 'left'):
            raise ValueError(tr('Ungültige Titelausrichtung.'))
        if not math.isfinite(self.font_pt) or self.font_pt <= 0:
            raise ValueError(tr('Die Titelschrift muss eine positive Größe haben.'))
        if not all(math.isfinite(v) and 0 <= v <= 100 for v in (self.x_percent, self.y_percent)):
            raise ValueError(tr('Die Titelposition muss zwischen 0 und 100 % liegen.'))


def title_reference_font(title: PrintTitle):
    font = QFont(title.family)
    font.setPixelSize(FONT_REFERENCE_PIXELS)
    font.setBold(title.bold)
    return font


@dataclass(frozen=True)
class TitleLine:
    text: str
    baseline_x: float
    baseline_y: float


@dataclass(frozen=True)
class TitleGeometry:
    title: PrintTitle
    x: float
    y: float
    width: float
    height: float
    baseline_x: float
    baseline_y: float
    lines: tuple[TitleLine, ...]


@dataclass(frozen=True)
class PrintPage:
    left: float
    top: float
    width_pt: float
    height_pt: float
    scale: float
    font_pt: float
    margins_pt: tuple[float, float, float, float]
    fixed_strokes: FixedPrintStrokes | None = None
    ink_inset_pt: float = 0.0
    title_geometry: TitleGeometry | None = None

    def logical_stroke(self, key, nominal_pt):
        if self.fixed_strokes is None:
            return nominal_pt
        return getattr(self.fixed_strokes, key) / (self.scale * MM_PER_PT)

    @property
    def usable_width_mm(self):
        return (self.width_pt - self.margins_pt[0] - self.margins_pt[2]) * MM_PER_PT

    @property
    def usable_height_mm(self):
        return (self.height_pt - self.margins_pt[1] - self.margins_pt[3]) * MM_PER_PT

    @property
    def width_mm(self):
        return self.width_pt * MM_PER_PT

    @property
    def height_mm(self):
        return self.height_pt * MM_PER_PT

    @property
    def font_mm(self):
        return self.font_pt * MM_PER_PT

    def stroke_mm(self, nominal_pt):
        """Physical width/diameter at 100% print size."""
        return nominal_pt * self.scale * MM_PER_PT


def place_print_title(page: PrintPage, title: PrintTitle) -> PrintPage:
    metrics = QFontMetricsF(title_reference_font(title))
    factor = title.font_pt / FONT_REFERENCE_PIXELS
    line_spacing = max(metrics.lineSpacing(), metrics.height()) * factor
    measured = []
    top = -metrics.ascent() * factor
    bottom = metrics.descent() * factor
    for index, line in enumerate(title.lines):
        bounds = metrics.boundingRect(line)
        left = min(0.0, bounds.left()) * factor
        right = max(metrics.horizontalAdvance(line), bounds.right()) * factor
        offset = index * line_spacing
        top = min(top, offset + bounds.top() * factor)
        bottom = max(bottom, offset + max(metrics.descent(), bounds.bottom()) * factor)
        measured.append((line, left, right, offset))
    width = max(right - left for _, left, right, _ in measured)
    height = bottom - top
    available_w = page.usable_width_mm / MM_PER_PT - width
    available_h = page.usable_height_mm / MM_PER_PT - height
    if min(available_w, available_h) < 0:
        raise ValueError(tr('Der Titel passt nicht in die Druckfläche. Bitte Schrift verkleinern oder Text kürzen.'))
    x = page.margins_pt[0] + available_w * title.x_percent / 100
    y = page.margins_pt[1] + available_h * title.y_percent / 100
    lines = tuple(TitleLine(line,
                            x + ((width - (right - left)) / 2 if title.alignment == 'center' else 0) - left,
                            y - top + offset)
                  for line, left, right, offset in measured)
    return replace(page, title_geometry=TitleGeometry(title, x, y, width, height,
                                                     lines[0].baseline_x, lines[0].baseline_y, lines))


def title_overlaps_layout(layout: LayoutInput, geometry: LayoutResult, page: PrintPage, *,
                          segments=None, points=None) -> bool:
    """Conservatively check the title's text envelope against visible printed ink."""
    t = page.title_geometry
    if t is None:
        return False
    scale = page.scale
    x = page.left + (t.x - page.margins_pt[0] - page.ink_inset_pt) / scale
    y = page.top + (t.y - page.margins_pt[1] - page.ink_inset_pt) / scale
    rect = QRectF(x, y, t.width / scale, t.height / scale)
    padding = (page.fixed_strokes.max_ink_mm / (2 * MM_PER_PT * scale)
               if page.fixed_strokes else max(3.4, layout.options.child_edge_width,
                   layout.options.partner_edge_width, layout.options.junction_point_diameter) / 2)
    rect = rect.adjusted(-padding, -padding, padding, padding)
    if any(rect.intersects(QRectF(r.x, r.y, r.width, r.height)) for _, r in geometry.node_rects):
        return True
    if segments is None:
        segments = visible_route_segments(layout, geometry)
    for _, _, a, b, _ in segments:
        box = QRectF(QPointF(a.x, a.y), QPointF(b.x, b.y)).normalized()
        if rect.intersects(box.adjusted(-0.001, -0.001, 0.001, 0.001)):
            return True
    if points is None:
        points = visible_connection_points(layout, geometry, segments=segments)
    return any(rect.contains(QPointF(p.x, p.y)) for p in points)


def print_stroke_sizes(layout: LayoutInput, page: PrintPage) -> dict[str, float]:
    """Nominal (non-highlighted) line widths and dot sizes after print scaling."""
    if page.fixed_strokes is not None:
        f = page.fixed_strokes
        return {'child': f.child, 'partner': f.partner, 'box_pdf': f.box,
                'start_pdf': f.start, 'box_svg': f.box, 'start_svg': f.start,
                'junction': f.junction}
    return {name: page.stroke_mm(value) for name, value in (
        ('child', layout.options.child_edge_width),
        ('partner', layout.options.partner_edge_width),
        ('box_pdf', PDF_BOX_BORDER_PT),
        ('start_pdf', PDF_START_BORDER_PT),
        ('box_svg', SVG_BOX_BORDER_PT),
        ('start_svg', SVG_START_BORDER_PT),
        ('junction', layout.options.junction_point_diameter),
    )}


def print_page(layout: LayoutInput, geometry: LayoutResult,
               target_mm: tuple[float, float] | None = None, *,
               margins_mm: tuple[float, float, float, float] | None = None,
               fixed_strokes: FixedPrintStrokes | None = None,
               print_title: PrintTitle | None = None) -> PrintPage:
    """One shared measurement for the UI and the actual PDF writer."""
    if fixed_strokes is not None and margins_mm is None:
        margins_mm = DEFAULT_PRINT_MARGINS_MM
    segments = visible_route_segments(layout, geometry)
    points = visible_connection_points(layout, geometry, segments=segments)
    padding = max(layout.options.child_edge_width, layout.options.partner_edge_width,
                  3.4 if margins_mm is not None else 3.0, layout.options.junction_point_diameter) / 2.0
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
    if margins_mm is not None:
        if len(margins_mm) != 4 or not all(math.isfinite(v) and v >= 0 for v in margins_mm):
            raise ValueError(tr('Druckränder müssen nichtnegative Abmessungen haben.'))
        margins = tuple(v / MM_PER_PT for v in margins_mm)
        # Fixed physical strokes need a non-scaling inset at each page edge.
        ink_inset = fixed_strokes.max_ink_mm / (2 * MM_PER_PT) if fixed_strokes else 0.0
        horizontal = margins[0] + margins[2] + 2 * ink_inset
        vertical = margins[1] + margins[3] + 2 * ink_inset
        content_width = max(1.0, max(xs) - left)
        content_height = max(1.0, max(ys) - top)
        limit_w = limit_h = PDF_MAX_PT
        if target_mm is not None:
            if not all(math.isfinite(v) and v > 0 for v in target_mm):
                raise ValueError(tr('Druckformat muss positive Abmessungen haben.'))
            limit_w, limit_h = (min(PDF_MAX_PT, math.floor(v / MM_PER_PT)) for v in target_mm)
        if limit_w <= horizontal or limit_h <= vertical:
            raise ValueError(tr('Die Druckränder sind zu groß für das gewählte Druckformat.'))
        scale = min((limit_w - horizontal) / content_width,
                    (limit_h - vertical) / content_height)
        if target_mm is None:
            scale = min(1.0, scale)
        page = PrintPage(left, top,
                         min(limit_w, math.ceil(content_width * scale + horizontal)),
                         min(limit_h, math.ceil(content_height * scale + vertical)),
                         scale, layout.options.font_size_pt * scale, margins, fixed_strokes, ink_inset)
        return place_print_title(page, print_title) if print_title is not None else page

    # The genealogy is one continuous drawing, so export it to one custom
    # page rather than splitting it into tiles. PDF 1.4 viewers commonly cap
    # page coordinates at 14,400 pt. Uniformly scale larger vector drawings.
    page_width = max(100.0, max(xs) - left + 40.0)
    page_height = max(100.0, max(ys) - top + 40.0)
    maximum_scale = PDF_MAX_PT / max(page_width, page_height)
    if target_mm is None:
        scale = min(1.0, maximum_scale)
    else:
        width_mm, height_mm = target_mm
        if not all(math.isfinite(v) and v > 0 for v in target_mm):
            raise ValueError(tr('Druckformat muss positive Abmessungen haben.'))
        # QPdfWriter stores integer-point page dimensions. Round the allowed
        # envelope down so a plotter's maximum width is never exceeded.
        scale = min(math.floor(width_mm / MM_PER_PT) / page_width,
                    math.floor(height_mm / MM_PER_PT) / page_height, maximum_scale)
    page = PrintPage(left, top, math.floor(page_width * scale + 0.5),
                     math.floor(page_height * scale + 0.5),
                     scale, layout.options.font_size_pt * scale, (20.0 * scale,) * 4)
    return place_print_title(page, print_title) if print_title is not None else page


def write_pdf(path: str | Path, layout: LayoutInput, geometry: LayoutResult,
              title: str | None = None, *, target_mm: tuple[float, float] | None = None,
              margins_mm: tuple[float, float, float, float] | None = None,
              monochrome: bool = False, fixed_strokes: FixedPrintStrokes | None = None,
              print_title: PrintTitle | None = None) -> Path:
    page = print_page(layout, geometry, target_mm, margins_mm=margins_mm, fixed_strokes=fixed_strokes, print_title=print_title)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(destination))
    writer.setTitle(title if title is not None else (print_title.display_text if print_title else tr('Ahnen-Netz-Betrachter')))
    writer.setCreator(tr('Ahnen-Netz-Betrachter'))
    writer.setResolution(72)
    segments = visible_route_segments(layout, geometry)
    highlighted_edge_ids = mrca_route_edge_ids(layout)
    secondary_mrca_edge_ids = mrca_secondary_route_edge_ids(layout)
    red_partner_segments, teal_partner_segments = mrca_partner_segment_styles(layout, geometry)
    partner_segments = partnership_route_segment_keys(layout, geometry)
    points = visible_connection_points(layout, geometry, segments=segments)
    writer.setPageSize(QPageSize(QSizeF(page.width_pt, page.height_pt), QPageSize.Point,
                                 '', QPageSize.ExactMatch))
    writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Point)
    painter = QPainter(writer)
    painter.setRenderHint(QPainter.Antialiasing)
    nodes = {node.xref: node for node in layout.nodes}
    rects = dict(geometry.node_rects)
    painter.save()
    painter.translate(page.margins_pt[0] + page.ink_inset_pt,
                      page.margins_pt[1] + page.ink_inset_pt)
    painter.scale(page.scale, page.scale)
    painter.translate(-page.left, -page.top)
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
        if fixed_strokes is not None:
            line_width = page.logical_stroke('partner' if is_partner else 'child', base_width)
            line_width *= 2.0 if highlighted else 1.5 if secondary_mrca else 1.0
        pen = QPen(QColor("#000000" if monochrome else line_color), line_width)
        if dashed:
            pen.setStyle(Qt.DashLine)
        painter.setPen(pen)
        painter.drawLine(first.x, first.y, second.x, second.y)
    font = reference_font()
    font_scale = layout.options.font_size_pt / FONT_REFERENCE_PIXELS
    for xref, rect in geometry.node_rects:
        node = nodes[xref]
        box = (rect.x, rect.y, rect.width, rect.height)
        painter.setPen(QPen(QColor("#000000" if monochrome else "#1f5a8a" if node.is_start else "#526273"),
                            page.logical_stroke('start' if node.is_start else 'box',
                                                PDF_START_BORDER_PT if node.is_start else PDF_BOX_BORDER_PT)))
        painter.setBrush(QBrush(QColor("#ffffff" if monochrome else node_fill_color(layout, node))))
        painter.drawRoundedRect(*box, 7.0, 7.0)
        painter.setPen(QPen(QColor("#000000" if monochrome else "#17212b")))
        # A fixed reference font plus a fractional transform avoids rounding
        # the nominal font size to integer device pixels at 72 dpi.
        painter.save()
        painter.translate(rect.x, rect.y)
        painter.scale(font_scale, font_scale)
        painter.setFont(font)
        painter.drawText(QRectF(0, 0, rect.width / font_scale, rect.height / font_scale),
                         Qt.AlignCenter | Qt.TextWordWrap, node.label or xref)
        painter.restore()
    # Use the same target-port and branch markers as the preview/SVG.
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(QColor("#000000")))
    point_diameter = page.logical_stroke('junction', layout.options.junction_point_diameter)
    for point in points:
        radius = point_diameter / 2.0
        painter.drawEllipse(point.x - radius, point.y - radius,
                            point_diameter, point_diameter)
    painter.restore()
    if page.title_geometry is not None:
        t = page.title_geometry
        painter.save()
        factor = t.title.font_pt / FONT_REFERENCE_PIXELS
        painter.setFont(title_reference_font(t.title))
        painter.setPen(QPen(QColor("#000000")))
        for line in t.lines:
            if not line.text:
                continue
            painter.save()
            painter.translate(line.baseline_x, line.baseline_y)
            painter.scale(factor, factor)
            painter.drawText(QPointF(0, 0), line.text)
            painter.restore()
        painter.restore()
    painter.end()
    return destination
