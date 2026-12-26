import random,sys
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from ancestry_task import AncestryTask
from genealogy.ancestor_connections import AncestralPathFinder
from genealogy.kinship import KinshipIndex,select_connection_catalog
from genealogy.analysis_worker import relationship_catalog
from gedcom.model import GedcomDocument,Person,Family
from test_all_relationship_paths import alternate_document
from test_relationship_view import window
from test_ancestry_tabs import wait_until


def test_best_path_combination_matches_exhaustive_rank():
    rng=random.Random(741)
    for _ in range(25):
        parents={str(n):tuple(sorted(rng.sample([str(p) for p in range(n)],min(n,2)))) for n in range(9)}
        finder=AncestralPathFinder(parents,('6','7','8'))
        for root in ('0','1','2'):
            expected=min(finder.combinations(root),key=lambda ps:(sum(len(p)-1 for p in ps),max(len(p)-1 for p in ps),ps),default=None)
            assert finder.best_combination(root)==expected


def dense_document():
    doc=GedcomDocument()
    def family(child,parents):
        for pid in (child,*parents):doc.people.setdefault(pid,Person(pid,name=pid))
        doc.families[child]=Family(child,husband_xref=parents[0],wife_xref=parents[1] if len(parents)>1 else None,child_xrefs=[child])
    for n in range(11):
        family(f's{n}',(f'a{n}',f'b{n}'))
        family(f'a{n}',(f'c{n}',f'd{n}'))
        family(f'b{n}',(f'c{n}',f'd{n}'))
        family(f'c{n}',('R',));family(f'd{n}',('R',))
    return doc,tuple(f's{n}' for n in range(11))


def test_large_reduced_search_never_enumerates_matrix(monkeypatch):
    doc,starts=dense_document()
    index=KinshipIndex(doc)
    assert index.estimate_catalog_work(starts)==1001
    assert index.estimate_catalog_work(starts,500001)==500001
    def forbidden(*args):raise AssertionError('Exhaustive matrix must not be used')
    monkeypatch.setattr(AncestralPathFinder,'combinations',forbidden)
    result=relationship_catalog(doc,starts,True)
    assert len(result)==1 and len(result[0].paths)==11
    assert not set.intersection(*(set(p[:-1]) for p in result[0].paths))
    with pytest.raises(ValueError,match='Suchraum'):
        relationship_catalog(doc,starts,False)


def test_representative_catalog_matches_existing_small_view():
    doc=alternate_document()
    index=KinshipIndex(doc)
    full=select_connection_catalog(index.connection_catalog(('a','b')))
    reduced=select_connection_catalog(index.connection_catalog(('a','b'),representatives_only=True))
    assert [(e.ancestors,e.paths,e.offset) for e in full]==[(e.ancestors,e.paths,e.offset) for e in reduced]


def test_reduced_catalog_retains_distinct_co_parent_groups():
    doc=GedcomDocument()
    for key,parents,children in [('AB',('A','B'),['L1','L2']),('AC',('A','C'),['M1','M2']),
                                  ('a',('L1','M1'),['a']),('b',('L2','M2'),['b'])]:
        for pid in (*parents,*children):doc.people.setdefault(pid,Person(pid,name=pid))
        doc.families[key]=Family(key,husband_xref=parents[0],wife_xref=parents[1],child_xrefs=children)
    index=KinshipIndex(doc)
    full=select_connection_catalog(index.connection_catalog(('a','b')),paths_per_degree=None)
    reduced=select_connection_catalog(index.connection_catalog(('a','b'),representatives_only=True),paths_per_degree=None)
    assert {e.ancestors for e in full}=={('A',),('A','B'),('A','C')}
    assert [(e.ancestors,e.paths,e.offset) for e in full]==[(e.ancestors,e.paths,e.offset) for e in reduced]


@pytest.mark.parametrize('content',['','not json'])
def test_broken_error_record_retains_process_failure(window,monkeypatch,content):
    command="import sys,pathlib; print('ready',flush=True); sys.stdin.buffer.readline(); pathlib.Path(sys.argv[1],'error.json').write_text(sys.argv[2]); sys.exit(7)"
    monkeypatch.setattr(AncestryTask,'_command',lambda self,directory:(sys.executable,['-u','-c',command,str(directory),content]))
    task=AncestryTask({'kind':'summary','args':()},window)
    errors=[];task.failed.connect(errors.append);task.start()
    wait_until(lambda:task._done)
    assert len(errors)==1 and '7' in errors[0] and 'Expecting value' not in errors[0]


@pytest.mark.parametrize('point_size',[10,14])
def test_window_fits_short_screen_and_long_source_labels(window,point_size):
    w=window
    w.setFont(QFont('Arial',point_size))
    w.show();QTest.qWait(20)
    w.resize(1280,720);QTest.qWait(20)
    w.file_label.setText('C:/very long folder/'*50)
    w.summary_label.setText('Many selected people and statistics '*100)
    w.kinship_connection_counter.setText('Keine Verbindung innerhalb der Ansichtsgrenzen')
    for tab in range(w.relationship_tabs.count()):
        w.relationship_tabs.setCurrentIndex(tab);QTest.qWait(20)
        assert w.minimumHeight()<=720 and w.height()<=720
        assert w.minimumWidth()<=1280
    splitter = w.search_relationship_splitter
    minimum, maximum = splitter.getRange(1)
    assert maximum - minimum > 100
    handle = splitter.handle(1)
    for target, narrowed_panel in (
        (minimum + 25, w.search_panel),
        (maximum - 25, w.relationship_group),
    ):
        pos = handle.rect().center()
        QTest.mousePress(handle, Qt.LeftButton, pos=pos)
        QTest.mouseMove(handle, pos + QPoint(0, target - handle.y()))
        QTest.mouseRelease(handle, Qt.LeftButton, pos=handle.rect().center())
        QTest.qWait(20)
        assert abs(handle.y() - target) < 5
        assert narrowed_panel.content_scroll.verticalScrollBar().maximum() > 0


def test_background_reduced_full_guard_and_recovery(window):
    w=window
    doc,starts=dense_document()
    w._apply_document(doc,None,list(starts))
    w.kinship_all_checkbox.setChecked(True)
    w.show_kinship_path.setChecked(True)
    key=tuple(sorted(starts))
    wait_until(lambda:key in w._kinship_catalog_cache or key in w._kinship_catalog_errors)
    assert key not in w._kinship_catalog_errors
    assert w._kinship_catalog_modes[key] and len(w._kinship_catalog_cache[key])==1
    w.kinship_matrix_checkbox.setChecked(True)
    wait_until(lambda:key in w._kinship_catalog_errors)
    assert 'Suchraum' in w._kinship_catalog_errors[key]
    w.kinship_matrix_checkbox.setChecked(False)
    wait_until(lambda:key in w._kinship_catalog_cache)
    assert key not in w._kinship_catalog_errors and w._kinship_catalog_modes[key]
