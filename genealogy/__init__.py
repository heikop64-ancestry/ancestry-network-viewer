"""Genealogical graph calculations for the Ahnentafel Generator."""
from .relationships import (
    GenealogyPath, TraversalResult, biological_ancestors,
    biological_descendants, biological_parent_edges,
)
from .start_rules import (
    StartPersonRules, StartPersonResult, CalculationResult,
    calculate_start_person, calculate_multiple_start_persons,
)
from .siblings import (
    PartnerEdge, SiblingSettings, SiblingProvenance, SiblingStartResult,
    SiblingCalculationResult, calculate_siblings,
)
from .side_lines import SideLineSettings, SideLineProvenance, SideLineResult, calculate_side_lines
from .mrca import (MRCASettings, MRCAConnection, MRCAPairResult, MRCAResult,
                   calculate_mrca, calculate_mrca_for_starts,
                   calculate_mrca_from_traversals)
from .layout_model import (
    LayoutEdge, LayoutInput, LayoutNode, LayoutOptions, LayoutPoint,
    LayoutProfile, LayoutRect, LayoutResult, LayoutRoute,
)
from .layout_adapter import build_layout_input
from .layout_engine import layout_graph
from .svg_renderer import render_svg, write_svg
from .spouses import SpouseResult, calculate_spouses


def __getattr__(name):
    # Import the optional desktop PDF backend only when it is requested.
    if name == "write_pdf":
        from .pdf_renderer import write_pdf
        globals()[name] = write_pdf
        return write_pdf
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "GenealogyPath", "TraversalResult", "biological_ancestors",
    "biological_descendants", "biological_parent_edges",
    "StartPersonRules", "StartPersonResult", "CalculationResult",
    "calculate_start_person", "calculate_multiple_start_persons",
    "PartnerEdge", "SiblingSettings", "SiblingProvenance",
    "SiblingStartResult", "SiblingCalculationResult", "calculate_siblings",
    "SideLineSettings", "SideLineProvenance", "SideLineResult", "calculate_side_lines",
    "MRCASettings", "MRCAConnection", "MRCAPairResult", "MRCAResult", "calculate_mrca",
    "calculate_mrca_for_starts", "calculate_mrca_from_traversals",
    "LayoutEdge", "LayoutInput", "LayoutNode", "LayoutOptions", "LayoutPoint",
    "LayoutProfile", "LayoutRect", "LayoutResult", "LayoutRoute",
    "build_layout_input", "layout_graph",
    "render_svg", "write_svg", "write_pdf",
    "SpouseResult", "calculate_spouses",
]
