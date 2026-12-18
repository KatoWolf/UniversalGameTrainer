from __future__ import annotations

import json
import psutil
import xml.etree.ElementTree as ET
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox,
    QTabWidget, QListWidget, QListWidgetItem, QHeaderView,
    QAbstractItemView, QFrame, QPlainTextEdit, QFileDialog
)

from scanner import MemoryScanner, FORMATS
from saves import discover_saves, backup_file, read_text_save, write_text_save, TEXT_EXTENSIONS

STYLE = """
QWidget { background:#10141d; color:#e8edf7; font-family:Segoe UI; font-size:10pt; }
QMainWindow { background:#10141d; }
QFrame#Panel { background:#191f2b; border:1px solid #293246; border-radius:12px; }
QLabel#Title { font-size:20pt; font-weight:700; color:#ffffff; }
QLabel#Muted { color:#98a5ba; }
QPushButton { background:#29364b; border:0; border-radius:8px; padding:9px 14px; }
QPushButton:hover { background:#374967; }
QPushButton#Accent { background:#6658e8; font-weight:600; }
QLineEdit, QComboBox, QPlainTextEdit { background:#1a2230; border:1px solid #354258; border-radius:7px; padding:8px; }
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
        self.resize(1180, 820)
        self.setMinimumSize(900, 650)
        self.setStyleSheet(STYLE)
        self.scanner = MemoryScanner()
        self.save_paths: list[Path] = []
        self.current_save: Path | None = None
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
        self.process_filter = QLineEdit()
        self.process_filter.setPlaceholderText("Фильтр процессов по имени...")
        self.process_filter.textChanged.connect(self.refresh_processes)
        self.processes = QComboBox()
        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.refresh_processes)
        attach = QPushButton("Подключиться")
        attach.setObjectName("Accent")
        attach.clicked.connect(self.attach_process)
        row.addWidget(self.process_filter, 1)
        row.addWidget(self.processes, 2)
        row.addWidget(refresh)
        row.addWidget(attach)
        p.addLayout(row)

        scanrow = QHBoxLayout()
        self.value = QLineEdit()
        self.value.setPlaceholderText("Точное текущее значение, например 125")
        self.kind = QComboBox()
        self.kind.addItems(list(FORMATS))
        self.scan_scope = QComboBox()
        self.scan_scope.addItem("Вся читаемая память (до 1 ГБ)", "all")
        self.scan_scope.addItem("Только EXE/DLL-модули", "modules")
        first = QPushButton("Первый поиск")
        first.setObjectName("Accent")
        first.clicked.connect(self.first_scan)
        refine = QPushButton("Уточнить")
        refine.clicked.connect(self.refine_scan)
        clear = QPushButton("Очистить")
        clear.clicked.connect(self.clear_results)
        scanrow.addWidget(self.value, 2)
        scanrow.addWidget(self.kind)
        scanrow.addWidget(self.scan_scope)
        scanrow.addWidget(first)
        scanrow.addWidget(refine)
        scanrow.addWidget(clear)
        p.addLayout(scanrow)
        layout.addWidget(panel)

        self.results = QTableWidget(0, 3)
        self.results.setHorizontalHeaderLabels(["Адрес", "Значение", "Модуль"])
        self.results.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.results.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.results.setSelectionMode(QAbstractItemView.SingleSelection)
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
        controls = QHBoxLayout()
        self.save_filter = QLineEdit()
        self.save_filter.setPlaceholderText("Фильтр по имени или пути файла...")
        self.save_filter.textChanged.connect(self._populate_save_list)
        refresh = QPushButton("Найти сохранения")
        refresh.setObjectName("Accent")
        refresh.clicked.connect(self.refresh_saves)
        controls.addWidget(self.save_filter, 1)
        controls.addWidget(refresh)
        layout.addLayout(controls)

        split = QHBoxLayout()
        self.save_list = QListWidget()
        self.save_list.setMinimumWidth(300)
        self.save_list.currentItemChanged.connect(self.open_selected_save)
        split.addWidget(self.save_list, 1)

        editor_panel, ep = self._panel()
        self.save_path_label = QLabel("Выбери текстовый файл сохранения слева")
        self.save_path_label.setObjectName("Muted")
        self.save_path_label.setWordWrap(True)
        ep.addWidget(self.save_path_label)
        self.save_editor = QPlainTextEdit()
        self.save_editor.setPlaceholderText("Содержимое JSON / INI / CFG / XML / TXT появится здесь...")
        self.save_editor.setLineWrapMode(QPlainTextEdit.NoWrap)
        ep.addWidget(self.save_editor, 1)
        actions = QHBoxLayout()
        backup = QPushButton("Создать копию")
        backup.clicked.connect(self.backup_selected)
        self.save_save_button = QPushButton("Сохранить изменения")
        self.save_save_button.setObjectName("Accent")
        self.save_save_button.clicked.connect(self.save_editor_content)
        self.save_save_button.setEnabled(False)
        reload_button = QPushButton("Перечитать файл")
        reload_button.clicked.connect(self.reload_selected_save)
        actions.addWidget(backup)
        actions.addStretch()
        actions.addWidget(reload_button)
        actions.addWidget(self.save_save_button)
        ep.addLayout(actions)
        split.addWidget(editor_panel, 2)
        layout.addLayout(split, 1)

        note = QLabel("Встроенное редактирование доступно для JSON, INI, CFG, XML и TXT до 2 МБ. Перед каждой записью создаётся резервная копия. Бинарные .sav/.dat можно найти и скопировать, но их формат зависит от игры.")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.refresh_saves()
        return page

    def _about_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        label = QLabel(
            "Universal Game Trainer — инструмент для одиночных офлайн-игр.\n\n"
            "Сканер ищет точные значения в загруженных EXE/DLL-модулях или во всей доступной для чтения памяти процесса (лимит 1 ГБ за проход). Поиск по всей памяти может занять время; адреса динамических объектов могут меняться после перезапуска игры. Автоматического распознавания игровых переменных Unity/Unreal нет.\n\n"
            "Менеджер сохранений ищет распространённые папки Windows, создаёт резервные копии и редактирует поддерживаемые текстовые форматы. Бинарные и зашифрованные сейвы требуют отдельного анализа формата игры.\n\n"
            "Используйте только в одиночных офлайн-играх. Не подключайтесь к онлайн-играм или процессам с античитом. Перед изменениями проверяйте выбранный файл и сохраняйте резервные копии."
        )
        label.setWordWrap(True)
        layout.addWidget(label)
        layout.addStretch()
        return page

    def refresh_processes(self):
        needle = self.process_filter.text().strip().lower() if hasattr(self, "process_filter") else ""
        selected = self.processes.currentData() if hasattr(self, "processes") else None
        entries = []
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                name = proc.info["name"] or "Unknown"
                pid = proc.info["pid"]
                if needle and needle not in name.lower():
                    continue
                entries.append((name.lower(), name, pid))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        self.processes.blockSignals(True)
        self.processes.clear()
        for _, name, pid in sorted(entries):
            self.processes.addItem(f"{name}  (PID {pid})", pid)
            if pid == selected:
                self.processes.setCurrentIndex(self.processes.count() - 1)
        self.processes.blockSignals(False)

    def attach_process(self):
        pid = self.processes.currentData()
        if not pid:
            QMessageBox.warning(self, "Нет процесса", "Не найден процесс. Измени фильтр или обнови список.")
            return
        try:
            self.scanner.attach(int(pid))
            self.status.setText(f"● Подключено: PID {pid}")
            self.status.setStyleSheet("color:#65d69a;font-weight:600;")
            self.clear_results()
            QMessageBox.information(self, "Подключено", f"Подключение к PID {pid} выполнено. Можно выбрать сканирование модулей или читаемой памяти процесса.")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка подключения", str(exc))

    def _parse_value(self, field: QLineEdit | None = None):
        raw = (field or self.value).text().strip()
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

    def clear_results(self):
        self.results.setRowCount(0)
        self.scanner.results = []
        if self.scanner.pid:
            self.status.setText(f"● Подключено: PID {self.scanner.pid}")

    def first_scan(self):
        try:
            rows = self.scanner.first_scan(self._parse_value(), self.kind.currentText(), self.scan_scope.currentData())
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
            raw = self.new_value.text().strip()
            if not raw:
                raise ValueError("Введите новое значение.")
            kind = self.kind.currentText()
            value = float(raw) if kind.startswith("Float") else int(raw, 10)
            answer = QMessageBox.question(
                self, "Подтверждение записи",
                f"Записать {value} по адресу 0x{address:X}? Это может привести к сбою игры.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if answer != QMessageBox.Yes:
                return
            self.scanner.write(address, value, kind)
            self.results.item(row, 1).setText(str(value))
            QMessageBox.information(self, "Готово", "Значение записано. Проверь результат в игре.")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка записи", str(exc))

    def refresh_saves(self):
        self.save_paths = discover_saves()
        self._populate_save_list()

    def _populate_save_list(self):
        if not hasattr(self, "save_list"):
            return
        needle = self.save_filter.text().strip().lower()
        current = self.current_save
        self.save_list.blockSignals(True)
        self.save_list.clear()
        visible = []
        for path in self.save_paths:
            if needle and needle not in str(path).lower():
                continue
            visible.append(path)
            item = QListWidgetItem(str(path))
            item.setData(Qt.UserRole, str(path))
            if path == current:
                item.setSelected(True)
            self.save_list.addItem(item)
        self.save_list.blockSignals(False)
        if not visible:
            self.save_list.addItem("Подходящие файлы не найдены.")

    def open_selected_save(self, current, previous=None):
        if current is None:
            return
        raw_path = current.data(Qt.UserRole)
        if not raw_path:
            return
        path = Path(raw_path)
        self.current_save = path
        self.save_path_label.setText(str(path))
        self.save_editor.clear()
        self.save_save_button.setEnabled(False)
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            self.save_editor.setPlaceholderText("Этот файл бинарный или не поддерживается встроенным редактором. Можно создать резервную копию.")
            self.save_editor.setPlainText("")
            self.save_path_label.setText(f"{path}  •  только просмотр метаданных / резервное копирование")
            return
        try:
            content = read_text_save(path)
            self.save_editor.setPlainText(content)
            self.save_save_button.setEnabled(True)
        except Exception as exc:
            self.save_editor.setPlaceholderText(str(exc))

    def reload_selected_save(self):
        if self.current_save is None:
            QMessageBox.warning(self, "Файл не выбран", "Сначала выбери файл сохранения.")
            return
        answer = QMessageBox.question(
            self, "Перечитать файл",
            "Несохранённые изменения в редакторе будут потеряны. Продолжить?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if answer == QMessageBox.Yes:
            try:
                self.save_editor.setPlainText(read_text_save(self.current_save))
            except Exception as exc:
                QMessageBox.critical(self, "Ошибка чтения", str(exc))

    def save_editor_content(self):
        path = self.current_save
        if path is None or path.suffix.lower() not in TEXT_EXTENSIONS:
            QMessageBox.warning(self, "Файл не поддерживается", "Выбери текстовый файл сохранения.")
            return
        content = self.save_editor.toPlainText()
        try:
            suffix = path.suffix.lower()
            if suffix == ".json":
                json.loads(content)
            elif suffix == ".xml":
                ET.fromstring(content)
        except (json.JSONDecodeError, ET.ParseError) as exc:
            QMessageBox.warning(self, "Ошибка формата", f"Содержимое не прошло проверку JSON/XML:\n{exc}")
            return
        answer = QMessageBox.question(
            self, "Подтверждение сохранения",
            f"Перезаписать файл? Перед этим будет создана копия.\n\n{path}",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if answer != QMessageBox.Yes:
            return
        try:
            backup = write_text_save(path, content)
            QMessageBox.information(self, "Сохранено", f"Файл обновлён.\nРезервная копия:\n{backup}")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка сохранения", str(exc))

    def backup_selected(self):
        item = self.save_list.currentItem()
        raw_path = item.data(Qt.UserRole) if item else None
        if not raw_path:
            QMessageBox.warning(self, "Нет файла", "Выбери найденный файл сохранения.")
            return
        try:
            destination = backup_file(Path(raw_path))
            QMessageBox.information(self, "Резервная копия создана", str(destination))
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка", str(exc))

    def closeEvent(self, event):
        self.scanner.detach()
        event.accept()
