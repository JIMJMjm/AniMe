import sys
# from time import perf_counter as pfc

from PySide6.QtCore import QRunnable, QThreadPool, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QTabWidget

from config import en_US
from netwk import search_for_torrent
from ui import Retriever, Bank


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
    searchFinished = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("AniMe")
        self.resize(1280, 720)
        self.setWindowIcon(QIcon('images/assets/ico.png'))

        self.threadpool = QThreadPool()

        self.tabs = QTabWidget(self)
        self.tabs.setGeometry(0, 0, 1280, 720)

        self.retriever = Retriever(self)

        self.tabs.addTab(self.retriever, en_US['TAB_retriever'])

        self.subtracker = QWidget(self)
        self.subtracker.setGeometry(0, 0, 1280, 720)
        self.tabs.addTab(self.subtracker, en_US['TAB_subtracker'])

        self.bank = Bank(self)
        self.tabs.addTab(self.bank, en_US['TAB_bank'])

        self.setConnection()

    def startTask(self, task, *args, callback=lambda: None, **kwargs):
        self.threadpool.start(WorkerRunnable(task, callback, *args, **kwargs))

    def startSearch(self):
        retriever = self.retriever
        if retriever.busy:
            return
        retriever.busy = True
        self.startTask(self.searchForTorrent)

    def searchForTorrent(self):
        retriever = self.retriever
        try:
            pis = search_for_torrent(*retriever.searchFromText())
        except Exception as error:
            retriever.stateChanged.emit(f'Search failed: {error}')
            self.searchFinished.emit()
            return
        retriever.stateChanged.emit(f'{len(pis)} entries found. Generating Widgets...')
        self.useFuncAs.emit(retriever.generateEntry, pis)
        retriever.stateChanged.emit(f'{len(pis)} entries found and shown.')
        self.searchFinished.emit()

    def finishSearch(self):
        self.retriever.busy = False

    def applyFunc(self, func, arg):
        func(arg)

    def setConnection(self):
        self.useFuncAs.connect(self.applyFunc)
        self.searchFinished.connect(self.finishSearch)

        retriever = self.retriever
        retriever.start_search.clicked.connect(self.startSearch)
        retriever.le_search.returnPressed.connect(self.startSearch)
        retriever.start_download.clicked.connect(retriever.downloadSelected)
        retriever.stateChanged.connect(retriever.setCurrentState)


def activate():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    activate()
