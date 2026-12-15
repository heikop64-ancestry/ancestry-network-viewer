"""Embedded, cancellable cohort-group search with whole-group adoption."""
from PySide6.QtCore import Qt, QSignalBlocker, Signal, QEvent, QSize
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QComboBox, QCheckBox, QSpinBox, QPushButton, QTreeWidget, QTreeWidgetItem,
    QHeaderView, QSizePolicy, QStyledItemDelegate, QStyle, QStyleOptionButton,
    QStyleOptionViewItem)

from ancestry_task import AncestryTask
from genealogy.person_groups import PersonGroupSettings, cohort_birth_year
from genealogy.relative_search import MAX_DEGREE
from i18n import tr


class _GroupAdoptionDelegate(QStyledItemDelegate):
    """Native-looking buttons without allocating thousands of button widgets."""
    adopt=Signal(int)

    def _group(self,index):
        value=index.siblingAtColumn(0).data(Qt.UserRole)
        return value if not index.parent().isValid() and isinstance(value,int) and value>0 else None

    def _button_rect(self,option):
        return option.rect.adjusted(3,2,-3,-2)

    def paint(self,painter,option,index):
        if self._group(index) is None:
            super().paint(painter,option,index)
            return
        # Preserve the row background, but let only the button draw its caption.
        background=QStyleOptionViewItem(option)
        self.initStyleOption(background,index)
        background.text=''
        self.parent().style().drawControl(QStyle.CE_ItemViewItem,background,painter,self.parent())
        button=QStyleOptionButton()
        button.initFrom(self.parent())
        button.rect=self._button_rect(option)
        button.text=tr('Als Startpersonen übernehmen')
        button.state=QStyle.State_Raised | (option.state & (QStyle.State_Enabled|QStyle.State_Active|QStyle.State_HasFocus))
        self.parent().style().drawControl(QStyle.CE_PushButton,button,painter,self.parent())

    def sizeHint(self,option,index):
        hint=super().sizeHint(option,index)
        if self._group(index) is not None:
            button=QStyleOptionButton()
            button.initFrom(self.parent())
            button.text=tr('Als Startpersonen übernehmen')
            content=QSize(option.fontMetrics.horizontalAdvance(button.text)+20,
                          option.fontMetrics.height()+8)
            size=self.parent().style().sizeFromContents(QStyle.CT_PushButton,button,content,self.parent())
            hint.setWidth(max(hint.width(),size.width()+6))
            hint.setHeight(max(hint.height(),size.height()+4))
        return hint

    def editorEvent(self,event,model,option,index):
        group=self._group(index)
        if group is not None:
            if (event.type() in (QEvent.MouseButtonPress,QEvent.MouseButtonRelease)
                    and event.button()==Qt.LeftButton
                    and self._button_rect(option).contains(event.position().toPoint())):
                if event.type()==QEvent.MouseButtonRelease:self.adopt.emit(group)
                return True
        return super().editorEvent(event,model,option,index)


