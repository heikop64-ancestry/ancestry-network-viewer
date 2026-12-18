import os,re
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSize
from PySide6.QtPdf import QPdfDocument
from genealogy.pdf_renderer import write_pdf
from genealogy.layout_model import LayoutInput,LayoutNode,LayoutOptions,LayoutRect,LayoutResult
from test_relationship_view import window


@pytest.mark.parametrize('width,height',[(31129,7040),(7040,31129),(40000,40000),(600,400)])
def test_single_page_pdf_contains_all_corners_and_uses_compatible_dimensions(window,tmp_path,width,height):
    app=QApplication.instance() or QApplication([])
    nodes=tuple(LayoutNode(pid,pid,is_start=True) for pid in ('UPPERLEFT','UPPERRIGHT','LOWERLEFT','LOWERRIGHT'))
    # Include negative coordinates and drawing outside the reported canvas.
    rects=tuple((node.xref,LayoutRect(x,y,180,60)) for node,(x,y) in zip(nodes,
        [(-50,-60),(width-180,-60),(-50,height-60),(width-180,height-60)]))
    layout=LayoutInput(nodes,(),LayoutOptions(engine='family_grid'))
    result=LayoutResult(rects,(),width-100,height-100)
    target=write_pdf(tmp_path/'corners.pdf',layout,result)
    assert len(re.findall(rb'/Type\s*/Page\b',target.read_bytes()))==1
    reader=QPdfDocument();assert reader.load(str(target))==QPdfDocument.Error.None_
    size=reader.pagePointSize(0)
    assert max(size.width(),size.height())<=14400
    text=reader.getAllText(0).text()
    for node in nodes:assert node.label in text
    image=reader.render(0,QSize(1600,max(100,int(1600*size.height()/size.width()))))
    assert not image.isNull()
    padding=max(layout.options.junction_point_diameter,3)/2
    left,top=-50-padding,-60-padding
    logical_width=width+padding-left+40
    logical_height=height+padding-top+40
    scale=min(1.,14400/max(logical_width,logical_height))
    for _,rect in rects:
        # Sample inside each box, away from its centred text and outline.
        x=round((rect.x+20+20-left)*scale*image.width()/size.width())
        y=round((rect.y+15+20-top)*scale*image.height()/size.height())
        assert any(image.pixelColor(a,b).red()<245 for a in range(max(0,x-1),min(image.width(),x+2))
                   for b in range(max(0,y-1),min(image.height(),y+2)))
    reader.close()
