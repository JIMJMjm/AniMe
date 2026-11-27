import math
import sys
import webbrowser
from typing import Callable

from PySide6.QtCore import Qt, QRect, QPoint, QRectF, QEvent, QTimer, Signal
from PySide6.QtGui import QFont, QPixmap, QColor, QPen, QPainter, QPainterPath, QCursor
from PySide6.QtWidgets import QPushButton, QWidget, QScrollArea, QLabel, QButtonGroup, QAbstractButton, QCheckBox, \
    QLineEdit, QToolTip, QSizePolicy
from rapidfuzz import process
from typing_extensions import overload


def get_close_matches(word, possibilities, n=3, cutoff=0.6, output_acc=False):
    if not possibilities:
        return []

    matches = process.extract(
        word,
        possibilities,
        limit=n,
        score_cutoff=cutoff * 100
    )
    return matches if output_acc else [m[0] for m in matches]


class BFont(QFont):
    def __init__(self, size, font, underline=False, italic=False, bold=False):
        super().__init__()
        self.setFamily(font)
        self.setPointSize(size)
        self.setUnderline(underline)
        self.setItalic(italic)
        self.setBold(bold)


class ExitButton(QPushButton):
    def __init__(self, parent, font: QFont = None, stylesheet: str = None):
        super().__init__(parent)
        if font:
            self.setFont(font)
        if stylesheet:
            self.setStyleSheet(stylesheet)
        self.setText("Exit")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            sys.exit(0)


# noinspection PyArgumentList,PyMethodOverriding
class BScrollArea(QWidget):
    def __init__(self, parent=None, delete_on_clear: bool = False):
        super().__init__(parent)
        self.widgets = []
        self.scroll_area = QScrollArea(self)
        self.scroll_widget = QWidget(self)
        self.current_y = 0
        self.delete_on_clear = delete_on_clear

        self.neg_margin = 18

        self.scroll_area.setWidget(self.scroll_widget)

    @overload
    def setGeometry(self, arg__1: QRect, /) -> None: ...

    @overload
    def setGeometry(self, x: int, y: int, w: int, h: int, /) -> None: ...

    def setGeometry(self, *args) -> None:
        super().setGeometry(*args)
        self.scroll_area.setGeometry(0, 0, *args[2:])
        self.scroll_widget.setGeometry(0, 0, args[2] - self.neg_margin, self.current_y)

    def addWidget(self, widget: QWidget) -> None:
        widget.setParent(self.scroll_widget)
        widget.move(0, self.current_y)
        self.widgets.append(widget)
        self.current_y += widget.height()
        self.scroll_widget.resize(self.width() - self.neg_margin, self.current_y)
        widget.show()

    def setHidden(self, hidden, /):
        super().setHidden(hidden)
        self.scroll_area.setHidden(hidden)
        self.scroll_widget.setHidden(hidden)

    def __getitem__(self, item):
        return self.widgets[item]

    def clearWidgets(self):
        for i in self.widgets:
            i.setHidden(True)
            i.setVisible(False)
            i.setParent(self)
            if self.delete_on_clear:
                i.deleteLater()
        self.widgets = []
        self.current_y = 0

    def setWidget(self, widget: QWidget):
        self.scroll_widget = widget
        self.scroll_area.setWidget(widget)


class BCheckBox(QCheckBox):
    """A compact checkbox whose indicator is drawn by hand.

    Rows built on :class:`BSelectableRow` are transparent for mouse events, so
    the check box is toggled by the row/area that owns it rather than by
    native mouse handling.  It keeps the ``QCheckBox`` state API and signals.
    """

    def __init__(self, parent=None, box_size: int = 18,
                 accent: tuple[int, int, int] = (47, 124, 246),
                 border: tuple[int, int, int] = (168, 180, 196)):
        super().__init__(parent)
        self.box_size = box_size
        self.accent = QColor(*accent)
        self.border = QColor(*border)
        self.setFixedSize(box_size + 2, box_size + 2)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        side = self.box_size
        x = (self.width() - side) / 2
        y = (self.height() - side) / 2
        box = QRectF(x, y, side, side)

        if self.isChecked():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.accent)
            painter.drawRoundedRect(box, 4, 4)

            tick = QPen(QColor(255, 255, 255))
            tick.setWidthF(2.2)
            tick.setCapStyle(Qt.PenCapStyle.RoundCap)
            tick.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(tick)
            painter.setBrush(Qt.BrushStyle.NoBrush)

            path = QPainterPath()
            path.moveTo(x + side * 0.26, y + side * 0.53)
            path.lineTo(x + side * 0.44, y + side * 0.72)
            path.lineTo(x + side * 0.75, y + side * 0.30)
            painter.drawPath(path)
        else:
            pen = QPen(self.border)
            pen.setWidthF(1.4)
            painter.setPen(pen)
            painter.setBrush(QColor(255, 255, 255))
            painter.drawRoundedRect(box, 4, 4)

        painter.end()