class PersonGroupPanel(QWidget):
    MODES=(('all','Alle'),('cousins','Cousins / Cousinen'),('avuncular','Onkel / Neffe'))

    def __init__(self, doc, person_details, adopt_members, parent=None, year_range=(1800,1900)):
        super().__init__(parent)
        self.doc=doc
        self.person_details=person_details
        self.adopt_members=adopt_members
        self._task=None
        self._tasks=set()
        self._token=0
        self._result=None
        self._result_settings=None
        self._member_lists={}
        self._restore_pid=None
        self._last_mode='all'
        self._all_blood=True
        self._message=('Geburtszeitraum und Gruppenkriterien wählen, dann Berechnen drücken.',())
        root=QVBoxLayout(self)
        root.setContentsMargins(0,4,0,0)
        self.description=QLabel()
        self.description.setWordWrap(True)
        root.addWidget(self.description)
        grid=QGridLayout()
        root.addLayout(grid)
        self.from_label=QLabel()
        self.to_label=QLabel()
        self.year_from=QSpinBox()
        self.year_to=QSpinBox()
        for field in (self.year_from,self.year_to):
            field.setRange(1,9999)
            field.setKeyboardTracking(False)
        self.year_from.setValue(year_range[0])
        self.year_to.setValue(year_range[1])
        grid.addWidget(self.from_label,0,0)
        grid.addWidget(self.year_from,0,1)
        grid.addWidget(self.to_label,0,2)
        grid.addWidget(self.year_to,0,3)
        self.mode_label=QLabel()
        self.mode=QComboBox()
        for value,caption in self.MODES:self.mode.addItem(tr(caption),value)
        self.only_blood=QCheckBox()
        self.only_blood.setChecked(True)
        self.common=QCheckBox()
        self.siblings=QCheckBox()
        for box in (self.only_blood,self.common,self.siblings):box.setSizePolicy(QSizePolicy.Fixed,QSizePolicy.Fixed)
        grid.addWidget(self.mode_label,1,0)
        grid.addWidget(self.mode,1,1)
        grid.addWidget(self.only_blood,1,2,1,2)
        grid.addWidget(self.common,2,0,1,2)
        grid.addWidget(self.siblings,2,2,1,2)
        self.degree_label=QLabel()
        self.degree=QComboBox()
        self.range=QCheckBox()
        self.range.setSizePolicy(QSizePolicy.Fixed,QSizePolicy.Fixed)
        self.until_label=QLabel()
        self.until=QComboBox()
        for n in range(1,MAX_DEGREE+1):
            self.degree.addItem(f'{n}.',n)
            self.until.addItem(f'{n}.',n)
        end=QHBoxLayout()
        end.addWidget(self.until_label)
        end.addWidget(self.until)
        grid.addWidget(self.degree_label,3,0)
        grid.addWidget(self.degree,3,1)
        grid.addWidget(self.range,3,2)
        grid.addLayout(end,3,3)
        grid.setColumnStretch(1,1)
        grid.setColumnStretch(3,1)
        actions=QHBoxLayout()
        self.calculate_button=QPushButton()
        self.cancel_button=QPushButton()
        actions.addWidget(self.calculate_button)
        actions.addWidget(self.cancel_button)
        actions.addStretch(1)
        root.addLayout(actions)
        self.status=QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        self.adoption_status=QLabel()
        self.adoption_status.setTextFormat(Qt.PlainText)
        self.adoption_status.setWordWrap(True)
        self.adoption_status.hide()
        self._adoption_message=None
        root.addWidget(self.adoption_status)
        self.tree=QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.header().setSectionResizeMode(QHeaderView.Interactive)
        self.tree.header().setStretchLastSection(False)
        action_width=max(230,self.fontMetrics().horizontalAdvance('Als Startpersonen übernehmen')+32)
        for col,width in enumerate((210,85,165,action_width)):self.tree.setColumnWidth(col,width)
        self.tree.header().moveSection(3,1)
        self.adoption_delegate=_GroupAdoptionDelegate(self.tree)
        self.tree.setItemDelegateForColumn(3,self.adoption_delegate)
        self.adoption_delegate.adopt.connect(self._adopt_group)
        self.tree.itemDoubleClicked.connect(self._details)
        self.tree.itemExpanded.connect(self._populate_group)
        self.tree.installEventFilter(self)
        root.addWidget(self.tree,1)
        self.calculate_button.clicked.connect(self.calculate)
        self.cancel_button.clicked.connect(self.cancel)
        self.mode.currentIndexChanged.connect(self._mode_changed)
        for field in (self.year_from,self.year_to):field.valueChanged.connect(self._changed)
        for box in (self.common,self.only_blood,self.siblings,self.range):box.toggled.connect(self._changed)
        for box in (self.degree,self.until):box.currentIndexChanged.connect(self._changed)
        self.retranslate()

    def settings(self):
        kind=self.mode.currentData()
        relational=kind!='all'
        blood=self.only_blood.isChecked() if kind=='all' else True
        return PersonGroupSettings(self.year_from.value(),self.year_to.value(),kind,
            self.degree.currentData() if relational else 1,
            (self.until.currentData() if self.range.isChecked() else self.degree.currentData()) if relational else 1,
            self.common.isChecked() and (relational or blood),blood,
            self.siblings.isChecked() and (relational or blood))

    def set_document(self, doc):
        if doc is self.doc:return
        self.cancel(silent=True)
        self.doc=doc
        self._result=self._result_settings=None
        self._member_lists.clear()
        self.tree.clear()
        self._clear_adoption_message()
        self._set_message('GEDCOM gewechselt. Bitte die Gruppensuche neu berechnen.')
        self._controls()

    def _mode_changed(self, *_):
        kind=self.mode.currentData()
        if self._last_mode=='all':self._all_blood=self.only_blood.isChecked()
        blocker=QSignalBlocker(self.only_blood)
        self.only_blood.setChecked(self._all_blood if kind=='all' else True)
        del blocker
        self._last_mode=kind
        self._changed()

    def _controls(self):
        loaded=self.doc is not None
        kind=self.mode.currentData()
        relational=kind!='all'
        active_range=relational and self.range.isChecked()
        self.mode.setEnabled(loaded)
        for field in (self.year_from,self.year_to):field.setEnabled(loaded)
        self.only_blood.setEnabled(loaded and not relational)
        self.common.setEnabled(loaded and (relational or self.only_blood.isChecked()))
        self.siblings.setEnabled(loaded and (relational or self.only_blood.isChecked()))
        for field in (self.degree_label,self.degree,self.range):field.setEnabled(loaded and relational)
        for field in (self.until_label,self.until):field.setEnabled(loaded and active_range)
        self.degree_label.setText(tr('von Grad:') if active_range else tr('Grad:'))
        if self.until.currentData()<self.degree.currentData():
            blocker=QSignalBlocker(self.until)
            self.until.setCurrentIndex(self.until.findData(self.degree.currentData()))
            del blocker
        self.calculate_button.setEnabled(loaded and self.year_from.value()<=self.year_to.value() and self._task is None)
        self.cancel_button.setEnabled(self._task is not None)

    def _clear_adoption_message(self):
        self._adoption_message=None
        self.adoption_status.clear()
        self.adoption_status.hide()

    def _changed(self, *_):
        self.cancel(silent=True)
        self._result=self._result_settings=None
        self._member_lists.clear()
        self.tree.clear()
        self._clear_adoption_message()
        if self.year_from.value()>self.year_to.value():
            self._set_message('Das erste Geburtsjahr darf nicht nach dem letzten liegen.')
        else:self._set_message('Gruppenkriterien geändert. Bitte Berechnen drücken.')
        self._controls()

    def _set_message(self, source, *args):
        self._message=source,args
        self.status.setText(tr(source,*args))

    def calculate(self, *_):
        if self.doc is None:return
        try:settings=self.settings()
        except ValueError as exc:
            self._set_message('Gruppensuche fehlgeschlagen: {0}',str(exc))
            return
        self.cancel(silent=True)
        self._result=self._result_settings=None
        self._member_lists.clear()
        self.tree.clear()
        self._clear_adoption_message()
        token=self._token
        task=AncestryTask({'kind':'person_groups','args':(self.doc,settings)},self)
        self._task=task
        self._tasks.add(task)
        self._set_message('Globale Gruppensuche läuft im Hintergrund …')
        self._controls()
        def finish(result=None,error=None,cancelled=False):
            self._tasks.discard(task)
            task.deleteLater()
            if token!=self._token:return
            self._task=None
            self._controls()
            if error:self._set_message('Gruppensuche fehlgeschlagen: {0}',error)
            elif cancelled:self._set_message('Gruppensuche abgebrochen.')
            else:
                self._result,self._result_settings=result,settings
                self._render_results()
        task.succeeded.connect(finish)
        task.failed.connect(lambda error:finish(error=error))
        task.cancelled.connect(lambda:finish(cancelled=True))
        task.start()

    def cancel(self, _checked=False, silent=False):
        self._token+=1
        if self._task is not None:
            self._task.cancel()
            self._task=None
            if not silent:self._set_message('Gruppensuche abgebrochen.')
        self._controls()

    def shutdown(self):
        self.cancel(silent=True)
        for task in tuple(self._tasks):
            task.cancel()
            task.process.waitForFinished(1000)

    def _details(self, item, _column):
        pid=item.data(0,Qt.UserRole)
        if isinstance(pid,str) and self.doc is not None and pid in self.doc.people:
            self.person_details(pid,self)

    def eventFilter(self, watched, event):
        if (watched is self.tree and event.type()==QEvent.KeyPress
                and event.key() in (Qt.Key_Space,Qt.Key_Return,Qt.Key_Enter)):
            index=self.tree.currentIndex()
            if index.isValid() and index.column()==3:
                group=self.adoption_delegate._group(index)
                if group is not None:
                    self._adopt_group(group)
                    return True
        return super().eventFilter(watched,event)

    def _adopt_group(self,key):
        if self._result is None or self.doc is None or not 1<=key<=len(self._result.groups):return
        members=self._result.groups[key-1]
        added=self.adopt_members(members)
        self._adoption_message=(added,len(members)-added)
        self.adoption_status.setText(tr('{0} Startpersonen hinzugefügt · {1} bereits vorhanden',*self._adoption_message))
        self.adoption_status.show()

    def _populate_group(self, item):
        """Materialize members only for opened groups, keeping large results responsive."""
        key=item.data(0,Qt.UserRole)
        if not isinstance(key,int) or item.childCount():return
        for pid in self._member_lists.get(key,()):
            person=self.doc.people[pid]
            child=QTreeWidgetItem(item,[person.name.replace('/','').strip() or pid,
                                       cohort_birth_year(person.birth_date),pid])
            child.setData(0,Qt.UserRole,pid)
            if pid==self._restore_pid:self.tree.setCurrentItem(child)

    def _render_results(self):
        if self._result is None:return
        selected=self.tree.currentItem()
        selected_key=selected.data(0,Qt.UserRole) if selected else None
        expanded={self.tree.topLevelItem(i).data(0,Qt.UserRole)
                  for i in range(self.tree.topLevelItemCount())
                  if self.tree.topLevelItem(i).isExpanded()}
        self.tree.setUpdatesEnabled(False)
        try:
            self.tree.clear()
            self._member_lists.clear()
            self._restore_pid=selected_key
            def register(root,people,key):
                root.setData(0,Qt.UserRole,key)
                root.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)
                self._member_lists[key]=people
                root.setExpanded(len(self._result.groups)<=10 or key in expanded
                                 or selected_key in people)
            for number,people in enumerate(self._result.groups,1):
                caption=(tr('Alle Personen im Geburtszeitraum') if self._result_settings.kind=='all'
                         and not self._result_settings.only_blood else
                         tr('Cousin-Gruppe {0}',number) if self._result_settings.kind=='cousins'
                         and self._result_settings.siblings_as_group else tr('Gruppe {0}',number))
                root=QTreeWidgetItem(self.tree,[tr('{0} · {1} Personen',caption,len(people))])
                root.setText(3,tr('Als Startpersonen übernehmen'))
                root.setToolTip(3,tr('Übernimmt alle Mitglieder dieser Gruppe als Startpersonen. Vorhandene Personen und ihre Regeln bleiben erhalten. Die Netzwerkberechnung wird nicht automatisch gestartet.'))
                register(root,people,number)
            if self._result.ungrouped:
                root=QTreeWidgetItem(self.tree,[tr('Ohne passende Verbindung · {0} Personen',len(self._result.ungrouped))])
                register(root,self._result.ungrouped,0)
        finally:
            self._restore_pid=None
            self.tree.setUpdatesEnabled(True)
        if not self._result.candidates:self._set_message('Keine Personen mit passendem Geburtsjahr gefunden.')
        else:self._set_message('{0} Personen im Zeitraum · {1} Gruppen · {2} ohne passende Verbindung',
             len(self._result.candidates),len(self._result.groups),len(self._result.ungrouped))

    def retranslate(self):
        self.description.setText(tr('Globale Suche ohne Startpersonen: Der Geburtszeitraum begrenzt die Gruppenmitglieder. Ältere Verbindungsahnen bleiben für die Prüfung verfügbar. Andere Namens- und Suchfilter werden nicht angewendet.'))
        for widget,caption in ((self.from_label,'Geburtsjahr von:'),(self.to_label,'bis:'),
            (self.mode_label,'Suchen:'),(self.only_blood,'Nur Blutsverwandte'),
            (self.common,'Alle untereinander verwandt'),(self.range,'Bereich'),
            (self.siblings,'Geschwister als Gruppe'),
            (self.until_label,'bis Grad:'),(self.calculate_button,'Berechnen'),(self.cancel_button,'Abbrechen')):
            widget.setText(tr(caption))
        for i,(_,caption) in enumerate(self.MODES):
            blocker=QSignalBlocker(self.mode)
            self.mode.setItemText(i,tr(caption))
            del blocker
        self.tree.setHeaderLabels([tr('Gruppe / Person'),tr('Geburtsjahr'),'GEDCOM-ID',tr('Aktion')])
        for widget,source in (
            (self.year_from,'Unteres Geburtsjahr, einschließlich. Es zählen eingetragene eindeutige Geburtsjahre, keine Taufdaten oder selbst geschätzten Jahre. Datumsbereiche und offene Grenzen werden ausgelassen.'),
            (self.year_to,'Oberes Geburtsjahr, einschließlich. Ältere gemeinsame Vorfahren dürfen außerhalb dieses Zeitraums liegen.'),
            (self.mode,'Alle: je nach Checkbox alle Personen oder biologisch verbundene Gruppen. Cousins/Cousinen: gleiche Generation. Onkel/Neffe schließt Tante/Nichte ein und meint eine Generation Versatz.'),
            (self.degree,'Cousin-Grad oder deutscher Onkel-/Neffen-Grad. Grad 2 bei Onkel/Neffe bedeutet beispielsweise Cousin eines Elternteils. Bei Alle nicht anwendbar.'),
            (self.until,'Oberer Grad, einschließlich. Mit Bereich sind beispielsweise Cousins der Grade 3 bis 5 gemeinsam suchbar.'),
            (self.range,'Aktiviert den inklusiven Bereich von Grad bis Grad.'),
            (self.common,'Jedes Gruppenmitglied muss mit jedem anderen in der gewählten Verwandtschaftsart und im gewählten Gradbereich verwandt sein. Zusammengefasste Geschwister werden dabei als Einheit behandelt.'),
            (self.siblings,'Fasst Geschwister mit gleicher belegter biologischer Elternzuordnung und denselben passenden Verbindungen als Einheit zusammen. Vier Geschwister auf jeder Cousin-Seite ergeben dann eine Cousin-Gruppe mit acht Personen. Die Gradprüfung gilt zwischen den Einheiten; Geschwister müssen untereinander keine Cousins sein. Andere Halbgeschwisterzweige bleiben getrennt. Es kommen keine Personen außerhalb des Geburtszeitraums hinzu.'),
            (self.only_blood,'Bei Alle: aktiv werden nur biologische Verbindungen zur Gruppenbildung verwendet; aus werden sämtliche Personen des Zeitraums gemeinsam aufgelistet, auch ohne Verwandtschaft. Cousins und Onkel/Neffe werden immer biologisch geprüft.'),
            (self.calculate_button,'Startet ausschließlich diese Gruppensuche im Hintergrund. Startpersonen und Hauptnetzwerkregeln bleiben unverändert.'),
            (self.cancel_button,'Beendet die laufende Gruppensuche. Ein Reiterwechsel erhält Suche und Ergebnisse; das Schließen der Anwendung bricht die Suche ab.'),
            (self.tree,'Gruppen aufklappen, um ihre Mitglieder zu sehen. Doppelklick auf eine Person öffnet die Details. Personen ohne passende Verbindung werden gesondert angezeigt. Spaltenbreiten sind verstellbar.'),
        ):widget.setToolTip(tr(source))
        if self._adoption_message is not None:
            self.adoption_status.setText(tr('{0} Startpersonen hinzugefügt · {1} bereits vorhanden',*self._adoption_message))
        self._controls()
        if self._result is not None:self._render_results()
        else:self.status.setText(tr(self._message[0],*self._message[1]))
