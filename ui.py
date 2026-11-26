from os import startfile

from PySide6.QtCore import Signal
from PySide6.QtGui import Qt, QPixmap
from PySide6.QtWidgets import QLabel, QWidget, QApplication, QLineEdit, QMainWindow, QScrollArea
from pypinyin import slug, STYLE_NORMAL

from BySide2 import ClickableText, SMALL_FONT, BLineWidget, MED_FONT, BScrollArea, SM_FONT, BComboBox, \
    ClickablePicture, BPageManager, WidgetGrid, BDragSelectArea, BSelectableRow, BTextButton
from bank import bank as banklist
from config import en_US, read_json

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


class Bank(QWidget):
    def __init__(self, parent):
        super().__init__(parent)

        self.home = ClickablePicture(self, QPixmap('images/assets/home.svg').scaled(36, 36))
        self.home.setGeometry(0, 0, 40, 40)

        self.backspace = ClickablePicture(self, QPixmap('images/assets/arror.svg').scaled(36, 36))
        self.backspace.setGeometry(40, 0, 40, 40)

        self.page_manager = BPageManager(self)
        self.page_manager.setHomeButton(self.home)
        self.page_manager.setReturnButton(self.backspace)


class BankWidget(QWidget):
    def __init__(self, parent, bank_item):
        super().__init__(parent)

        self.thumbnail = ClickablePicture(self, )


class EntryPage(QWidget):
    def __init__(self, parent, AIO_info: tuple):
        super().__init__(parent)
        self.setFixedSize(1280, 680)

        sub_info, epi_info, link_info = AIO_info

        self.info_scroll = QScrollArea(self)
        self.info_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        macos_style = """
        QScrollBar::add-page:vertical {
            background: #EFEFEF;
            border-radius: 5px;
        }
        
        QScrollBar::sub-page:vertical {
            background: #EFEFEF;
            border-radius: 5px;
        }
        
        QScrollBar:vertical {
            background: #F5F5F7;
            width: 9px;
            border-radius: 5px;
        }

        QScrollBar::handle:vertical {
            background: #C0C0C5;
            min-height: 30px;
            border-radius: 5px;
            margin: 2px;
        }

        QScrollBar::handle:vertical:hover {
            background: #8E8E93;
        }

        QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical {
            height: 0;
            background: transparent;
        }

        QScrollBar:horizontal {
            background: #F5F5F7;
            height: 10px;
            border-radius: 5px;
        }

        QScrollBar::handle:horizontal {
            min-width: 30px;
            border-radius: 5px;
            margin: 2px;
        }

        QScrollBar::handle:horizontal:hover {
            background: #8E8E93;
        }
        """
        self.info_scroll.setStyleSheet(macos_style)
        self.info_scroll.setGeometry(0, 0, 700, 680)

        self.info_widget = QWidget(self)
        self.info_widget.setGeometry(0, 0, 700, 900)

        with open('images/thumb/test1.jpg', 'rb') as f:
            self.pi = QPixmap()
            self.pi.loadFromData(f.read())

        self.clickable_picture = ClickablePicture(self.info_widget, self.pi.scaled(180, 254))
        self.clickable_picture.setGeometry(10, 13, 180, 254)

        self.title_widget = QLabel("TITLE", self.info_widget)
        self.title_widget.setGeometry(205, 15, 480, 110)
        self.title_widget.setStyleSheet("border: 1px solid gray;")
        self.title_widget.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.type_widget = QLabel("TYPE", self.info_widget)
        self.type_widget.setGeometry(205, 135, 200, 30)
        self.type_widget.setStyleSheet("border: 1px solid gray;")

        self.rt_widget = QLabel("RATINGS", self.info_widget)
        self.rt_widget.setGeometry(205, 175, 400, 40)
        self.rt_widget.setStyleSheet("border: 1px solid gray;")

        self.pg_widget = QLabel("ADVANCEMENT", self.info_widget)
        self.pg_widget.setGeometry(205, 225, 400, 40)
        self.pg_widget.setStyleSheet("border: 1px solid gray;")

        self.description_label = QLabel("DESCRIPTION", self.info_widget)
        self.description_label.setGeometry(20, 275, 660, 600)
        self.description_label.setStyleSheet("border: 1px dashed gray; color: gray;")
        self.description_label.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.info_scroll.setWidget(self.info_widget)

        self.episode_scroll = BScrollArea(self)
        self.episode_scroll.setGeometry(700, 0, 580, 680)
        self.episode_scroll.setStyleSheet("border: 1px solid rgba(130, 180, 255, 250);")


class BankMainPage(QWidget):
    def __init__(self, parent):
        super().__init__(parent)

        self.setFixedSize(1280, 720)

        self.add_entry = ClickableText(self, en_US['bank_add_entry'])
        self.add_entry.setFont(MED_FONT)
        self.add_entry.move(1050, 10)

        self.main_bank = BScrollArea(self)
        self.main_bank.setGeometry(0, 40, 1280, 690)

        self.bank_widget = WidgetGrid(self)
        self.main_bank.setWidget(self.bank_widget)
        self.bank_widget.setGridSize((3, (len(banklist)+2)//3))


def activate():
    import sys
    app = QApplication(sys.argv)
    window = QMainWindow()
    window.setFixedSize(1280, 720)
    et = EntryPage(window, read_json('test7.json'))
    et.move(0, 40)
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    activate()
