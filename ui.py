from datetime import datetime
from os import startfile
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, Signal, QThreadPool, QRunnable, QObject, QPoint, QTimer
from PySide6.QtGui import QPixmap, QColor, QPainter, QFont
from PySide6.QtWidgets import QLabel, QWidget, QApplication, QLineEdit, QMainWindow, QScrollArea, QDialog, \
    QVBoxLayout, QHBoxLayout, QProgressBar, QComboBox, QMenu, QFileDialog, QInputDialog, QMessageBox, \
    QTreeWidget, QTreeWidgetItem, QFrame, QHeaderView
from pypinyin import slug, STYLE_NORMAL

from BySide2 import ClickableLabel, SMALL_FONT, BLineWidget, MED_FONT, BScrollArea, SM_FONT, \
    BComboBox, BPageManager, BDragSelectArea, BSelectableRow, BTextButton, BStarRating, BFlowGrid, BFont
from config import en_US, bank_cn, SOURCE_ALIAS, read_json
import bank
import dirscan

GROUPS: dict[str, str] = read_json('groups.json')
SORTS: dict[str, str] = read_json('sorts.json')


def blug(sent):
    return slug(sent, style=STYLE_NORMAL, separator='')


class Retriever(QWidget):
    stateChanged = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setGeometry(0, 0, 1280, 720)
        self.busy = False

        self.label_kw = QLabel(self, text=en_US['dl_label_kw'])
        self.label_kw.move(32, 26)
        self.label_kw.setFont(SM_FONT)

        self.le_search = QLineEdit(self)
        self.le_search.setGeometry(132, 16, 884, 38)
        self.le_search.setPlaceholderText(en_US['dl_placeholder_kw'])
        self.le_search.setClearButtonEnabled(True)
        self.le_search.setFont(MED_FONT)
        self.le_search.setStyleSheet("""
        QLineEdit { border: 1px solid rgb(186, 195, 208); border-radius: 6px;
                    padding: 0 12px; background-color: white; }
        QLineEdit:focus { border: 1px solid rgb(47, 124, 246); }
        """)

        self.start_search = BTextButton(self, en_US['dl_button_search'], primary=True,
                                        width=88, height=36, font=MED_FONT)
        self.start_search.move(1040, 17)

        self.start_download = BTextButton(self, en_US['dl_button_download'], primary=False,
                                          width=104, height=36, font=MED_FONT)
        self.start_download.move(1144, 17)
        self.start_download.setToolTip(en_US['dl_tip_download'])

        self.label_group = QLabel(self, text=en_US['dl_label_group'])
        self.label_group.move(32, 76)
        self.label_group.setFont(SM_FONT)

        self.choose_group = BComboBox(self)
        self.choose_group.setGeometry(132, 66, 300, 38)
        self.choose_group.resizeOptionFrame(300, 120)
        self.choose_group.resizeOptionWidget(284, 22)

        self.choose_group.setOptions({f'{GROUPS[kw]}{blug(kw).lower()}{kw}': f' {GROUPS[kw]} - {kw}' for kw in GROUPS})
        self.choose_group.lineEdit.setFont(MED_FONT)
        self.choose_group.lineEdit.setPlaceholderText(en_US['dl_placeholder_groups'])

        self.label_st = QLabel(self, text=en_US['dl_label_st'])
        self.label_st.move(468, 76)
        self.label_st.setFont(SM_FONT)

        self.choose_sort = BComboBox(self)
        self.choose_sort.setGeometry(544, 66, 200, 38)
        self.choose_sort.resizeOptionFrame(200, 120)
        self.choose_sort.resizeOptionWidget(184, 22)

        self.choose_sort.setOptions({f'{SORTS[kw]}{blug(kw).lower()}{kw}': f' {SORTS[kw]} - {kw}' for kw in SORTS})
        self.choose_sort.lineEdit.setFont(MED_FONT)
        self.choose_sort.lineEdit.setPlaceholderText(en_US['dl_placeholder_sorts'])

        self.label_summary = QLabel(self)
        self.label_summary.setGeometry(760, 76, 488, 24)
        self.label_summary.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.label_summary.setFont(SM_FONT)
        self.label_summary.setStyleSheet('color: rgb(110, 118, 130);')

        self.label_result = QLabel(self, text=en_US['dl_label_result'])
        self.label_result.move(32, 130)
        self.label_result.setFont(MED_FONT)

        self.resluts = BDragSelectArea(self)
        self.resluts.setGeometry(32, 164, 1216, 478)
        self.resluts.lower()

        self.label_state = QLabel(self)
        self.label_state.setGeometry(32, 652, 1216, 26)
        self.label_state.setFont(SM_FONT)
        self.label_state.setStyleSheet('color: rgb(110, 118, 130);')
        self.label_state.setText(en_US['dl_hint'])

        self.resluts.selectionChanged.connect(self.refreshSummary)
        self.refreshSummary()

    def searchFromText(self):
        sort_id = self.choose_sort.text().split(' - ')[0].strip()
        group_id = self.choose_group.text().split(' - ')[0].strip()
        kw = self.le_search.text().strip()
        return kw, sort_id, group_id

    def generateEntry(self, entries: list[dict]):
        self.resluts.setHidden(True)
        self.resluts.clearWidgets()
        for item in entries:
            category = item['category']
            category = category.replace('動', '动').replace('畫', '画').replace('樂', '乐')
            category = category if len(category) <= 2 else f'{category[:2]}\n{category[2:]}'

            self.resluts.addWidget(
                RetrieverEntry(
                    name=item['title'], url=item['url'],
                    category=category, author=item['author'],
                    date=item.get('date', ''),
                    parent=self.resluts.scroll_widget
                )
            )
        self.resluts.setHidden(False)
        self.resluts.scroll_area.verticalScrollBar().setValue(0)
        self.refreshSummary()

    def refreshSummary(self):
        self.label_summary.setText(
            en_US['dl_summary'].format(total=len(self.resluts.widgets),
                                       selected=self.resluts.selectedCount()))

    def downloadSelected(self):
        entries = self.resluts.selectedWidgets()
        if not entries:
            self.setCurrentState(en_US['dl_no_selection'])
            return
        opened = sum(1 for entry in entries if self.openLink(entry.url))
        if opened:
            self.setCurrentState(en_US['dl_downloading'].format(count=opened))
        else:
            self.setCurrentState(en_US['dl_download_failed'])

    @staticmethod
    def openLink(url: str) -> bool:
        try:
            startfile(url)
            return True
        except OSError:
            return False

    def setCurrentState(self, text: str):
        self.label_state.setText(text)