class BSelectableRow(QWidget):
    """Base row for :class:`BDragSelectArea`.

    Subclasses only lay out their content; selection state, the check box and
    the highlight are handled here.
    """

    selectedChanged = Signal(bool)

    def __init__(self, parent=None, height: int = 58, box_size: int = 20):
        super().__init__(parent)
        self._selected = False
        self._hovered = False
        self._highlight = QColor(232, 240, 254)
        self._hover_highlight = QColor(246, 249, 253)
        self._divider = QColor(224, 228, 234)

        self.checkbox = BCheckBox(self, box_size=box_size - 2)
        self.setFixedHeight(height)
        self.resize(1000, height)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        box = self.checkbox
        box.move(self.width() - 24 - box.width(), (self.height() - box.height()) // 2)

    def isSelected(self) -> bool:
        return self._selected

    def setSelected(self, selected: bool):
        selected = bool(selected)
        if selected == self._selected:
            return
        self._selected = selected
        self.checkbox.setChecked(selected)
        self.update()
        self.selectedChanged.emit(selected)

    def toggleSelected(self):
        self.setSelected(not self._selected)

    def setHovered(self, hovered: bool):
        hovered = bool(hovered)
        if hovered == self._hovered:
            return
        self._hovered = hovered
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        if self._selected:
            painter.fillRect(self.rect(), self._highlight)
        elif self._hovered:
            painter.fillRect(self.rect(), self._hover_highlight)
        painter.setPen(QPen(self._divider))
        painter.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        painter.end()
        super().paintEvent(event)


class BDragSelectArea(BScrollArea):
    """Scroll area with checkable rows and press-drag selection."""

    selectionChanged = Signal(int)

    def __init__(self, parent=None, delete_on_clear: bool = True):
        super().__init__(parent, delete_on_clear=delete_on_clear)
        self._dragging = False
        self._drag_value = None
        self._drag_row = None
        self._hover_row = None
        self._auto_scroll_step = 24
        self.selectable = []
        self.scroll_widget.setMouseTracking(True)
        self.scroll_widget.installEventFilter(self)

    def setGeometry(self, *args) -> None:
        super().setGeometry(*args)
        for widget in self.widgets:
            widget.resize(self.scroll_widget.width(), widget.height())

    def addWidget(self, widget: QWidget) -> None:
        super().addWidget(widget)
        widget.resize(self.scroll_widget.width(), widget.height())
        widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        if hasattr(widget, 'selectedChanged'):
            widget.selectedChanged.connect(lambda _: self._notifySelection())
            self.selectable.append(widget)

    def addStaticWidget(self, widget: QWidget) -> None:
        super().addWidget(widget)
        widget.resize(self.scroll_widget.width(), widget.height())
        widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def selectedWidgets(self) -> list:
        return [widget for widget in self.selectable if widget.isSelected()]

    def selectedCount(self) -> int:
        return len(self.selectedWidgets())

    def clearSelection(self):
        for widget in self.selectable:
            widget.setSelected(False)

    def clearWidgets(self):
        if self._dragging:
            self._dragging = False
            self._drag_value = None
            self._drag_row = None
            self.scroll_widget.releaseMouse()
        self._hover_row = None
        self.selectable = []
        self.scroll_widget.unsetCursor()
        super().clearWidgets()

    def _notifySelection(self):
        self.selectionChanged.emit(self.selectedCount())

    def _rowAt(self, y: int):
        for widget in reversed(self.widgets):
            geometry = widget.geometry()
            if geometry.y() <= y < geometry.y() + geometry.height():
                return widget
        return None

    def _applyDrag(self, position: QPoint):
        row = self._rowAt(position.y())
        if row in self.selectable and self._drag_value is not None:
            start = end = None
            if self._drag_row in self.selectable:
                start = self.selectable.index(self._drag_row)
            if start is not None:
                end = self.selectable.index(row)
            if start is not None and end is not None:
                for widget in self.selectable[min(start, end):max(start, end) + 1]:
                    widget.setSelected(self._drag_value)
            else:
                row.setSelected(self._drag_value)
            self._drag_row = row

        viewport = self.scroll_area.viewport()
        viewport_position = self.scroll_widget.mapTo(viewport, position)
        scrollbar = self.scroll_area.verticalScrollBar()
        if viewport_position.y() < 0:
            scrollbar.setValue(max(scrollbar.minimum(), scrollbar.value() - self._auto_scroll_step))
        elif viewport_position.y() > viewport.height() - 1:
            scrollbar.setValue(min(scrollbar.maximum(), scrollbar.value() + self._auto_scroll_step))

    def _setHoverRow(self, row):
        if row not in self.selectable:
            row = None
        if row is self._hover_row:
            return
        if self._hover_row is not None:
            self._hover_row.setHovered(False)
        self._hover_row = row
        if row is not None:
            row.setHovered(True)
        self.scroll_widget.setCursor(
            Qt.CursorShape.PointingHandCursor if row is not None else Qt.CursorShape.ArrowCursor)

    def eventFilter(self, obj, event):
        if obj is self.scroll_widget:
            event_type = event.type()

            if event_type == QEvent.Type.MouseButtonPress and \
                    event.button() == Qt.MouseButton.LeftButton:
                row = self._rowAt(int(event.position().y()))
                if row in self.selectable:
                    row.setSelected(not row.isSelected())
                    self._drag_value = row.isSelected()
                    self._drag_row = row
                    self._dragging = True
                    self.scroll_widget.grabMouse()
                    return True

            elif event_type == QEvent.Type.MouseMove and self._dragging:
                self._applyDrag(event.position().toPoint())
                return True

            elif event_type == QEvent.Type.MouseMove:
                self._setHoverRow(self._rowAt(int(event.position().y())))

            elif event_type == QEvent.Type.MouseButtonRelease and self._dragging and \
                    event.button() == Qt.MouseButton.LeftButton:
                self._dragging = False
                self._drag_value = None
                self._drag_row = None
                self.scroll_widget.releaseMouse()
                return True

            elif event_type == QEvent.Type.Leave:
                self._setHoverRow(None)

            elif event_type == QEvent.Type.ToolTip:
                row = self._rowAt(int(event.pos().y()))
                if row is not None and row.toolTip():
                    QToolTip.showText(QCursor.pos(), row.toolTip(), self.scroll_widget)
                    return True

        return super().eventFilter(obj, event)


class ClickableLabel(QLabel):
    clicked = Signal()
    right_clicked = Signal()

    def __init__(self, parent):
        super().__init__(parent)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        elif event.button() == Qt.MouseButton.RightButton:
            self.right_clicked.emit()


class ClickablePicture(ClickableLabel):
    def __init__(self, parent, pixmap: QPixmap, hss: str = '{ border: 2px solid rgba(219, 112, 147, 154); }'):
        super().__init__(parent)
        self.setPixmap(pixmap)
        self.setStyleSheet('''QLabel { border: 2px solid transparent; }
            QLabel:hover ''' + hss)


class ClickableText(ClickableLabel):
    def __init__(self, parent, text: str, hss: str = "{ color: blue; }"):
        super().__init__(parent)
        self.setText(text)
        self.setStyleSheet("""
        QLabel { color: black; }
        QLabel:hover """ + hss)


class HyperLink(ClickableText):
    def __init__(self, parent, url: str):
        super().__init__(parent, text=url)
        self.setStyleSheet('''QLabel { color: rgb(0, 60, 255);
         text-decoration: underline; }
         QLabel:hover { color: rgb(100, 180, 255); }''')
        self.clicked.connect(lambda: webbrowser.open(url))


class BTextButton(ClickableText):
    """A flat, padded text button used in tool bars."""

    def __init__(self, parent, text: str, primary: bool = True,
                 width: int = 92, height: int = 36, font: QFont = None):
        super().__init__(parent, text=text)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(width, height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if font is not None:
            self.setFont(font)

        if primary:
            self.setStyleSheet("""
            QLabel { color: white; background-color: rgb(47, 124, 246);
                     border-radius: 6px; }
            QLabel:hover { background-color: rgb(30, 102, 220); }
            """)
        else:
            self.setStyleSheet("""
            QLabel { color: rgb(47, 124, 246); background-color: rgb(236, 243, 255);
                     border: 1px solid rgb(170, 202, 250); border-radius: 6px; }
            QLabel:hover { background-color: rgb(220, 234, 255); }
            """)


class BStarRating(QWidget):
    """Five painted stars representing a score from 0 to 10."""

    ratingChanged = Signal(float)

    def __init__(self, parent=None, rating: float = 0.0, star_size: int = 16,
                 clickable: bool = False,
                 active_color: tuple[int, int, int] = (242, 176, 30),
                 idle_color: tuple[int, int, int] = (214, 218, 224)):
        super().__init__(parent)
        self.star_size = star_size
        self.clickable = clickable
        self.active_color = QColor(*active_color)
        self.idle_color = QColor(*idle_color)
        self._rating = 0.0
        self.setFixedSize(5 * star_size + 8, star_size + 2)
        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setRating(rating)

    def setRating(self, rating: float):
        try:
            rating = float(rating)
        except (TypeError, ValueError):
            rating = 0.0
        self._rating = max(0.0, min(10.0, rating))
        self.update()

    def rating(self) -> float:
        return self._rating

    def _star_path(self, cx: float, cy: float, outer: float, inner: float) -> QPainterPath:
        path = QPainterPath()
        for index in range(10):
            radius = outer if index % 2 == 0 else inner
            angle = -math.pi / 2 + index * math.pi / 5
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            if index == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()
        return path

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)

        size = self.star_size
        for index in range(5):
            x = index * (size + 2) + 2
            y = 1
            path = self._star_path(x + size / 2, y + size / 2, size / 2 - 1, (size / 2 - 1) * 0.45)

            painter.setBrush(self.idle_color)
            painter.drawPath(path)

            level = self._rating - index * 2
            if level <= 0:
                continue
            painter.save()
            painter.setClipRect(QRectF(x, y, size * min(level, 2) / 2, size))
            painter.setBrush(self.active_color)
            painter.drawPath(path)
            painter.restore()
        painter.end()

    def mousePressEvent(self, event):
        if not self.clickable or event.button() != Qt.MouseButton.LeftButton:
            return
        x = event.position().x()
        index = max(0, min(4, int(x // (self.star_size + 2))))
        local = x - index * (self.star_size + 2) - 2
        value = index * 2 + (1 if local < self.star_size / 2 else 2)
        self.setRating(value)
        self.ratingChanged.emit(self._rating)


class BFlowGrid(QWidget):
    """A left-aligned grid whose column count follows the available width."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.widgets = []
        self.child_size = (292, 204)
        self.gap = (12, 12)
        self.margin = (20, 16)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

    def setChildSize(self, width: int, height: int):
        self.child_size = (width, height)
        self.relayout()

    def addWidget(self, widget: QWidget):
        widget.setParent(self)
        self.widgets.append(widget)
        self.relayout()
        widget.show()

    def clear(self):
        for widget in self.widgets:
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()
        self.widgets = []
        self.relayout()

    def relayout(self):
        child_width, child_height = self.child_size
        gap_x, gap_y = self.gap
        margin_x, margin_y = self.margin

        usable = max(child_width, self.width() - 2 * margin_x)
        columns = max(1, (usable + gap_x) // (child_width + gap_x))

        for index, widget in enumerate(self.widgets):
            row, column = divmod(index, columns)
            widget.setGeometry(margin_x + column * (child_width + gap_x),
                               margin_y + row * (child_height + gap_y),
                               child_width, child_height)

        rows = (len(self.widgets) + columns - 1) // columns
        height = margin_y * 2 + rows * child_height + max(0, rows - 1) * gap_y
        self.setMinimumHeight(height)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.relayout()


class TextedCheckBox(QCheckBox):
    def __init__(self, parent, label: ClickableLabel):
        super().__init__(parent)
        self.labelBound = label
        self.labelBound.clicked.connect(self.switchState)

    def setWidget(self, widget: ClickableLabel):
        self.labelBound = widget
        self.labelBound.clicked.connect(self.switchState)

    def switchState(self):
        self.setChecked(not self.isChecked())


class AbstractWidgetGroup:
    def __init__(self, widgets: list = None):
        self.widgets = widgets if widgets else []

    def addWidget(self, widget: QWidget):
        self.widgets.append(widget)

    def setAllWidgets(self, f: Callable):
        for widget in self.widgets:
            f(widget)

    def __getitem__(self, item):
        return self.widgets[item]


class AbstractButtonGroup(AbstractWidgetGroup):
    def __init__(self, parent, buttons: list[QAbstractButton] = None, exclusive: bool = True):
        super().__init__(buttons)
        self.buttongroup = QButtonGroup(parent)
        self.buttongroup.setExclusive(exclusive)

        for i in self.widgets:
            self.buttongroup.addButton(i)

    def addWidget(self, button: QAbstractButton):
        super().addWidget(button)
        self.buttongroup.addButton(button)


class AbstractCheckboxGroup(AbstractWidgetGroup):
    childChanged = Signal(int)

    def __init__(self, checkboxes: list[QCheckBox] = None):
        super().__init__(checkboxes)
        self.childrenState = 0

    def addWidget(self, checkbox: QCheckBox):
        self.widgets.append(checkbox)
        checkbox.clicked.connect(self.emitChildChanged)

    def setAllState(self, state: bool):
        for checkbox in self.widgets:
            checkbox.setState(state)

    def emitChildChanged(self):
        if all([i.checked() for i in self.widgets]):
            self.childrenState = 1
        elif any([i.checked() for i in self.widgets]):
            self.childrenState = 2
        else:
            self.childrenState = 0
        self.childChanged.emit(self.childrenState)


class SelectAllButton(QCheckBox):
    def __init__(self, parent, acg: AbstractCheckboxGroup):
        super().__init__(parent)
        self.setTristate(True)
        self.ACG = acg

    def setWidget(self, widget: AbstractCheckboxGroup):
        self.ACG = widget
        self.ACG.childChanged.connect(self.changeState)

    def changeState(self, state: int):
        if state == 0:
            self.setCheckState(Qt.CheckState.Unchecked)
        elif state == 1:
            self.setCheckState(Qt.CheckState.Checked)
        elif state == 2:
            self.setCheckState(Qt.CheckState.PartiallyChecked)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.checkState() == Qt.CheckState.Checked:
            self.setCheckState(Qt.CheckState.Unchecked)
            self.ACG.setAllState(False)
        else:
            self.setCheckState(Qt.CheckState.Checked)
            self.ACG.setAllState(True)


# noinspection PyArgumentList,PyMethodOverriding
class WidgetGrid(QWidget):
    def __init__(self, parent=None, widgets: list = None, auto_expand: bool = True):
        super().__init__(parent)
        self.childSize = (0, 0)
        self.gridSize = (1, 0)
        self.auto_expand = auto_expand
        self.widgets = [] if widgets is None else widgets

    def setChildSize(self, childSize: tuple[int, int]):
        self.childSize = childSize

    def setGridSize(self, gridSize: tuple[int, int]):
        self.gridSize = gridSize

    def addWidget(self, widget: QWidget):
        widget.setParent(self)
        self.widgets.append(widget)
        if self.auto_expand:
            self.gridSize = (self.gridSize[0], (len(self.widgets) + self.gridSize[0] - 1) // self.childSize[0])

    def rearrangeWidgets(self):
        if not all(self.gridSize):
            raise Exception('Grid size not valid.')

        for i, widget in enumerate(self.widgets, start=1):

            if i > self.gridSize[0] * self.gridSize[1]:
                print('Too many widgets to be moved.')
            coord = (i // self.gridSize[0], i % self.gridSize[0])
            widget.move(coord[0] * self.childSize[0], coord[1] * self.childSize[1])

    def resize(self, w: int, h: int):
        if not all(self.childSize):
            raise Exception('Child size not valid.')

        self.gridSize = (w // self.childSize[0], h // self.childSize[1])

        if not all(self.gridSize):
            raise Exception('Widget too small.')

        super().resize(w, h)
        self.rearrangeWidgets()

    def setGeometry(self, x: int, y: int, w: int, h: int, /):
        if not all(self.childSize):
            raise Exception('Child size not valid.')

        self.gridSize = (w // self.childSize[0], h // self.childSize[1])

        if not all(self.gridSize):
            raise Exception('Widget too small.')

        super().setGeometry(x, y, w, h)
        self.rearrangeWidgets()


class AbstractExtensionBond:
    def __init__(self, trigger, extendable_widget: QWidget, x_extension: int, y_extension: int):
        self.trigger = trigger
        self.extendable_widget = extendable_widget
        self.original_size = self.extendable_widget.size().toTuple()
        self.delta_x = x_extension
        self.delta_y = y_extension
        self.extended = False

    def expand(self):
        self.extendable_widget.resize(self.original_size[0] + self.delta_x,
                                      self.original_size[1] + self.delta_y)

    def shrink(self):
        self.extendable_widget.resize(self.original_size[0], self.original_size[1])

    def switchState(self):
        self.extended = not self.extended
        if self.extended:
            self.expand()
        else:
            self.shrink()


class BLineWidget(QWidget):
    def __init__(self, sp: tuple[int, int], ep: tuple[int, int], parent=None,
                 width: int = 1,
                 color: tuple[int, int, int] = (0, 0, 0),
                 style: str = 'solid',
                 cap_style: str = 'square'):
        super().__init__(parent)
        self.start_point = sp
        self.end_point = ep

        self.width = width
        self.color = QColor(*color)  # NOQA

        if style == 'solid':
            self.style = Qt.PenStyle.SolidLine
        if style == 'dashed':
            self.style = Qt.PenStyle.DashLine
        if style == 'dashdot':
            self.style = Qt.PenStyle.DashDotLine
        if style == 'dot':
            self.style = Qt.PenStyle.DotLine

        if cap_style == 'square':
            self.cap_style = Qt.PenCapStyle.SquareCap
        if cap_style == 'round':
            self.cap_style = Qt.PenCapStyle.RoundCap

        self._updateGeometry()

    def _updateGeometry(self):
        x1, y1 = self.start_point
        x2, y2 = self.end_point

        min_x = min(x1, x2)
        min_y = min(y1, y2)
        max_x = max(x1, x2)
        max_y = max(y1, y2)

        margin = max(10, self.width * 2)
        self.setGeometry(
            min_x - margin, min_y - margin,
            (max_x - min_x) + 2 * margin,
            (max_y - min_y) + 2 * margin
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        pen = QPen(self.color)
        pen.setWidth(self.width)
        pen.setStyle(self.style)
        pen.setCapStyle(self.cap_style)

        painter.setPen(pen)

        start_rel = QPoint(*self.start_point) - self.pos()  # NOQA
        end_rel = QPoint(*self.end_point) - self.pos()  # NOQA

        painter.drawLine(start_rel, end_rel)


class BComboBox:
    def __init__(self, parent: QWidget):
        self.parent = parent

        self.lineEdit = QLineEdit(parent)
        self.lineEdit.textChanged.connect(self.textInputed)

        self.optionFrame = BScrollArea(parent)
        self.optionFrame.setHidden(True)
        # self.optionFrame.addWidget(ClickableText(text='qwee', parent=self.optionFrame.scroll_widget))

        self.veil = QWidget(parent=self.parent)
        self.veil.setHidden(True)

        self.options = {}
        self.optionWidgets = {}
        self.optionStyle = \
            {
                'fontSize': 12,
                'hss': '{ color: blue;'
                       'background-color: rgb(230, 235, 255); }',
                'widgetSize': (1, 1)
            }

        self.searchDelay = 500
        self.searchTimer = None
        self.setTimer()

    def __generateWidgetFromOption(self, option: tuple[str, str]):
        if self.optionWidgets[option[0]]:
            return self.optionWidgets[option[0]]
        optiomnWidget = ClickableText(parent=self.veil, text=option[0],
                                      hss=self.optionStyle['hss'])
        self.__initOptionWidget__(optiomnWidget)
        return optiomnWidget

    @overload
    def setOptions(self, options: list[str], formation: Callable):
        ...

    @overload
    def setOptions(self, options: dict[str, str]):
        ...

    def setOptions(self, options, *args):
        """
        Parameter inputs as (Inner-Text, Shown-Text).
        :param options:
        :param args:
        :return:
        """
        if isinstance(options, list):
            options = {args[0](i): i for i in options}

        self.options = options
        self.optionWidgets = {options[i]: None for i in options}

    @overload
    def addOption(self, option: tuple[str, str] | list[str]):
        ...

    @overload
    def addOption(self, option: dict[str, str]):
        ...

    @overload
    def addOption(self, option: str, formation: Callable):
        ...

    def addOption(self, *args):
        """
        Input as (intepreted string, string) or alike.
        :param args:
        :return:
        """
        if len(args) == 2:
            option, formation = args
            self.options[formation(option)] = option
            self.optionWidgets[option] = None
            return

        option = args[0]
        if isinstance(option, dict):
            self.options = {**self.options, **option}
            for i in option.values():
                self.optionWidgets[i] = None
            return

        self.options[option[0]] = option[1]
        self.optionWidgets[option[1]] = None

    def setGeometry(self, x, y, w, h):
        self.lineEdit.setGeometry(x, y, w, h)
        self.optionFrame.move(x, y + h)

    def resizeOptionFrame(self, w, h):
        of = self.optionFrame
        of.setGeometry(of.x(), of.y(), w, h)

    def resizeOptionWidget(self, w, h):
        self.optionStyle['widgetSize'] = (w, h)

    def showPopup(self):
        self.optionFrame.setHidden(False)

    def hidePopup(self):
        self.optionFrame.setHidden(True)

    def setTimer(self):
        self.searchTimer = QTimer(self.parent)
        self.searchTimer.setSingleShot(True)
        self.searchTimer.timeout.connect(self.showOptionsFrom)

    def textInputed(self, text: str):
        self.searchTimer.stop()

        if text:
            self.searchTimer.start(self.searchDelay)
        else:
            self.hidePopup()

    def optionChoosed(self, optionWidget: ClickableText):
        self.lineEdit.blockSignals(True)
        self.lineEdit.setText(optionWidget.text())
        self.hidePopup()
        self.lineEdit.blockSignals(False)

    def showOptionsFrom(self):
        search_text = self.lineEdit.text().lower()
        firstOptions: list[str] = get_close_matches(search_text, list(self.options), cutoff=0, n=12, output_acc=False)
        self.hidePopup()
        self.optionFrame.clearWidgets()
        for option in firstOptions:
            op_text = self.options[option]

            op_wg = self.__generateWidgetFromOption((op_text, option))
            op_wg.setHidden(False)
            self.optionFrame.addWidget(op_wg)

        self.showPopup()

    def __initOptionWidget__(self, optionWidget: ClickableText):
        self.optionWidgets[optionWidget.text()] = optionWidget
        optionWidget.setFixedSize(*self.optionStyle['widgetSize'])  # NOQA
        optionWidget.setHidden(True)
        optionWidget.clicked.connect(lambda: self.optionChoosed(optionWidget))

    def text(self):
        return self.lineEdit.text()


class BPageManager:
    def __init__(self, parent: QWidget):
        self.parent = parent
        self.page = []
        self.backspace = None
        self.home = None

        self.veil = QWidget()
        self.veil.setHidden(True)
        self.veil.setVisible(False)

    def setReturnButton(self, button: ClickableLabel | QAbstractButton):
        self.backspace = button
        self.backspace.clicked.connect(self.returnToLast)

    def setHomeButton(self, button: ClickableLabel | QAbstractButton):
        self.home = button
        self.home.clicked.connect(self.returnToZero)

    def addPage(self, page: QWidget):
        for i in self.page:
            i.setHidden(True)

        self.page.append(page)
        page.setParent(self.parent)

    def returnToLast(self):
        # print('Return to last page')
        if not self.page:
            return
        pageToDel = self.page.pop()
        pageToDel.setHidden(True)
        pageToDel.setParent(self.veil)

        if self.page:
            self.page[-1].setHidden(False)

    def returnToZero(self):
        # print('Return to zero')
        for i in self.page:
            i.setHidden(True)
            i.setParent(self.veil)
        self.page = []


SMALL_FONT = BFont(12, 'Georgia')
SM_FONT = BFont(13, 'Georgia')
MED_FONT = BFont(14, 'Georgia')
BIG_FONT = BFont(16, 'Georgia')
