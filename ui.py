import sys

from PySide6.QtCore import Signal
from PySide6.QtGui import Qt, QPixmap, QImage
from PySide6.QtWidgets import QLabel, QWidget, QApplication, QLineEdit, QMainWindow, QPushButton, QVBoxLayout, \
    QScrollArea
from pypinyin import slug, STYLE_NORMAL
from pyperclip import copy as copyToClipboard

from BySide2 import ClickableText, SMALL_FONT, BFont, BLineWidget, MED_FONT, BScrollArea, SM_FONT, BComboBox, \
    ClickablePicture, BPageManager, WidgetGrid
from config import en_US, read_json, save_json
from netwk import get_picture_bgm
from bank import bank as banklist, refresh_from_bank

GROUPS: dict[str, str] = read_json('groups.json')
SORTS: dict[str, str] = read_json('sorts.json')


def blug(sent):
    return slug(sent, style=STYLE_NORMAL, separator='')


class Downloader(QWidget):
    stateChanged = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setGeometry(0, 0, 1280, 720)

        # self.test = ClickableText(self, text='qwe')

        self.label_search = QLabel(self, text=en_US['dl_label_search'])
        self.label_search.move(40, 25)
        self.label_search.setFont(MED_FONT)

        self.label_kw = QLabel(self, text=en_US['dl_label_kw'])
        self.label_kw.move(132, 29)
        self.label_kw.setFont(SM_FONT)

        self.label_group = QLabel(self, text=en_US['dl_label_group'])
        self.label_group.move(132, 70)
        self.label_group.setFont(SM_FONT)

        self.le_search = QLineEdit(self)
        self.le_search.setGeometry(220, 24, 650, 30)

        self.choose_group = BComboBox(self)
        self.choose_group.setGeometry(220, 64, 216, 30)
        self.choose_group.resizeOptionFrame(216, 80)
        self.choose_group.resizeOptionWidget(200, 20)

        self.choose_group.setOptions({f'{GROUPS[kw]}{blug(kw).lower()}{kw}': f' {GROUPS[kw]} - {kw}' for kw in GROUPS})

        self.label_st = QLabel(self, text=en_US['dl_label_st'])
        self.label_st.move(465, 70)
        self.label_st.setFont(SM_FONT)

        self.choose_sort = BComboBox(self)
        self.choose_sort.setGeometry(536, 64, 140, 30)
        self.choose_sort.resizeOptionFrame(140, 80)
        self.choose_sort.resizeOptionWidget(156, 20)

        self.choose_sort.setOptions({f'{SORTS[kw]}{blug(kw).lower()}{kw}': f' {SORTS[kw]} - {kw}' for kw in SORTS})

        self.start_search = ClickableText(self, text=en_US['dl_button_search'])
        self.start_search.move(800, 70)
        self.start_search.setFont(MED_FONT)

        self.label_result = QLabel(self, text=en_US['dl_label_result'])
        self.label_result.move(40, 140)
        self.label_result.setFont(MED_FONT)

        self.resluts = BScrollArea(self)
        self.resluts.setGeometry(130, 140, 1017, 500)
        self.resluts.lower()

        self.label_state = QLabel(self)
        self.label_state.setGeometry(135, 650, 1017, 40)
        self.label_state.setFont(SM_FONT)

    def searchFromText(self):
        sort_id = self.choose_sort.text().split(' - ')[0]
        group_id = self.choose_group.text().split(' - ')[0]
        kw = self.le_search.text()
        return kw, sort_id, group_id

    def generateEntry(self, pi: list[dict]):
        self.resluts.setHidden(True)
        self.resluts.clearWidgets()
        for item in pi:
            cc = item['category']
            cc = cc.replace('動', '动').replace('畫', '画').replace('樂', '乐')
            category_new = cc if len(cc) <= 2 else f'{cc[:2]}\n{cc[2:]}'

            self.resluts.addWidget(
                DownloadEntry(
                    name=item['title'], url=item['url'],
                    category=category_new, author=item['author'],
                    parent=self.resluts.scroll_widget
                )
            )
        self.resluts.setHidden(False)

    def setCurrentState(self, text: str):
        self.label_state.setText(text)

    def setConnection(self):
        # self.stateChanged.connect(self.setCurrentState)
        pass


class DownloadEntry(QWidget):
    def __init__(self, parent, name: str, url, author, category):
        super().__init__(parent)
        self.resize(1000, 50)
        self.name = name
        self.url = url
        self.author = author
        self.category = category

        self.category_widget = QLabel(self)
        self.category_widget.setText(category)
        self.category_widget.setGeometry(0, 0, 50, 50)
        self.category_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.category_widget.setWordWrap(True)
        self.category_widget.setFont(SMALL_FONT)
        self.category_widget.setStyleSheet("color: rgb(190, 10, 10);")

        self.download_button = ClickableText(self, en_US['dl_label_download'])
        self.download_button.move(920, 25)
        self.download_button.setFont(BFont(12, 'Georgia', True, bold=True))
        self.download_button.clicked.connect(self.process_download)

        self.title_widget = QLabel(self)
        self.title_widget.setText(self.name[:100] + ('......' if len(self.name) > 100 else ''))
        self.title_widget.setToolTip(self.name)
        self.title_widget.setGeometry(56, 2, 950, 25)

        self.author_widget = QLabel(self)
        self.author_widget.setText(self.author)
        self.author_widget.setToolTip(self.author)
        self.author_widget.setGeometry(126, 22, 250, 25)
        self.author_widget.setFont(SMALL_FONT)
        self.author_widget.setStyleSheet("color: blue;")

        self.dl_label_releaser = QLabel(self)
        self.dl_label_releaser.setText(en_US['dl_label_releaser'])
        self.dl_label_releaser.move(56, 25)
        self.dl_label_releaser.setFont(SM_FONT)

        self.line1 = BLineWidget((48, 0), (48, 50), parent=self, width=1, color=(100, 100, 100))
        self.line2 = BLineWidget((0, 49), (1000, 49), parent=self, width=2, color=(100, 100, 100))

    def process_download(self):
        copyToClipboard(self.url)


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
    app = QApplication(sys.argv)
    window = QMainWindow()
    window.setFixedSize(1280, 720)
    et = EntryPage(window, read_json('test7.json'))
    et.move(0, 40)
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    activate()
