import sys
# from time import perf_counter as pfc

from PySide6.QtCore import QRunnable, QThreadPool, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QTabWidget

from BySide2 import ClickablePicture
from config import en_US
from netwk import search_for_torrent
from ui import Downloader, Bank


class WorkerRunnable(QRunnable):
    def __init__(self, task, callback, *args, **kwargs):
        super().__init__()
        self.callback = callback
        self.task = task
        self.args = args
        self.kw = kwargs

    def run(self):
        self.task(*self.args, **self.kw)
        self.callback()


class MainWindow(QMainWindow):
    useFuncAs = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("AniMe")
        self.resize(1280, 720)
        self.setWindowIcon(QIcon('images/assets/ico.png'))

        self.threadpool = QThreadPool()

        self.tabs = QTabWidget(self)
        self.tabs.setGeometry(0, 0, 1280, 720)

        self.downloader = Downloader(self)

        self.tabs.addTab(self.downloader, en_US['TAB_downloader'])

        self.subtracker = QWidget(self)
        self.subtracker.setGeometry(0, 0, 1280, 720)
        self.tabs.addTab(self.subtracker, en_US['TAB_subtracker'])

        self.bank = Bank(self)
        self.tabs.addTab(self.bank, en_US['TAB_bank'])

        self.setConnection()

    def startTask(self, task, *args, callback=lambda: None, **kwargs):
        self.threadpool.start(WorkerRunnable(task, callback, *args, **kwargs))

    def searchForTorrent(self):
        dld = self.downloader
        dld.stateChanged.emit('Searching for Entry...')
        pis = search_for_torrent(*dld.searchFromText())
        dld.stateChanged.emit(f'{len(pis)} entries found. Generating Widgets...')
        self.useFuncAs.emit(dld.generateEntry, pis)
        dld.stateChanged.emit(f'{len(pis)} entries found and shown.')

    def setConnection(self):
        self.useFuncAs.connect(lambda func, arg: func(arg))

        self.downloader.start_search.clicked.connect(lambda: self.startTask(self.searchForTorrent))
        self.downloader.stateChanged.connect(self.downloader.setCurrentState)


def activate():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    activate()