class RetrieverEntry(BSelectableRow):
    def __init__(self, parent, name: str, url, author, category, date: str = ''):
        super().__init__(parent, height=58, box_size=20)
        self.name = name
        self.url = url
        self.author = author
        self.category = category
        self.date = date
        self.setToolTip(f'{name}\n{author}')

        self.category_widget = QLabel(self)
        self.category_widget.setText(category)
        self.category_widget.setGeometry(0, 0, 56, 58)
        self.category_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.category_widget.setWordWrap(True)
        self.category_widget.setFont(SMALL_FONT)
        self.category_widget.setStyleSheet("color: rgb(190, 10, 10);")

        self.title_widget = QLabel(self)
        self.title_widget.setToolTip(self.name)
        self.title_widget.setFont(MED_FONT)
        self.title_widget.setStyleSheet("color: rgb(28, 28, 34);")

        self.dl_label_releaser = QLabel(self)
        self.dl_label_releaser.setText(en_US['dl_label_releaser'])
        self.dl_label_releaser.setFont(SMALL_FONT)
        self.dl_label_releaser.setStyleSheet("color: rgb(120, 128, 140);")

        self.author_widget = QLabel(self)
        self.author_widget.setToolTip(self.author)
        self.author_widget.setFont(SMALL_FONT)
        self.author_widget.setStyleSheet("color: rgb(20, 90, 220);")

        self.date_widget = QLabel(self)
        self.date_widget.setText(date)
        self.date_widget.setFont(SMALL_FONT)
        self.date_widget.setStyleSheet("color: rgb(120, 128, 140);")

        self.line1 = BLineWidget((56, 8), (56, 50), parent=self, width=1, color=(206, 212, 220))

        self._layout()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'title_widget'):
            self._layout()

    def _layout(self):
        width = self.width()

        title_width = max(160, width - 68 - 92)
        self.title_widget.setGeometry(68, 5, title_width, 27)
        self.title_widget.setText(self.title_widget.fontMetrics().elidedText(
            self.name, Qt.TextElideMode.ElideRight, title_width))

        self.dl_label_releaser.setGeometry(68, 32, 68, 20)

        author_width = 190
        author_text = self.author_widget.fontMetrics().elidedText(
            self.author, Qt.TextElideMode.ElideRight, author_width)
        self.author_widget.setText(author_text)
        self.author_widget.setGeometry(136, 32, author_width, 20)

        date_x = 136 + self.author_widget.fontMetrics().horizontalAdvance(author_text) + 16
        self.date_widget.setGeometry(date_x, 32, 120, 20)
        self.date_widget.setVisible(bool(self.date))


# ---------------------------------------------------------------------------
# Bank: local anime library
# ---------------------------------------------------------------------------

_COVER_CACHE: dict[tuple, QPixmap] = {}

_SCROLL_STYLE = """
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: #EFEFEF; border-radius: 5px;
}
QScrollBar:vertical {
    background: #F5F5F7; width: 9px; border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #C0C0C5; min-height: 30px; border-radius: 5px; margin: 2px;
}
QScrollBar::handle:vertical:hover { background: #8E8E93; }
QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical {
    height: 0; background: transparent;
}
"""

_COMBO_STYLE = """
QComboBox {
    border: 1px solid rgb(190, 198, 210); border-radius: 6px;
    padding: 0 8px; background-color: white; color: rgb(45, 48, 55);
}
QComboBox:hover { border: 1px solid rgb(150, 180, 230); }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView {
    border: 1px solid rgb(200, 206, 216); background: white;
    selection-background-color: rgb(220, 234, 255);
    selection-color: rgb(20, 60, 140); outline: none;
}
"""

_INPUT_STYLE = """
QLineEdit {
    border: 1px solid rgb(190, 198, 210); border-radius: 6px;
    padding: 0 12px; background-color: white;
}
QLineEdit:focus { border: 1px solid rgb(47, 124, 246); }
"""


def _cn_font(size: int, bold: bool = False) -> QFont:
    return BFont(size, 'Microsoft YaHei', bold=bold)


def _format_size(size: int) -> str:
    value = float(size)
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if value < 1024 or unit == 'TB':
            return f'{int(value)} B' if unit == 'B' else f'{value:.1f} {unit}'
        value /= 1024
    return f'{value:.1f} TB'


def _make_placeholder(title: str, width: int = 208, height: int = 300) -> QPixmap:
    pixmap = QPixmap(width, height)
    pixmap.fill(QColor(230, 234, 240))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QColor(155, 163, 175))
    painter.setFont(_cn_font(46, bold=True))
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, (title or '?')[:1])
    painter.end()
    return pixmap


def _cover_pixmap(entry: bank.AnimeEntry) -> QPixmap:
    key = (str(entry.path), hash(entry.thumb))
    if key in _COVER_CACHE:
        return _COVER_CACHE[key]

    data = bank.thumb_bytes(entry.thumb, entry.path.parent if entry.path else None)
    pixmap = QPixmap()
    if not data or not pixmap.loadFromData(data):
        pixmap = _make_placeholder(entry.display_title)
    _COVER_CACHE[key] = pixmap
    return pixmap


def _scaled_cover(entry: bank.AnimeEntry, width: int, height: int) -> QPixmap:
    return _cover_pixmap(entry).scaled(
        width, height,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation)


