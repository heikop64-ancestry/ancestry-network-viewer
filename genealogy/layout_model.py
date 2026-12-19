"""Immutable, genealogy-neutral input and output types for tree layout."""
from __future__ import annotations
from i18n import tr

from dataclasses import dataclass, field
import math
from typing import Literal

RelationshipType = Literal[
    "biological_parent_child", "adoptive_parent_child",
    "social_parent_child", "marriage", "partnership", "other",
]
LayoutEngineName = Literal[
    "family_grid", "family_grid_fast"
]


@dataclass(frozen=True, order=True)
class LayoutNode:
    xref: str
    label: str
    is_start: bool = False
    # Signed generation observations are metadata, not a layout filter.
    generations: tuple[tuple[str, int], ...] = ()
    # Explicit project/user-confirmed groups; names alone do not imply a line.
    name_line_ids: tuple[str, ...] = ()
    male_line_ids: tuple[str, ...] = ()
    # Layout-only time hints. Estimated values are never GEDCOM facts and
    # must not be shown as dates to the user.
    layout_year: int | None = None
    layout_year_estimated: bool = False
    # GEDCOM SEX is retained for display styling only (F/M/U).
    sex: str = "U"
    additional_partner: bool = False
    is_mrca: bool = False


@dataclass(frozen=True, order=True)
class LayoutEdge:
    edge_id: str
    source_xref: str
    target_xref: str
    relationship_type: RelationshipType
    family_xref: str = ""
    parent_role: str = ""
    provenance: tuple[str, ...] = ()


@dataclass(frozen=True)
class LayoutProfile:
    """Relative optimization weights; zero disables an objective."""

    compactness: float = 1.0
    crossing_minimization: float = 1.0
    keep_name_line_together: float = 1.0
    keep_male_line_together: float = 1.0
    width_minimization: float = 1.0

    def __post_init__(self) -> None:
        for name, value in self.as_weights():
            if not math.isfinite(value) or value < 0:
                raise ValueError(tr('Layoutgewicht {0} darf nicht negativ sein', f'{name}'))

    def as_weights(self) -> tuple[tuple[str, float], ...]:
        return (
            ("compactness", self.compactness),
            ("crossing_minimization", self.crossing_minimization),
            ("keep_name_line_together", self.keep_name_line_together),
            ("keep_male_line_together", self.keep_male_line_together),
            ("width_minimization", self.width_minimization),
        )


@dataclass(frozen=True)
class LayoutOptions:
    allow_short_diagonal_branches: bool = False
    profile: LayoutProfile = field(default_factory=LayoutProfile)
    horizontal_gap: float = 24.0
    vertical_gap: float = 48.0
    vertical_object_clearance: float = 12.0
    parallel_line_spacing: float = 8.0
    minimum_generation_gap: float = 14.0
    maximum_generation_gap: float = 40.0
    dash_unmarried_partnerships: bool = False
    highlight_mrca_connections: bool = False
    debug_info: bool = False
    engine: LayoutEngineName = "family_grid"
    node_scale: float = 1.0
    child_edge_color: str = "#607487"
    child_edge_width: float = 1.4
    partner_edge_color: str = "#7b5aa6"
    partner_edge_width: float = 1.4
    mrca_edge_color: str = "#d00000"
    start_node_fill: str = "#dceafa"
    female_node_fill: str = "#f4f6f8"
    male_node_fill: str = "#f4f6f8"
    neutral_node_fill: str = "#f4f6f8"
    junction_point_diameter: float = 4.4
    adjacent_extra_partners: bool = False
    mrca_node_fill: str = "#fff2cc"
    indexed_routing: bool = False
    font_ratio: float = 1.0

    @property
    def font_size_pt(self) -> float:
        return 9.0 * self.node_scale * self.font_ratio

    def __post_init__(self) -> None:
        if self.engine not in {
            "family_grid", "family_grid_fast"
        }:
            raise ValueError(tr('Unbekannte Layout-Engine'))
        for name, value in (
            ("horizontal_gap", self.horizontal_gap),
            ("vertical_gap", self.vertical_gap),
            ("vertical_object_clearance", self.vertical_object_clearance),
            ("parallel_line_spacing", self.parallel_line_spacing),
            ("minimum_generation_gap", self.minimum_generation_gap),
            ("maximum_generation_gap", self.maximum_generation_gap),
            ("node_scale", self.node_scale),
            ("child_edge_width", self.child_edge_width),
            ("partner_edge_width", self.partner_edge_width),
            ("junction_point_diameter", self.junction_point_diameter),
        ):
            if not math.isfinite(value) or value < 0 or (
                    name in {"horizontal_gap", "vertical_gap"} and value == 0):
                raise ValueError(tr('Layoutabstand {0} ist ungültig', f'{name}'))
        if self.minimum_generation_gap > self.maximum_generation_gap:
            raise ValueError(tr('Minimaler Generationenabstand darf den maximalen nicht überschreiten'))
        if not 0.5 <= self.node_scale <= 3.0:
            raise ValueError(tr('Knotengröße muss zwischen 0,5 und 3,0 liegen'))
        if not math.isfinite(self.font_ratio) or not 0.5 <= self.font_ratio <= 2.0:
            raise ValueError(tr('Schriftfaktor muss zwischen 0,5 und 2,0 liegen'))
        if not 1.0 <= self.junction_point_diameter <= 20.0:
            raise ValueError(tr('Knotenpunktgröße muss zwischen 1 und 20 pt liegen'))
        for name in ("child_edge_color", "partner_edge_color", "mrca_edge_color",
                     "start_node_fill", "mrca_node_fill",
                     "female_node_fill", "male_node_fill", "neutral_node_fill"):
            value = getattr(self, name)
            if (not isinstance(value, str) or len(value) != 7 or value[0] != "#"
                    or any(char not in "0123456789abcdefABCDEF" for char in value[1:])):
                raise ValueError(tr('Ungültige Grafikfarbe {0}', f'{name}'))


