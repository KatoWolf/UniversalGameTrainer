from __future__ import annotations
import psutil
from pathlib import Path
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox,
    QTabWidget, QListWidget, QHeaderView, QAbstractItemView, QFrame
)
from scanner import MemoryScanner, FORMATS
from saves import discover_saves, backup_file

STYLE = """
QWidget { background:#10141d; color:#e8edf7; font-family:Segoe UI; font-size:10pt; }
QMainWindow { background:#10141d; }
QFrame#Panel { background:#191f2b; border:1px solid #293246; border-radius:12px; }
QLabel#Title { font-size:20pt; font-weight:700; color:#ffffff; }
QLabel#Muted { color:#98a5ba; }
QPushButton { background:#29364b; border:0; border-radius:8px; padding:9px 14px; }
QPushButton:hover { background:#374967; }
QPushButton#Accent { background:#6658e8; font-weight:600; }
QLineEdit, QComboBox { background:#1a2230; border:1px solid #354258; border-radius:7px; padding:8px; }
QTableWidget, QListWidget { background:#151b26; border:1px solid #293246; border-radius:8px; gridline-color:#293246; }
QHeaderView::section { background:#202a3a; padding:7px; border:0; }
QTabWidget::pane { border:1px solid #293246; border-radius:10px; }
QTabBar::tab { background:#171e2a; padding:10px 18px; margin-right:4px; border-radius:7px; }
QTabBar::tab:selected { background:#6658e8; }
"""

class TrainerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Universal Game Trainer")
        self.resize(1050, 720)
        self.setStyleSheet(STYLE)
        self.scanner = MemoryScanner()
        self._build()

    def _panel(self):
        frame = QFrame()
        frame.setObjectName("Panel")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 14, 14, 14)
        return frame, layout

    def _build(self):
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(22, 18, 22, 20)
        outer.setSpacing(14)
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Universal Game Trainer")
        title.setObjectName("Title")
        subtitle = QLabel("OFFLINE SINGLE-PLAYER  •  MEMORY SCANNER  •  SAVE MANAGER")
        subtitle.setObjectName("Muted")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        self.status = QLabel("● Не подключено")
        self.status.setStyleSheet("color:#e3b45b;font-weight:600;")
        header.addWidget(self.status)
        outer.addLayout(header)
        tabs = QTabWidget()
        tabs.addTab(self._memory_tab(), "  Память  ")
        tabs.addTab(self._saves_tab(), "  Сохранения  ")
        tabs.addTab(self._about_tab(), "  О программе  ")
        outer.addWidget(tabs)
        self.setCentralWidget(root)

    def _memory_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        panel, p = self._panel()
        row = QHBoxLayout()
        self.processes = QComboBox()
        refresh = QPushButton("Обновить процессы")
        refresh.clicked.connect(self.refresh_processes)
        attach = QPushButton("Подключиться")
        attach.setObjectName("Accent")
        attach.clicked.connect(self.attach_process)
        row.addWidget(QLabel("Игра:"))
        row.addWidget(self.processes, 1)
        row.addWidget(refresh)
        row.addWidget(attach)
        p.addLayout(row)
        scanrow = QHBoxLayout()
        self.value = QLineEdit()
        self.value.setPlaceholderText("Текущее точное значение, например 125")
        self.kind = QComboBox()
        self.kind.addItems(list(FORMATS))
        first = QPushButton("Первый поиск")
        first.setObjectName("Accent")
        first.clicked.connect(self.first_scan)
        refine = QPushButton("Уточнить")
        refine.clicked.connect(self.refine_scan)
        scanrow.addWidget(self.value, 2)
        scanrow.addWidget(self.kind)
        scanrow.addWidget(first)
        scanrow.addWidget(refine)
        p.addLayout(scanrow)
        layout.addWidget(panel)
        self.results = QTableWidget(0, 3)
        self.results.setHorizontalHeaderLabels(["Адрес", "Значение", "Модуль"])
        self.results.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.results.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.results.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.results, 1)
        edit_panel, ep = self._panel()
        editrow = QHBoxLayout()
        self.new_value = QLineEdit()
        self.new_value.setPlaceholderText("Новое значение")
        write = QPushButton("Изменить выбранное значение")
        write.setObjectName("Accent")
        write.clicked.connect(self.write_selected)
        editrow.addWidget(self.new_value, 1)
        editrow.addWidget(write)
        ep.addLayout(editrow)
        layout.addWidget(edit_panel)
        self.refresh_processes()
        return page

    def _saves_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        self.save_list = QListWidget()
        refresh = QPushButton("Найти сохранения")
        refresh.setObjectName("Accent")
        refresh.clicked.connect(self.refresh_saves)
        backup = QPushButton("Создать резервную копию")
        backup.clicked.connect(self.backup_selected)
        row.addWidget(refresh)
        row.addWidget(backup)
        layout.addLayout(row)
        layout.addWidget(self.save_list, 1)
        note = QLabel("Поиск ограничен распространёнными папками и форматами. Не все игры используют обычные файлы сохранений.")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.refresh_saves()
        return page

    def _about_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        label = QLabel(
            "Первая версия Universal Game Trainer\n\n"
            "Сканер ищет точные значения только в загруженных EXE/DLL-модулях. "
            "Это не универсальный декодер переменных Unity/Unreal: значения в куче, "
            "обфусцированных или серверных структурах могут быть недоступны.\n\n"
            "Используйте только в одиночных офлайн-играх. Не подключайтесь к онлайн-играм "
            "или процессам с античитом. Перед работой с сохранениями создавайте резервные копии."
        )
        label.setWordWrap(True)
        layout.addWidget(label)
        layout.addStretch()
        return page

    def refresh_processes(self):
        self.processes.clear()
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                self.processes.addItem(f"{proc.info['name'] or 'Unknown'}  (PID {proc.info['pid']})", proc.info["pid"])
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

    def attach_process(self):
        pid = self.processes.currentData()
        if not pid:
            return
        try:
            self.scanner.attach(int(pid))
            self.status.setText(f"● Подключено: PID {pid}")
            self.status.setStyleSheet("color:#65d69a;font-weight:600;")
            QMessageBox.information(self, "Подключено", f"Подключение к PID {pid} выполнено. Сканируются только загруженные модули.")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка подключения", str(exc))

    def _parse_value(self):
        raw = self.value.text().strip()
        kind = self.kind.currentText()
        try:
            return float(raw) if kind.startswith("Float") else int(raw, 10)
        except ValueError:
            raise ValueError("Введите корректное число.")

    def _show_results(self, rows):
        self.results.setRowCount(0)
        for result in rows:
            r = self.results.rowCount()
            self.results.insertRow(r)
            for c, value in enumerate((f"0x{result.address:X}", str(result.value), result.module)):
                self.results.setItem(r, c, QTableWidgetItem(value))
        self.status.setText(f"● Найдено результатов: {len(rows)}")

    def first_scan(self):
        try:
            rows = self.scanner.first_scan(self._parse_value(), self.kind.currentText())
            self._show_results(rows)
        except Exception as exc:
            QMessageBox.warning(self, "Поиск не выполнен", str(exc))

    def refine_scan(self):
        try:
            rows = self.scanner.refine(self._parse_value(), self.kind.currentText())
            self._show_results(rows)
        except Exception as exc:
            QMessageBox.warning(self, "Уточнение не выполнено", str(exc))

    def write_selected(self):
        row = self.results.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Нет выбора", "Выберите результат в таблице.")
            return
        try:
            address = int(self.results.item(row, 0).text(), 16)
            kind = self.kind.currentText()
            raw = self.new_value.text().strip()
            value = float(raw) if kind.startswith("Float") else int(raw, 10)
            answer = QMessageBox.question(self, "Подтверждение записи",
                f"Записать {value} по адресу 0x{address:X}? Это может привести к сбою игры.")
            if answer != QMessageBox.Yes:
                return
            self.scanner.write(address, value, kind)
            self.results.item(row, 1).setText(str(value))
            QMessageBox.information(self, "Готово", "Значение записано. Проверьте результат в игре.")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка записи", str(exc))

    def refresh_saves(self):
        self.save_list.clear()
        self.save_list.addItems([str(p) for p in discover_saves()])
        if self.save_list.count() == 0:
            self.save_list.addItem("Сохранения в стандартных папках не найдены.")

    def backup_selected(self):
        item = self.save_list.currentItem()
        if item is None or not Path(item.text()).is_file():
            QMessageBox.warning(self, "Нет файла", "Выберите найденный файл сохранения.")
            return
        try:
            destination = backup_file(Path(item.text()))
            QMessageBox.information(self, "Резервная копия создана", str(destination))
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка", str(exc))

    def closeEvent(self, event):
        self.scanner.detach()
        event.accept()