class AnimeWidget(QFrame):
    """One card of the anime library, built from an AMZ entry."""

    detailRequested = Signal(object)
    localRequested = Signal(object)
    syncRequested = Signal(object)

    def __init__(self, parent, entry: bank.AnimeEntry):
        super().__init__(parent)
        self.entry = entry
        self.setObjectName('AnimeCard')
        self.setFixedSize(292, 170)
        self.setStyleSheet("""
        QFrame#AnimeCard {
            background-color: white; border: 1px solid rgb(222, 226, 232);
            border-radius: 8px;
        }
        QFrame#AnimeCard:hover { border: 1px solid rgb(150, 190, 250); }
        """)

        self.cover = ClickableLabel(self)
        self.cover.setGeometry(8, 8, 104, 150)
        self.cover.setPixmap(_scaled_cover(entry, 104, 150))
        self.cover.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cover.setStyleSheet("""
        QLabel { background-color: rgb(236, 239, 244); border: 1px solid transparent;
                 border-radius: 5px; }
        QLabel:hover { border: 1px solid rgb(90, 150, 240); }
        """)
        self.cover.setToolTip('点击查看详细信息')
        self.cover.clicked.connect(lambda: self.detailRequested.emit(self.entry))

        self.title_label = ClickableLabel(self)
        self.title_label.setGeometry(120, 8, 164, 40)
        self.title_label.setText(entry.display_title)
        self.title_label.setWordWrap(True)
        self.title_label.setFont(_cn_font(11, bold=True))
        self.title_label.setStyleSheet("""
        QLabel { color: rgb(28, 30, 36); border: none; }
        QLabel:hover { color: rgb(35, 100, 220); }
        """)
        self.title_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.title_label.setToolTip(f'{entry.display_title}\n点击打开本地文件')
        self.title_label.clicked.connect(lambda: self.localRequested.emit(self.entry))

        original = entry.original_title if entry.original_title != entry.display_title else ''
        self.original_label = QLabel(self)
        self.original_label.setGeometry(120, 50, 164, 16)
        self.original_label.setFont(_cn_font(9))
        self.original_label.setStyleSheet('color: rgb(122, 128, 140); border: none;')
        self.original_label.setText(self.original_label.fontMetrics().elidedText(
            original, Qt.TextElideMode.ElideRight, 164))
        self.original_label.setToolTip(original)

        self.stars = BStarRating(self, rating=entry.rating, star_size=11)
        self.stars.move(120, 72)

        self.score_label = QLabel(self)
        self.score_label.setGeometry(186, 70, 98, 18)
        self.score_label.setFont(_cn_font(9))
        if entry.rating > 0:
            self.score_label.setText(f'{entry.rating:.1f}')
            self.score_label.setStyleSheet('color: rgb(210, 140, 20); border: none;')
        elif entry.score > 0:
            self.score_label.setText(f'{entry.score:.1f}')
            self.score_label.setStyleSheet('color: rgb(130, 136, 146); border: none;')
        else:
            self.score_label.setText(bank_cn['not_rated'])
            self.score_label.setStyleSheet('color: rgb(160, 166, 176); border: none;')

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setGeometry(120, 98, 164, 6)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(entry.progress_percent)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
        QProgressBar { border: none; background-color: rgb(232, 236, 242); border-radius: 3px; }
        QProgressBar::chunk { background-color: rgb(74, 144, 226); border-radius: 3px; }
        """)

        self.progress_label = QLabel(self)
        self.progress_label.setGeometry(120, 108, 164, 16)
        self.progress_label.setFont(_cn_font(9))
        self.progress_label.setStyleSheet('color: rgb(122, 128, 140); border: none;')
        if entry.total_episodes:
            self.progress_label.setText(f'{entry.watched_count} / {entry.total_episodes} 集')
        else:
            self.progress_label.setText(f'{entry.watched_count} 集')

        platform_text = entry.platform or ''
        self.platform_label = QLabel(platform_text, self)
        self.platform_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.platform_label.setFont(_cn_font(9))
        self.platform_label.setStyleSheet("""
        QLabel { color: rgb(48, 54, 64); background-color: rgba(255, 255, 255, 195);
                 border-radius: 4px; padding: 0 5px; }
        """)
        self.platform_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.sync_button = None
        if entry.subject.get('id') or entry.number:
            self.sync_button = ClickableLabel(self)
            self.sync_button.setText('↻')
            self.sync_button.setFixedSize(25, 25)
            self.sync_button.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.sync_button.setFont(_cn_font(14, bold=True))
            self.sync_button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.sync_button.setStyleSheet("""
            QLabel { color: rgb(36, 92, 190); background-color: rgba(255, 255, 255, 210);
                     border-radius: 10px; }
            QLabel:hover { background-color: rgb(222, 236, 255); color: rgb(15, 60, 150); }
            """)
            self.sync_button.setToolTip(f'从 {SOURCE_ALIAS} 同步最新信息')
            self.sync_button.clicked.connect(lambda: self.syncRequested.emit(self.entry))
            self.sync_button.move(257, 12)

        if platform_text:
            width = max(34, self.platform_label.fontMetrics().horizontalAdvance(platform_text) + 14)
            self.platform_label.setGeometry(10, 10, width, 20)
        else:
            self.platform_label.hide()

        self.setToolTip(f'{entry.display_title}\n{entry.original_title}\n'
                        f'{entry.platform}  {entry.air_date}')


class LocalFilesWindow(QDialog):
    """Sub-window listing the video files of the linked local folder."""

    def __init__(self, parent, entry: bank.AnimeEntry):
        super().__init__(parent)
        self.entry = entry
        self.folder = Path(entry.local_path)
        self.files = []
        self.ascending = True

        self.setWindowTitle(bank_cn['local_title'].format(title=entry.display_title))
        self.setFixedSize(1080, 680)
        self.setModal(True)
        self.setStyleSheet('QDialog { background-color: rgb(247, 248, 250); }')

        self.path_label = QLabel(str(self.folder), self)
        self.path_label.setGeometry(20, 14, 790, 24)
        self.path_label.setFont(_cn_font(10))
        self.path_label.setStyleSheet('color: rgb(90, 96, 108);')
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.path_label.setToolTip(str(self.folder))

        self.open_button = BTextButton(self, bank_cn['local_open'], primary=False,
                                       width=100, height=32, font=_cn_font(10))
        self.open_button.move(840, 10)
        self.open_button.clicked.connect(self.open_folder)

        self.refresh_button = BTextButton(self, bank_cn['local_refresh'], primary=False,
                                          width=80, height=32, font=_cn_font(10))
        self.refresh_button.move(952, 10)
        self.refresh_button.clicked.connect(self.load_files)

        self.sort_label = QLabel(bank_cn['local_sort'], self)
        self.sort_label.setGeometry(20, 60, 40, 20)
        self.sort_label.setFont(_cn_font(10))

        self.sort_combo = QComboBox(self)
        self.sort_combo.setGeometry(64, 54, 110, 30)
        self.sort_combo.setFont(_cn_font(10))
        self.sort_combo.setStyleSheet(_COMBO_STYLE)
        for label, key in ((bank_cn['sort_name'], 'name'), (bank_cn['sort_episode'], 'episode'),
                           (bank_cn['sort_size'], 'size'), (bank_cn['sort_mtime'], 'mtime'),
                           (bank_cn['sort_group'], 'group')):
            self.sort_combo.addItem(label, key)
        self.sort_combo.currentIndexChanged.connect(lambda _: self.rebuild_tree())

        self.order_button = BTextButton(self, '↑', primary=False, width=34, height=30, font=_cn_font(11))
        self.order_button.move(182, 54)
        self.order_button.clicked.connect(self.toggle_order)

        self.group_label = QLabel(bank_cn['local_group'], self)
        self.group_label.setGeometry(230, 60, 40, 20)
        self.group_label.setFont(_cn_font(10))

        self.group_combo = QComboBox(self)
        self.group_combo.setGeometry(274, 54, 120, 30)
        self.group_combo.setFont(_cn_font(10))
        self.group_combo.setStyleSheet(_COMBO_STYLE)
        for label, key in ((bank_cn['group_group'], 'group'),
                           (bank_cn['group_resolution'], 'resolution'),
                           (bank_cn['group_none'], 'none')):
            self.group_combo.addItem(label, key)
        self.group_combo.currentIndexChanged.connect(lambda _: self.rebuild_tree())

        self.fansub_label = QLabel(bank_cn['local_fansub'], self)
        self.fansub_label.setGeometry(410, 60, 48, 20)
        self.fansub_label.setFont(_cn_font(10))

        self.fansub_combo = QComboBox(self)
        self.fansub_combo.setGeometry(462, 54, 180, 30)
        self.fansub_combo.setFont(_cn_font(10))
        self.fansub_combo.setStyleSheet(_COMBO_STYLE)
        self.fansub_combo.currentIndexChanged.connect(lambda _: self.rebuild_tree())

        self.count_label = QLabel(self)
        self.count_label.setGeometry(740, 60, 320, 22)
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.count_label.setFont(_cn_font(10))
        self.count_label.setStyleSheet('color: rgb(120, 126, 138);')

        self.tree = QTreeWidget(self)
        self.tree.setGeometry(20, 94, 1040, 566)
        self.tree.setColumnCount(7)
        self.tree.setHeaderLabels([bank_cn['col_file'], bank_cn['col_episode'], bank_cn['col_group'],
                                   bank_cn['col_resolution'], bank_cn['col_tags'], bank_cn['col_size'],
                                   bank_cn['col_mtime']])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setStyleSheet("""
        QTreeWidget {
            border: 1px solid rgb(222, 226, 232); background: white;
            alternate-background-color: rgb(249, 250, 252);
        }
        QTreeWidget::item { height: 24px; }
        QHeaderView::section {
            background: rgb(242, 244, 248); border: none;
            border-bottom: 1px solid rgb(222, 226, 232); padding: 4px 6px;
        }
        """)
        header = self.tree.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, 7):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.itemDoubleClicked.connect(self.open_file)

        self.empty_label = QLabel(bank_cn['local_no_files'], self)
        self.empty_label.setGeometry(20, 320, 1040, 30)
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setFont(_cn_font(10))
        self.empty_label.setStyleSheet('color: rgb(150, 156, 168);')
        self.empty_label.raise_()
        self.empty_label.setVisible(False)

        self.load_files()

    def load_files(self):
        self.files = dirscan.scan_files(self.folder)
        groups = sorted({item['group'] for item in self.files})
        current = self.fansub_combo.currentText()

        self.fansub_combo.blockSignals(True)
        self.fansub_combo.clear()
        self.fansub_combo.addItem(bank_cn['local_all_fansubs'], '')
        for group in groups:
            self.fansub_combo.addItem(group, group)
        index = self.fansub_combo.findText(current)
        self.fansub_combo.setCurrentIndex(max(0, index))
        self.fansub_combo.blockSignals(False)

        if not self.folder.is_dir():
            self.path_label.setStyleSheet('color: rgb(190, 60, 60);')
        else:
            self.path_label.setStyleSheet('color: rgb(90, 96, 108);')

        self.count_label.setText(bank_cn['local_file_count'].format(count=len(self.files)))
        self.rebuild_tree()

    def toggle_order(self):
        self.ascending = not self.ascending
        self.order_button.setText('↑' if self.ascending else '↓')
        self.rebuild_tree()

    def _sort_value(self, item: dict):
        key = self.sort_combo.currentData()
        if key == 'episode':
            return dirscan.episode_sort_key(item['episode'])
        if key == 'size':
            return item['size']
        if key == 'mtime':
            return item['mtime']
        if key == 'group':
            return item['group'].lower()
        return item['name'].lower()

    def _visible_files(self):
        fansub = self.fansub_combo.currentData()
        files = [item for item in self.files if not fansub or item['group'] == fansub]
        return sorted(files, key=self._sort_value, reverse=not self.ascending)

    @staticmethod
    def _file_item(item: dict) -> QTreeWidgetItem:
        row = QTreeWidgetItem([
            item['name'],
            item['episode'] or '-',
            item['group'],
            item['resolution'] or '-',
            ' / '.join(item['tags']) or '-',
            _format_size(item['size']),
            datetime.fromtimestamp(item['mtime']).strftime('%Y-%m-%d %H:%M'),
        ])
        row.setData(0, Qt.ItemDataRole.UserRole, item['path'])
        row.setToolTip(0, item['path'])
        row.setToolTip(4, ' / '.join(item['tags']))
        return row

    def rebuild_tree(self):
        self.tree.clear()
        files = self._visible_files()
        group_by = self.group_combo.currentData()
        if files:
            self.count_label.setText(bank_cn['local_file_count'].format(count=len(files)))
        else:
            self.count_label.setText(bank_cn['local_no_files'])
        self.empty_label.setVisible(not files)

        if group_by == 'none':
            for item in files:
                self.tree.addTopLevelItem(self._file_item(item))
            return

        groups: dict[str, list] = {}
        for item in files:
            bucket = item['group'] if group_by == 'group' else (item['resolution'] or bank_cn['unknown'])
            groups.setdefault(bucket, []).append(item)

        for bucket in sorted(groups, key=str.lower):
            rows = groups[bucket]
            header = QTreeWidgetItem([f'{bucket}（{len(rows)}）', '', '', '', '', '', ''])
            header.setFirstColumnSpanned(True)
            header.setFont(0, _cn_font(10, bold=True))
            for column in range(7):
                header.setBackground(column, QColor(236, 241, 247))
            self.tree.addTopLevelItem(header)
            for item in rows:
                header.addChild(self._file_item(item))
            header.setExpanded(True)

    def open_file(self, item: QTreeWidgetItem):
        path = item.data(0, Qt.ItemDataRole.UserRole)
        if not path:
            return
        try:
            startfile(path)
        except OSError:
            QMessageBox.warning(self, bank_cn['local'], f'{path}')

    def open_folder(self):
        try:
            startfile(str(self.folder))
        except OSError:
            QMessageBox.warning(self, bank_cn['local'],
                                bank_cn['local_missing'].format(path=self.folder))


class EpisodeGroupRow(QWidget):
    def __init__(self, parent, text: str):
        super().__init__(parent)
        self.setFixedSize(526, 30)
        self.label = QLabel(text, self)
        self.label.setGeometry(10, 4, 500, 22)
        self.label.setFont(_cn_font(10, bold=True))
        self.label.setStyleSheet('color: rgb(64, 72, 86);')

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(238, 242, 248))
        painter.setPen(QColor(222, 228, 236))
        painter.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        painter.end()


class EpisodeRow(BSelectableRow):
    def __init__(self, parent, episode_index: int, index_text: str, title: str,
                 subtitle: str, watched: bool, checkable: bool):
        super().__init__(parent, height=46, box_size=20)
        self.episode_index = episode_index
        self.checkable = checkable

        if checkable:
            self.checkbox.show()
        else:
            self.checkbox.hide()
            dot = QLabel('•', self)
            dot.setGeometry(14, 10, 14, 22)
            dot.setStyleSheet('color: rgb(170, 176, 186); border: none;')

        self.index_label = QLabel(index_text, self)
        self.index_label.setGeometry(38, 5, 48, 18)
        self.index_label.setFont(_cn_font(9, bold=True))
        self.index_label.setStyleSheet('color: rgb(120, 128, 142); border: none;')

        self.title_label = QLabel(self)
        self.title_label.setGeometry(88, 4, 426, 20)
        self.title_label.setFont(_cn_font(10))
        self.title_label.setStyleSheet('color: rgb(36, 38, 44); border: none;')
        self.title_label.setText(self.title_label.fontMetrics().elidedText(
            title or bank_cn['unknown'], Qt.TextElideMode.ElideRight, 426))
        self.title_label.setToolTip(title)

        self.sub_label = QLabel(self)
        self.sub_label.setGeometry(88, 25, 426, 16)
        self.sub_label.setFont(_cn_font(9))
        self.sub_label.setStyleSheet('color: rgb(132, 138, 148); border: none;')
        self.sub_label.setText(self.sub_label.fontMetrics().elidedText(
            subtitle, Qt.TextElideMode.ElideRight, 426))

        self.checkbox.move(10, 13)
        if checkable:
            self.setSelected(bool(watched))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'index_label'):
            self.checkbox.move(10, 13)


class EntryPage(QWidget):
    """Detailed information page, rendered from an AMZ entry."""

    entrySaved = Signal()

    def __init__(self, parent, entry: bank.AnimeEntry):
        super().__init__(parent)
        self.entry = entry
        self.setObjectName('EntryPage')
        self.setGeometry(0, 0, 1280, 680)
        self.setStyleSheet('QWidget#EntryPage { background-color: rgb(246, 247, 249); }')

        self.page_title = QLabel(bank_cn['detail_title'], self)
        self.page_title.move(202, 11)
        self.page_title.setFont(_cn_font(15, bold=True))
        self.page_title.setStyleSheet('color: rgb(50, 54, 62);')

        self.info_scroll = QScrollArea(self)
        self.info_scroll.setGeometry(20, 44, 680, 620)
        self.info_scroll.setWidgetResizable(True)
        self.info_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.info_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.info_scroll.setStyleSheet(_SCROLL_STYLE + 'QScrollArea { background: white; border-radius: 8px; }')

        self.content = QWidget()
        self.content.setObjectName('EntryContent')
        self.content.setStyleSheet('QWidget#EntryContent { background-color: white; }')
        self.vbox = QVBoxLayout(self.content)
        self.vbox.setContentsMargins(18, 16, 18, 24)
        self.vbox.setSpacing(10)
        self.info_scroll.setWidget(self.content)

        self.episode_scroll = BDragSelectArea(self)
        self.episode_scroll.setGeometry(716, 44, 544, 620)
        self.episode_scroll.scroll_area.setStyleSheet(
            _SCROLL_STYLE + 'QScrollArea { background: white; border: none; border-radius: 8px; }')
        episode_viewport = self.episode_scroll.scroll_area.viewport()
        episode_viewport.setObjectName('EpisodeViewport')
        episode_viewport.setStyleSheet('QWidget#EpisodeViewport { background-color: white; }')

        self._saved_timer = QTimer(self)
        self._saved_timer.setSingleShot(True)
        self._saved_timer.setInterval(250)
        self._saved_timer.timeout.connect(self._emit_saved)
        self._saved_pending = False

        self._build_info()
        self._build_episodes()

    def _build_info(self):
        subject = self.entry.subject
        name = subject.get('name') or {}

        header = QHBoxLayout()
        header.setSpacing(18)

        self.cover_label = QLabel()
        self.cover_label.setFixedSize(180, 254)
        self.cover_label.setStyleSheet('background-color: rgb(236, 239, 244); border-radius: 6px;')
        self.cover_label.setPixmap(_scaled_cover(self.entry, 180, 254))
        header.addWidget(self.cover_label, 0, Qt.AlignmentFlag.AlignTop)

        info = QVBoxLayout()
        info.setSpacing(5)

        title = QLabel(self.entry.display_title)
        title.setWordWrap(True)
        title.setFont(_cn_font(17, bold=True))
        title.setStyleSheet('color: rgb(30, 32, 38);')
        info.addWidget(title)

        if self.entry.original_title and self.entry.original_title != self.entry.display_title:
            original = QLabel(self.entry.original_title)
            original.setWordWrap(True)
            original.setFont(_cn_font(10))
            original.setStyleSheet('color: rgb(120, 126, 138);')
            info.addWidget(original)

        meta = ' · '.join(part for part in (self.entry.platform, subject.get('date'), subject.get('weekday')) if part)
        meta_label = QLabel(meta)
        meta_label.setFont(_cn_font(10))
        meta_label.setStyleSheet('color: rgb(110, 116, 128);')
        info.addWidget(meta_label)

        score_text = bank_cn['score'].format(score=self.entry.score, count=self.entry.score_count) \
            if self.entry.score else bank_cn['not_rated']
        score_label = QLabel(score_text)
        score_label.setFont(_cn_font(10))
        score_label.setStyleSheet('color: rgb(196, 136, 30);')
        info.addWidget(score_label)

        rating_row = QHBoxLayout()
        rating_row.setSpacing(8)
        rating_title = QLabel(bank_cn['my_rating'])
        rating_title.setFont(_cn_font(10))
        rating_row.addWidget(rating_title)
        self.rating_stars = BStarRating(rating=self.entry.rating, star_size=18, clickable=True)
        self.rating_stars.ratingChanged.connect(self._set_user_rating)
        rating_row.addWidget(self.rating_stars)
        self.rating_value = QLabel(f'{self.entry.rating:.1f}' if self.entry.rating > 0 else bank_cn['not_rated'])
        self.rating_value.setFont(_cn_font(10))
        self.rating_value.setStyleSheet('color: rgb(120, 126, 138);')
        rating_row.addWidget(self.rating_value)
        rating_row.addStretch(1)
        info.addLayout(rating_row)

        progress_row = QHBoxLayout()
        progress_row.setSpacing(8)
        progress_title = QLabel(bank_cn['progress'])
        progress_title.setFont(_cn_font(10))
        progress_row.addWidget(progress_title)
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedSize(180, 10)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(self.entry.progress_percent)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
        QProgressBar { border: none; background-color: rgb(232, 236, 242); border-radius: 5px; }
        QProgressBar::chunk { background-color: rgb(74, 144, 226); border-radius: 5px; }
        """)
        progress_row.addWidget(self.progress_bar)
        self.progress_text = QLabel(self._progress_text())
        self.progress_text.setFont(_cn_font(10))
        self.progress_text.setStyleSheet('color: rgb(120, 126, 138);')
        progress_row.addWidget(self.progress_text)
        progress_row.addStretch(1)
        info.addLayout(progress_row)
        info.addStretch(1)

        header.addLayout(info, 1)
        self.vbox.addLayout(header)

        tags = subject.get('tags') or []
        tag_names = [str(tag[0]) for tag in tags if isinstance(tag, (list, tuple)) and tag]
        if tag_names:
            section = QLabel(bank_cn['tags'])
            section.setFont(_cn_font(11, bold=True))
            self.vbox.addWidget(section)
            tag_label = QLabel('  '.join(tag_names[:18]))
            tag_label.setWordWrap(True)
            tag_label.setFont(_cn_font(9))
            tag_label.setStyleSheet('color: rgb(100, 106, 118);')
            self.vbox.addWidget(tag_label)

        staff = subject.get('staff') or {}
        if staff:
            section = QLabel(bank_cn['staff'])
            section.setFont(_cn_font(11, bold=True))
            self.vbox.addWidget(section)
            staff_label = QLabel('\n'.join(f'{key}：{value}' for key, value in staff.items()))
            staff_label.setWordWrap(True)
            staff_label.setFont(_cn_font(9))
            staff_label.setStyleSheet('color: rgb(90, 96, 108);')
            staff_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.vbox.addWidget(staff_label)

        description = subject.get('desc') or ''
        if description:
            section = QLabel('简介')
            section.setFont(_cn_font(11, bold=True))
            self.vbox.addWidget(section)
            desc_label = QLabel(description)
            desc_label.setWordWrap(True)
            desc_label.setFont(_cn_font(9))
            desc_label.setStyleSheet('color: rgb(70, 76, 86);')
            desc_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.vbox.addWidget(desc_label)

        if self.entry.links:
            section = QLabel(bank_cn['related'])
            section.setFont(_cn_font(11, bold=True))
            self.vbox.addWidget(section)
            for link in self.entry.links:
                link_name = link.get('name') or {}
                text = link_name.get('cn') or link_name.get('ori') or ''
                definition = link.get('definition') or ''
                row = QLabel(f'· {text}' + (f'（{definition}）' if definition else ''))
                row.setWordWrap(True)
                row.setFont(_cn_font(9))
                row.setStyleSheet('color: rgb(90, 96, 108);')
                self.vbox.addWidget(row)

        self.vbox.addStretch(1)

    def _progress_text(self) -> str:
        total = self.entry.total_episodes
        if not total:
            return f'{self.entry.watched_count} 集'
        return f'{self.entry.watched_count} / {total} 集'

    def _mark_saved(self):
        self._saved_pending = True
        self._saved_timer.start()

    def _emit_saved(self):
        if not self._saved_pending:
            return
        self._saved_pending = False
        self.entrySaved.emit()

    def hideEvent(self, event):
        if self._saved_pending:
            self._saved_timer.stop()
            self._emit_saved()
        super().hideEvent(event)

    def _set_user_rating(self, value: float):
        self.entry.rating = float(value)
        bank.save_entry(self.entry)
        self.rating_value.setText(f'{self.entry.rating:.1f}')
        self._mark_saved()

    def _toggle_watched(self, index: int, watched: bool):
        progress = set(self.entry.progress)
        if watched:
            progress.add(index)
        else:
            progress.discard(index)
        self.entry.progress = sorted(progress)
        bank.save_entry(self.entry)
        self.progress_bar.setValue(self.entry.progress_percent)
        self.progress_text.setText(self._progress_text())
        self._mark_saved()

    def _build_episodes(self):
        groups = (('main', bank_cn['episodes']), ('opening', bank_cn['opening']),
                  ('ending', bank_cn['ending']), ('special', bank_cn['special']),
                  ('else', bank_cn['else']))

        added = 0
        for key, label in groups:
            items = self.entry.episodes.get(key) or []
            if not items:
                continue
            self.episode_scroll.addStaticWidget(EpisodeGroupRow(self.episode_scroll.scroll_widget,
                                                                f'{label} · {len(items)}'))
            added += 1
            for position, episode in enumerate(items):
                name = episode.get('name') or {}
                title = name.get('cn') or name.get('ori') or ''
                if key == 'main':
                    index = int(episode.get('index') or position + 1)
                    index_text = f'{index:02d}'
                else:
                    prefix = {'opening': 'OP', 'ending': 'ED', 'special': 'SP', 'else': 'EP'}[key]
                    index = 0
                    index_text = f'{prefix}{position + 1}'
                subtitle = '  ·  '.join(part for part in (episode.get('date'), episode.get('length')) if part)
                if key == 'main' and name.get('cn') and name.get('ori'):
                    subtitle = '  ·  '.join(part for part in (subtitle, name.get('ori')) if part)

                row = EpisodeRow(self.episode_scroll.scroll_widget, index, index_text, title, subtitle,
                                 watched=index in self.entry.progress,
                                 checkable=(key == 'main'))
                if key == 'main':
                    row.selectedChanged.connect(
                        lambda checked, idx=index: self._toggle_watched(idx, checked))
                    self.episode_scroll.addWidget(row)
                else:
                    self.episode_scroll.addStaticWidget(row)

        if not added:
            empty = QLabel(bank_cn['no_episodes'], self.episode_scroll.scroll_widget)
            empty.setGeometry(0, 0, 526, 40)
            empty.setFont(_cn_font(10))
            self.episode_scroll.addStaticWidget(empty)