@dataclass(frozen=True)
class LayoutInput:
    nodes: tuple[LayoutNode, ...]
    edges: tuple[LayoutEdge, ...]
    options: LayoutOptions = field(default_factory=LayoutOptions)

    def __post_init__(self) -> None:
        node_ids = [node.xref for node in self.nodes]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError(tr('LayoutInput enthält doppelte Personenknoten'))
        known = set(node_ids)
        if any(edge.source_xref not in known or edge.target_xref not in known
               for edge in self.edges):
            raise ValueError(tr('Layoutkante verweist auf einen unbekannten Knoten'))
        edge_ids = [edge.edge_id for edge in self.edges]
        if len(edge_ids) != len(set(edge_ids)):
            raise ValueError(tr('LayoutInput enthält doppelte Kanten-IDs'))


@dataclass(frozen=True, order=True)
class LayoutPoint:
    x: float
    y: float


@dataclass(frozen=True, order=True)
class LayoutFamilyJunction:
    """One shared visual join for a documented pair and its child branches."""

    family_xref: str
    relationship_type: str
    point: LayoutPoint
    child_lane_y: float
    parent_xrefs: tuple[str, ...] = ()
    child_xrefs: tuple[str, ...] = ()
    child_lane_blocked: bool = False


@dataclass(frozen=True, order=True)
class LayoutRect:
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True, order=True)
class LayoutRoute:
    edge_id: str
    points: tuple[LayoutPoint, ...]


@dataclass(frozen=True)
class LayoutResult:
    """Geometry references source IDs; it never owns or edits source results."""

    node_rects: tuple[tuple[str, LayoutRect], ...]
    routes: tuple[LayoutRoute, ...]
    canvas_width: float
    canvas_height: float
    diagnostics: tuple[str, ...] = ()
    family_junctions: tuple[LayoutFamilyJunction, ...] = ()
    marriage_points: tuple[LayoutPoint, ...] = ()
    # Optional canonical drawing geometry. When present, preview, SVG and PDF
    # consume these exact segments instead of rebuilding routes independently.
    visible_segments: tuple[tuple[str, bool, LayoutPoint, LayoutPoint,
                                  tuple[str, ...]], ...] = ()
    junction_points: tuple[LayoutPoint, ...] = ()
    # Wall-clock time of each routing pass, excluding person placement.
    # Runtime measurements are metadata, not part of geometry equality.
    routing_attempt_seconds: tuple[float, ...] = field(default=(), compare=False)