class Bank(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedSize(1280, 690)

        self.page_manager = BPageManager(self)

        self.back_button = BTextButton(self, bank_cn['back'], primary=False,
                                       width=86, height=32, font=_cn_font(10))
        self.back_button.move(16, 8)
        self.back_button.clicked.connect(self.go_back)

        self.home_button = BTextButton(self, bank_cn['home'], primary=False,
                                       width=86, height=32, font=_cn_font(10))
        self.home_button.move(110, 8)
        self.home_button.clicked.connect(self.go_home)

        self.main_page = BankMainPage(self, self.open_entry_detail)

        self.back_button.setHidden(True)
        self.home_button.setHidden(True)

    def open_entry_detail(self, entry: bank.AnimeEntry):
        page = EntryPage(self, entry)
        page.entrySaved.connect(self.main_page.reload_entries)
        self.page_manager.addPage(page)
        self.main_page.setHidden(True)
        page.show()
        self.back_button.setHidden(False)
        self.home_button.setHidden(False)
        self.back_button.raise_()
        self.home_button.raise_()

    def _sync_nav(self):
        has_pages = bool(self.page_manager.page)
        self.back_button.setHidden(not has_pages)
        self.home_button.setHidden(not has_pages)
        self.main_page.setHidden(False)

    def go_back(self):
        self.page_manager.returnToLast()
        self._sync_nav()

    def go_home(self):
        self.page_manager.returnToZero()
        self._sync_nav()


class BankMainPage(QWidget):
    def __init__(self, parent, open_detail: Callable):
        super().__init__(parent)
        self.open_detail = open_detail
        self.setObjectName('BankPage')
        self.setGeometry(0, 0, 1280, 690)
        self.setStyleSheet('QWidget#BankPage { background-color: rgb(246, 247, 249); }')

        self.entries: list[bank.AnimeEntry] = []
        self.threadpool = QThreadPool()
        self._tasks = []
        self._pending_covers: set[str] = set()
        self._failed_covers: set[str] = set()
        self._syncing: set[str] = set()
        self._creating = False

        self.search = QLineEdit(self)
        self.search.setGeometry(20, 12, 330, 36)
        self.search.setPlaceholderText(bank_cn['search'])
        self.search.setClearButtonEnabled(True)
        self.search.setFont(_cn_font(10))
        self.search.setStyleSheet(_INPUT_STYLE)
        self.search.textChanged.connect(lambda _: self.refresh_cards())

        self.sort_label = QLabel(bank_cn['sort_label'], self)
        self.sort_label.setGeometry(368, 20, 40, 20)
        self.sort_label.setFont(_cn_font(10))

        self.sort_combo = QComboBox(self)
        self.sort_combo.setGeometry(404, 12, 146, 36)
        self.sort_combo.setFont(_cn_font(10))
        self.sort_combo.setStyleSheet(_COMBO_STYLE)
        for label, key in ((bank_cn['sort_title'], 'title'), (bank_cn['sort_score'], 'score'),
                           (bank_cn['sort_progress'], 'progress'), (bank_cn['sort_date'], 'date'),
                           (bank_cn['sort_added'], 'added'), (bank_cn['sort_number'], 'number')):
            self.sort_combo.addItem(label, key)
        self.sort_combo.setCurrentIndex(4)
        self.sort_combo.currentIndexChanged.connect(lambda _: self.refresh_cards())

        self.platform_label = QLabel(bank_cn['platform_label'], self)
        self.platform_label.setGeometry(566, 20, 44, 20)
        self.platform_label.setFont(_cn_font(10))

        self.platform_combo = QComboBox(self)
        self.platform_combo.setGeometry(610, 12, 120, 36)
        self.platform_combo.setFont(_cn_font(10))
        self.platform_combo.setStyleSheet(_COMBO_STYLE)
        self.platform_combo.currentIndexChanged.connect(lambda _: self.refresh_cards())

        self.status_label_tool = QLabel(bank_cn['status_label'], self)
        self.status_label_tool.setGeometry(746, 20, 44, 20)
        self.status_label_tool.setFont(_cn_font(10))

        self.status_combo = QComboBox(self)
        self.status_combo.setGeometry(790, 12, 132, 36)
        self.status_combo.setFont(_cn_font(10))
        self.status_combo.setStyleSheet(_COMBO_STYLE)
        for label, key in ((bank_cn['all'], 'all'), (bank_cn['with_local'], 'local'),
                           (bank_cn['without_local'], 'nolocal'), (bank_cn['unfinished'], 'unfinished'),
                           (bank_cn['finished'], 'finished')):
            self.status_combo.addItem(label, key)
        self.status_combo.currentIndexChanged.connect(lambda _: self.refresh_cards())

        self.refresh_button = BTextButton(self, bank_cn['refresh'], primary=False,
                                          width=72, height=36, font=_cn_font(10))
        self.refresh_button.move(936, 11)
        self.refresh_button.clicked.connect(self.refresh_library)

        self.count_label = QLabel(self)
        self.count_label.setGeometry(1020, 20, 128, 22)
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.count_label.setFont(_cn_font(10))
        self.count_label.setStyleSheet('color: rgb(110, 116, 128);')

        self.new_button = BTextButton(self, bank_cn['new'], primary=True,
                                      width=98, height=36, font=_cn_font(10))
        self.new_button.move(1162, 11)
        self.new_button.clicked.connect(self.show_new_menu)

        self.scroll = QScrollArea(self)
        self.scroll.setGeometry(0, 56, 1280, 592)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(_SCROLL_STYLE + 'QScrollArea { border: none; background: rgb(246,247,249); }')
        bank_viewport = self.scroll.viewport()
        bank_viewport.setObjectName('BankViewport')
        bank_viewport.setStyleSheet('QWidget#BankViewport { background-color: rgb(246, 247, 249); }')

        self.grid = BFlowGrid()
        self.grid.setChildSize(292, 182)
        self.scroll.setWidget(self.grid)

        self.empty_label = QLabel(bank_cn['empty'], self)
        self.empty_label.setGeometry(0, 300, 1280, 40)
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setFont(_cn_font(11))
        self.empty_label.setStyleSheet('color: rgb(140, 146, 158);')
        self.empty_label.raise_()

        self.status = QLabel(self)
        self.status.setGeometry(20, 654, 1240, 22)
        self.status.setFont(_cn_font(10))
        self.status.setStyleSheet('color: rgb(110, 116, 128);')

        self.reload_entries()

    # -- data ------------------------------------------------------------
    def reload_entries(self):
        self.entries = bank.load_library()
        self._refresh_platform_combo()
        self.refresh_cards()

    def _refresh_platform_combo(self):
        current = self.platform_combo.currentData()
        platforms = sorted({entry.platform for entry in self.entries if entry.platform})

        self.platform_combo.blockSignals(True)
        self.platform_combo.clear()
        self.platform_combo.addItem(bank_cn['all'], '')
        for platform in platforms:
            self.platform_combo.addItem(platform, platform)
        index = self.platform_combo.findData(current)
        self.platform_combo.setCurrentIndex(max(0, index))
        self.platform_combo.blockSignals(False)

    def filtered_entries(self) -> list[bank.AnimeEntry]:
        keyword = self.search.text().strip().lower()
        platform = self.platform_combo.currentData()
        status = self.status_combo.currentData()

        entries = []
        for entry in self.entries:
            if keyword and keyword not in entry.search_text:
                continue
            if platform and entry.platform != platform:
                continue
            if status == 'local' and not entry.has_local:
                continue
            if status == 'nolocal' and entry.has_local:
                continue
            if status == 'unfinished' and entry.progress_percent >= 100:
                continue
            if status == 'finished' and entry.progress_percent < 100:
                continue
            entries.append(entry)

        key = self.sort_combo.currentData()
        if key == 'title':
            entries.sort(key=lambda e: (slug(e.display_title, separator=''), e.display_title))
        elif key == 'score':
            entries.sort(key=lambda e: (-e.score, e.display_title))
        elif key == 'progress':
            entries.sort(key=lambda e: (-e.progress_percent, e.display_title))
        elif key == 'date':
            entries.sort(key=lambda e: e.air_date, reverse=True)
        elif key == 'number':
            entries.sort(key=self._number_key)
        else:
            entries.sort(key=lambda e: e.added, reverse=True)
        return entries

    @staticmethod
    def _number_key(entry: bank.AnimeEntry):
        try:
            return 0, int(entry.number), ''
        except (TypeError, ValueError):
            return 1, 0, entry.number

    # -- cards -----------------------------------------------------------
    def refresh_cards(self):
        entries = self.filtered_entries()
        self.grid.clear()
        for entry in entries:
            card = AnimeWidget(self.grid, entry)
            card.localRequested.connect(self.open_local)
            card.detailRequested.connect(self.open_detail)
            card.syncRequested.connect(self.sync_entry)
            self.grid.addWidget(card)

        self.count_label.setText(bank_cn['count'].format(count=len(entries)))
        self.empty_label.setVisible(not entries)
        self._queue_covers(entries)

    def _queue_covers(self, entries):
        for entry in entries:
            if (entry.thumb and not entry.thumb.startswith('http')) or not entry.thumb_url.startswith('http'):
                continue
            key = str(entry.path)
            if key in self._pending_covers or key in self._failed_covers:
                continue
            self._pending_covers.add(key)
            task = CoverFetchTask(entry)
            self._tasks.append(task)
            task.signals.done.connect(self._on_cover_done)
            task.signals.failed.connect(self._on_cover_failed)
            self.threadpool.start(task)

    def _on_cover_done(self, payload):
        entry, data = payload
        entry.thumb = bank.encode_data_uri(data)
        try:
            bank.save_entry(entry)
        except Exception as error:
            self.set_status(str(error))
        self._pending_covers.discard(str(entry.path))
        self.reload_entries()

    def _on_cover_failed(self, key):
        self._pending_covers.discard(key)
        self._failed_covers.add(key)

    # -- actions ---------------------------------------------------------
    def set_status(self, text: str):
        self.status.setText(text)

    def refresh_library(self):
        self._failed_covers.clear()
        self.reload_entries()
        self.set_status(bank_cn['refreshed'])

    def sync_entry(self, entry: bank.AnimeEntry):
        key = str(entry.path)
        if key in self._syncing:
            return
        self._syncing.add(key)
        self.set_status(bank_cn['syncing'].format(source=SOURCE_ALIAS, title=entry.display_title))
        task = SyncAnimeTask(entry)
        self._tasks.append(task)
        task.signals.done.connect(self._on_synced)
        task.signals.failed.connect(self._on_sync_failed)
        self.threadpool.start(task)

    def _on_synced(self, entry):
        self._syncing.discard(str(entry.path))
        self.reload_entries()
        self.set_status(bank_cn['synced'].format(title=entry.display_title))

    def _on_sync_failed(self, path: str, error: str):
        self._syncing.discard(path)
        self.set_status(bank_cn['sync_failed'].format(error=error))
        QMessageBox.warning(self, SOURCE_ALIAS, bank_cn['sync_failed'].format(error=error))

    def open_local(self, entry: bank.AnimeEntry):
        if not entry.has_local:
            if QMessageBox.question(self, bank_cn['local'], bank_cn['no_local']) != QMessageBox.StandardButton.Yes:
                return
            start = entry.local_path if entry.local_path else str(Path.home())
            folder = QFileDialog.getExistingDirectory(self, bank_cn['choose_local'], start)
            if not folder:
                return
            entry.local_path = folder
            bank.save_entry(entry)
            self.refresh_cards()

        window = LocalFilesWindow(self, entry)
        window.exec()

    def show_new_menu(self):
        menu = QMenu(self)
        menu.setFont(_cn_font(10))
        action_local = menu.addAction(bank_cn['new_local'])
        action_number = menu.addAction(bank_cn['new_number'])
        chosen = menu.exec(self.new_button.mapToGlobal(QPoint(0, self.new_button.height() + 2)))
        if chosen is action_local:
            self.import_from_folder()
        elif chosen is action_number:
            self.create_from_number()

    def import_from_folder(self):
        folder = QFileDialog.getExistingDirectory(self, bank_cn['new_local'])
        if not folder:
            return

        self.set_status(bank_cn['importing'].format(folder=folder))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            imported, errors = bank.import_folder(folder)
        except Exception as error:
            QMessageBox.warning(self, bank_cn['new_local'], str(error))
            return
        finally:
            QApplication.restoreOverrideCursor()

        self.reload_entries()
        if imported:
            self.set_status(bank_cn['import_done'].format(count=len(imported)))
        elif not errors:
            self.set_status(bank_cn['import_none'])

        if errors:
            detail = '\n'.join(errors[:8])
            QMessageBox.warning(self, bank_cn['new_local'],
                                bank_cn['import_errors'].format(count=len(errors), detail=detail))

    def create_from_number(self):
        if self._creating:
            return
        text, ok = QInputDialog.getText(
            self, bank_cn['number_title'],
            bank_cn['number_prompt'].format(source=SOURCE_ALIAS))
        if not ok or not text.strip():
            return
        number = text.strip()
        if not number.isdigit():
            QMessageBox.warning(self, bank_cn['number_title'], bank_cn['invalid_number'])
            return

        self._creating = True
        self.set_status(bank_cn['creating'].format(source=SOURCE_ALIAS, number=number))
        task = CreateAnimeTask(number)
        self._tasks.append(task)
        task.signals.done.connect(self._on_created)
        task.signals.failed.connect(self._on_create_failed)
        self.threadpool.start(task)

    def _on_created(self, entry):
        self._creating = False
        self.reload_entries()
        self.set_status(bank_cn['created'].format(title=entry.display_title))

    def _on_create_failed(self, error):
        self._creating = False
        self.set_status(bank_cn['create_failed'].format(error=error))
        QMessageBox.warning(self, bank_cn['number_title'],
                            bank_cn['create_failed'].format(error=error))


class _TaskSignals(QObject):
    done = Signal(object)
    failed = Signal(str)


class CoverFetchTask(QRunnable):
    def __init__(self, entry: bank.AnimeEntry):
        super().__init__()
        self.entry = entry
        self.signals = _TaskSignals()

    def run(self):
        try:
            from netwk import get_picture_bgm
            data = get_picture_bgm(self.entry.thumb_url.replace('/r/800/', '/r/400/'))
            if not data:
                raise ValueError('empty cover')
        except Exception:
            self.signals.failed.emit(str(self.entry.path))
        else:
            self.signals.done.emit((self.entry, data))


class CreateAnimeTask(QRunnable):
    def __init__(self, number: str):
        super().__init__()
        self.number = number
        self.signals = _TaskSignals()

    def run(self):
        try:
            entry = bank.create_from_number(self.number)
        except Exception as error:
            self.signals.failed.emit(str(error))
        else:
            self.signals.done.emit(entry)


class _SyncSignals(QObject):
    done = Signal(object)
    failed = Signal(str, str)


class SyncAnimeTask(QRunnable):
    def __init__(self, entry: bank.AnimeEntry):
        super().__init__()
        self.entry = entry
        self.signals = _SyncSignals()

    def run(self):
        try:
            entry = bank.sync_entry(self.entry)
        except Exception as error:
            self.signals.failed.emit(str(self.entry.path), str(error))
        else:
            self.signals.done.emit(entry)


def activate():
    import sys
    app = QApplication(sys.argv)
    window = QMainWindow()
    window.setWindowTitle('AniMe')
    window.setFixedSize(1280, 720)
    view = Bank(window)
    view.move(0, 30)
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    activate()


