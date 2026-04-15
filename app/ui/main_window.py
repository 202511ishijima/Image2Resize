from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.batch_processor import BatchProcessor
from app.core.image_processor import ImageProcessError, ImageProcessor
from app.models.settings import ProcessSettings, ResizeMode
from app.utils.app_settings import AppSettingsStore
from app.utils.file_utils import SUPPORTED_EXTENSIONS
from app.widgets.image_preview import ImagePreviewWidget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Image2Resize")
        self.resize(1200, 760)

        self.image_processor = ImageProcessor()
        self.batch_processor = BatchProcessor(self.image_processor)
        self.settings_store = AppSettingsStore()
        self._loading_settings = False
        self._last_auto_save_error: str = ""

        self._build_ui()
        self._connect_signals()
        self._load_persisted_settings()
        self._update_mode_ui()
        self._update_resize_mode_ui()

        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._auto_save_settings_silent)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)

        top_group = self._create_top_group()
        root_layout.addWidget(top_group)

        main_layout = QHBoxLayout()
        root_layout.addLayout(main_layout, stretch=1)

        left_group = self._create_settings_group()
        main_layout.addWidget(left_group, stretch=0)

        self.preview = ImagePreviewWidget()
        main_layout.addWidget(self.preview, stretch=1)

        bottom_group = self._create_bottom_group()
        root_layout.addWidget(bottom_group)

    def _create_top_group(self) -> QGroupBox:
        group = QGroupBox("入力 / 保存先")
        layout = QGridLayout(group)

        self.mode_single_radio = QRadioButton("単体処理")
        self.mode_batch_radio = QRadioButton("一括処理")
        self.mode_single_radio.setChecked(True)

        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.mode_single_radio)
        self.mode_group.addButton(self.mode_batch_radio)

        mode_layout = QHBoxLayout()
        mode_layout.addWidget(self.mode_single_radio)
        mode_layout.addWidget(self.mode_batch_radio)
        mode_layout.addStretch()

        layout.addWidget(QLabel("処理モード"), 0, 0)
        layout.addLayout(mode_layout, 0, 1, 1, 2)

        self.single_input_edit = QLineEdit()
        self.single_input_edit.setPlaceholderText("単体処理: 画像ファイルを選択")
        self.single_input_btn = QPushButton("参照")

        layout.addWidget(QLabel("単体画像"), 1, 0)
        layout.addWidget(self.single_input_edit, 1, 1)
        layout.addWidget(self.single_input_btn, 1, 2)

        self.batch_input_edit = QLineEdit()
        self.batch_input_edit.setPlaceholderText("一括処理: 入力フォルダを選択")
        self.batch_input_btn = QPushButton("参照")

        layout.addWidget(QLabel("一括入力フォルダ"), 2, 0)
        layout.addWidget(self.batch_input_edit, 2, 1)
        layout.addWidget(self.batch_input_btn, 2, 2)

        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("保存先フォルダを選択")
        self.output_btn = QPushButton("参照")

        layout.addWidget(QLabel("保存先フォルダ"), 3, 0)
        layout.addWidget(self.output_edit, 3, 1)
        layout.addWidget(self.output_btn, 3, 2)

        layout.setColumnStretch(1, 1)
        return group

    def _create_settings_group(self) -> QGroupBox:
        group = QGroupBox("処理設定")
        layout = QVBoxLayout(group)

        resize_group = QGroupBox("リサイズ")
        resize_form = QFormLayout(resize_group)

        self.resize_mode_combo = QComboBox()
        self.resize_mode_combo.addItem("なし（リサイズしない）", ResizeMode.NONE)
        self.resize_mode_combo.addItem("倍率指定", ResizeMode.SCALE)
        self.resize_mode_combo.addItem("幅指定", ResizeMode.WIDTH)
        self.resize_mode_combo.addItem("高さ指定", ResizeMode.HEIGHT)
        self.resize_mode_combo.addItem("長辺指定", ResizeMode.LONG_EDGE)
        self.resize_mode_combo.setCurrentIndex(1)

        self.scale_spin = QSpinBox()
        self.scale_spin.setRange(1, 5000)
        self.scale_spin.setValue(100)
        self.scale_spin.setSuffix(" %")

        self.width_spin = QSpinBox()
        self.width_spin.setRange(1, 30000)
        self.width_spin.setValue(1920)

        self.height_spin = QSpinBox()
        self.height_spin.setRange(1, 30000)
        self.height_spin.setValue(1080)

        self.long_edge_spin = QSpinBox()
        self.long_edge_spin.setRange(1, 30000)
        self.long_edge_spin.setValue(1920)

        resize_form.addRow("方式", self.resize_mode_combo)
        resize_form.addRow("倍率", self.scale_spin)
        resize_form.addRow("幅", self.width_spin)
        resize_form.addRow("高さ", self.height_spin)
        resize_form.addRow("長辺", self.long_edge_spin)

        crop_group = QGroupBox("切り抜き（単体処理のみ）")
        crop_form = QFormLayout(crop_group)

        self.crop_enable_check = QCheckBox("切り抜きを有効化")
        self.crop_width_spin = QSpinBox()
        self.crop_width_spin.setRange(1, 30000)
        self.crop_width_spin.setValue(800)

        self.crop_height_spin = QSpinBox()
        self.crop_height_spin.setRange(1, 30000)
        self.crop_height_spin.setValue(800)

        crop_form.addRow(self.crop_enable_check)
        crop_form.addRow("切り抜き幅", self.crop_width_spin)
        crop_form.addRow("切り抜き高さ", self.crop_height_spin)

        save_group = QGroupBox("保存")
        save_form = QFormLayout(save_group)

        self.remove_metadata_check = QCheckBox("メタデータを削除して保存")
        self.remove_metadata_check.setChecked(True)

        self.jpg_quality_spin = QSpinBox()
        self.jpg_quality_spin.setRange(1, 100)
        self.jpg_quality_spin.setValue(95)

        self.overwrite_check = QCheckBox("上書き保存（元ファイルを置き換える）")

        save_form.addRow(self.remove_metadata_check)
        save_form.addRow("JPG品質", self.jpg_quality_spin)
        save_form.addRow(self.overwrite_check)

        layout.addWidget(resize_group)
        layout.addWidget(crop_group)
        layout.addWidget(save_group)
        layout.addStretch()

        return group

    def _create_bottom_group(self) -> QGroupBox:
        group = QGroupBox("実行")
        layout = QVBoxLayout(group)

        self.run_btn = QPushButton("処理を実行")
        self.run_btn.setMinimumHeight(42)

        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setPlaceholderText("ここに処理ログが表示されます")

        layout.addWidget(self.run_btn)
        layout.addWidget(self.log_edit)

        return group

    def _connect_signals(self) -> None:
        self.mode_single_radio.toggled.connect(self._update_mode_ui)
        self.mode_single_radio.toggled.connect(self._on_setting_changed)
        self.mode_batch_radio.toggled.connect(self._on_setting_changed)

        self.single_input_btn.clicked.connect(self._select_single_file)
        self.batch_input_btn.clicked.connect(self._select_batch_folder)
        self.output_btn.clicked.connect(self._select_output_folder)

        self.resize_mode_combo.currentIndexChanged.connect(self._update_resize_mode_ui)
        self.resize_mode_combo.currentIndexChanged.connect(self._on_setting_changed)

        self.crop_enable_check.toggled.connect(self._sync_crop_to_preview)
        self.crop_width_spin.valueChanged.connect(self._sync_crop_to_preview)
        self.crop_height_spin.valueChanged.connect(self._sync_crop_to_preview)
        self.overwrite_check.toggled.connect(self._on_overwrite_toggled)
        self.crop_enable_check.toggled.connect(self._on_setting_changed)
        self.crop_width_spin.valueChanged.connect(self._on_setting_changed)
        self.crop_height_spin.valueChanged.connect(self._on_setting_changed)
        self.overwrite_check.toggled.connect(self._on_setting_changed)

        self.single_input_edit.textChanged.connect(self._sync_output_for_overwrite_mode)
        self.batch_input_edit.textChanged.connect(self._sync_output_for_overwrite_mode)
        self.single_input_edit.textChanged.connect(self._on_setting_changed)
        self.batch_input_edit.textChanged.connect(self._on_setting_changed)
        self.output_edit.textChanged.connect(self._on_setting_changed)
        self.scale_spin.valueChanged.connect(self._on_setting_changed)
        self.width_spin.valueChanged.connect(self._on_setting_changed)
        self.height_spin.valueChanged.connect(self._on_setting_changed)
        self.long_edge_spin.valueChanged.connect(self._on_setting_changed)
        self.remove_metadata_check.toggled.connect(self._on_setting_changed)
        self.jpg_quality_spin.valueChanged.connect(self._on_setting_changed)

        self.run_btn.clicked.connect(self._run_processing)

    def _is_single_mode(self) -> bool:
        return self.mode_single_radio.isChecked()

    def _update_mode_ui(self) -> None:
        single_mode = self._is_single_mode()

        self.single_input_edit.setEnabled(single_mode)
        self.single_input_btn.setEnabled(single_mode)

        self.batch_input_edit.setEnabled(not single_mode)
        self.batch_input_btn.setEnabled(not single_mode)

        self.crop_enable_check.setEnabled(single_mode)
        self.crop_width_spin.setEnabled(single_mode and self.crop_enable_check.isChecked())
        self.crop_height_spin.setEnabled(single_mode and self.crop_enable_check.isChecked())

        self.preview.set_crop_enabled(single_mode and self.crop_enable_check.isChecked())
        self._sync_output_for_overwrite_mode()

    def _update_resize_mode_ui(self) -> None:
        mode = self._get_resize_mode()

        self.scale_spin.setEnabled(mode == ResizeMode.SCALE)
        self.width_spin.setEnabled(mode == ResizeMode.WIDTH)
        self.height_spin.setEnabled(mode == ResizeMode.HEIGHT)
        self.long_edge_spin.setEnabled(mode == ResizeMode.LONG_EDGE)

    def _sync_crop_to_preview(self) -> None:
        enabled = self._is_single_mode() and self.crop_enable_check.isChecked()
        self.crop_width_spin.setEnabled(enabled)
        self.crop_height_spin.setEnabled(enabled)

        self.preview.set_crop_size(self.crop_width_spin.value(), self.crop_height_spin.value())
        self.preview.set_crop_enabled(enabled)

    def _on_overwrite_toggled(self, checked: bool) -> None:
        self.output_edit.setEnabled(not checked)
        self.output_btn.setEnabled(not checked)
        self._sync_output_for_overwrite_mode()

    def _sync_output_for_overwrite_mode(self) -> None:
        if not self.overwrite_check.isChecked():
            return

        if self._is_single_mode():
            input_text = self.single_input_edit.text().strip()
            if input_text:
                self.output_edit.setText(str(Path(input_text).parent))
            else:
                self.output_edit.clear()
        else:
            input_text = self.batch_input_edit.text().strip()
            self.output_edit.setText(input_text if input_text else "")

    def _select_single_file(self) -> None:
        filter_text = "Images (*.jpg *.jpeg *.png)"
        file_path, _ = QFileDialog.getOpenFileName(self, "画像を選択", "", filter_text)
        if not file_path:
            return

        self.single_input_edit.setText(file_path)
        ok = self.preview.set_image(Path(file_path))
        if not ok:
            self._append_log(f"[ERROR] プレビューを読み込めません: {file_path}")

    def _select_batch_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "入力フォルダを選択")
        if folder:
            self.batch_input_edit.setText(folder)

    def _select_output_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "保存先フォルダを選択")
        if folder:
            self.output_edit.setText(folder)

    def _build_settings(self, force_disable_crop: bool = False) -> ProcessSettings:
        resize_mode = self._get_resize_mode()
        crop_enabled = self._is_single_mode() and self.crop_enable_check.isChecked() and not force_disable_crop

        return ProcessSettings(
            resize_mode=resize_mode,
            scale_percent=float(self.scale_spin.value()),
            width=self.width_spin.value(),
            height=self.height_spin.value(),
            long_edge=self.long_edge_spin.value(),
            crop_enabled=crop_enabled,
            crop_width=self.crop_width_spin.value(),
            crop_height=self.crop_height_spin.value(),
            remove_metadata=self.remove_metadata_check.isChecked(),
            jpg_quality=self.jpg_quality_spin.value(),
            overwrite=self.overwrite_check.isChecked(),
        )

    def _run_processing(self) -> None:
        if self.overwrite_check.isChecked():
            output_dir = Path(".")
        else:
            output_text = self.output_edit.text().strip()
            if not output_text:
                self._show_error("保存先フォルダを指定してください")
                return

            output_dir = Path(output_text)

        if self._is_single_mode():
            self._run_single(output_dir)
        else:
            self._run_batch(output_dir)

    def _run_single(self, output_dir: Path) -> None:
        input_text = self.single_input_edit.text().strip()
        if not input_text:
            self._show_error("単体画像を指定してください")
            return

        input_path = Path(input_text)
        if input_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            self._show_error("対応形式は jpg / jpeg / png のみです")
            return

        settings = self._build_settings(force_disable_crop=False)
        if settings.overwrite:
            output_dir = input_path.parent
        if settings.crop_enabled and not self.preview.is_same_image(input_path):
            self.preview.set_image(input_path)
            self.preview.set_crop_size(self.crop_width_spin.value(), self.crop_height_spin.value())
            self.preview.set_crop_enabled(True)
        crop_rect = self.preview.get_crop_rect() if settings.crop_enabled else None

        if settings.crop_enabled and crop_rect is None:
            self._show_error("切り抜き枠が設定されていません。画像と切り抜きサイズを確認してください")
            return

        try:
            result = self.image_processor.process_single(
                input_path=input_path,
                output_dir=output_dir,
                settings=settings,
                crop_rect=crop_rect,
            )
            self._append_log(f"[OK] {result.input_path} -> {result.output_path}")
        except ImageProcessError as ex:
            self._append_log(f"[ERROR] {ex}")
            self._show_error(str(ex))
        except Exception as ex:
            self._append_log(f"[ERROR] 予期しないエラー: {ex}")
            self._show_error(f"予期しないエラー: {ex}")

    def _run_batch(self, output_dir: Path) -> None:
        input_text = self.batch_input_edit.text().strip()
        if not input_text:
            self._show_error("一括入力フォルダを指定してください")
            return

        input_dir = Path(input_text)
        settings = self._build_settings(force_disable_crop=True)
        if settings.overwrite:
            output_dir = input_dir

        try:
            summary = self.batch_processor.process_folder(
                input_dir=input_dir,
                output_dir=output_dir,
                settings=settings,
            )

            self._append_log(f"[INFO] 一括処理完了: 成功 {len(summary.success)} 件")
            if summary.skipped:
                self._append_log(f"[WARN] スキップ {len(summary.skipped)} 件")
                for item in summary.skipped:
                    self._append_log(f"  - {item}")
            else:
                self._append_log("[INFO] スキップはありません")

        except ImageProcessError as ex:
            self._append_log(f"[ERROR] {ex}")
            self._show_error(str(ex))
        except Exception as ex:
            self._append_log(f"[ERROR] 予期しないエラー: {ex}")
            self._show_error(f"予期しないエラー: {ex}")

    def _append_log(self, message: str) -> None:
        self.log_edit.append(message)

    def _show_error(self, message: str) -> None:
        QMessageBox.critical(self, "エラー", message)

    def _collect_settings_state(self) -> dict:
        return {
            "mode": "single" if self._is_single_mode() else "batch",
            "batch_input": self.batch_input_edit.text().strip(),
            "output_dir": self.output_edit.text().strip(),
            "resize_mode": self._get_resize_mode().value,
            "scale_percent": self.scale_spin.value(),
            "width": self.width_spin.value(),
            "height": self.height_spin.value(),
            "long_edge": self.long_edge_spin.value(),
            "crop_enabled": self.crop_enable_check.isChecked(),
            "crop_width": self.crop_width_spin.value(),
            "crop_height": self.crop_height_spin.value(),
            "remove_metadata": self.remove_metadata_check.isChecked(),
            "jpg_quality": self.jpg_quality_spin.value(),
            "overwrite": self.overwrite_check.isChecked(),
        }

    def _get_resize_mode(self) -> ResizeMode:
        data = self.resize_mode_combo.currentData()
        if isinstance(data, ResizeMode):
            return data

        if isinstance(data, str):
            try:
                return ResizeMode(data)
            except ValueError:
                pass

        # フォールバック: 既定値
        return ResizeMode.SCALE

    def closeEvent(self, event: QCloseEvent) -> None:
        try:
            self.settings_store.save(self._collect_settings_state())
            self._append_log(f"[INFO] 終了時に設定を自動保存しました: {self.settings_store.settings_path}")
        except Exception as ex:
            self._append_log(f"[ERROR] 自動保存に失敗: {ex}")
        super().closeEvent(event)

    def _on_setting_changed(self, *args) -> None:
        if self._loading_settings:
            return
        self._auto_save_settings_silent()

    def _auto_save_settings_silent(self) -> None:
        try:
            self.settings_store.save(self._collect_settings_state())
            self._last_auto_save_error = ""
        except Exception as ex:
            error_text = str(ex)
            if error_text != self._last_auto_save_error:
                self._append_log(f"[ERROR] 自動保存に失敗: {error_text}")
                self._last_auto_save_error = error_text

    def _load_persisted_settings(self) -> None:
        state = self.settings_store.load()
        if not state:
            self._append_log("[INFO] 保存済み設定は見つかりませんでした")
            return

        self._loading_settings = True
        try:
            blockers = [
                QSignalBlocker(self.mode_single_radio),
                QSignalBlocker(self.mode_batch_radio),
                QSignalBlocker(self.single_input_edit),
                QSignalBlocker(self.batch_input_edit),
                QSignalBlocker(self.output_edit),
                QSignalBlocker(self.resize_mode_combo),
                QSignalBlocker(self.scale_spin),
                QSignalBlocker(self.width_spin),
                QSignalBlocker(self.height_spin),
                QSignalBlocker(self.long_edge_spin),
                QSignalBlocker(self.crop_enable_check),
                QSignalBlocker(self.crop_width_spin),
                QSignalBlocker(self.crop_height_spin),
                QSignalBlocker(self.remove_metadata_check),
                QSignalBlocker(self.jpg_quality_spin),
                QSignalBlocker(self.overwrite_check),
            ]
            _ = blockers
            mode = state.get("mode", "single")
            self.mode_single_radio.setChecked(mode != "batch")
            self.mode_batch_radio.setChecked(mode == "batch")

            self.single_input_edit.clear()
            self.batch_input_edit.setText(str(state.get("batch_input", "")))
            self.output_edit.setText(str(state.get("output_dir", "")))

            resize_mode_value = str(state.get("resize_mode", ResizeMode.SCALE.value))
            try:
                resize_mode = ResizeMode(resize_mode_value)
                index = -1
                for i in range(self.resize_mode_combo.count()):
                    data = self.resize_mode_combo.itemData(i)
                    if isinstance(data, ResizeMode) and data == resize_mode:
                        index = i
                        break
                    if isinstance(data, str) and data == resize_mode.value:
                        index = i
                        break
                if index >= 0:
                    self.resize_mode_combo.setCurrentIndex(index)
            except ValueError:
                pass

            self.scale_spin.setValue(int(state.get("scale_percent", 100)))
            self.width_spin.setValue(int(state.get("width", 1920)))
            self.height_spin.setValue(int(state.get("height", 1080)))
            self.long_edge_spin.setValue(int(state.get("long_edge", 1920)))

            self.crop_enable_check.setChecked(bool(state.get("crop_enabled", False)))
            self.crop_width_spin.setValue(int(state.get("crop_width", 800)))
            self.crop_height_spin.setValue(int(state.get("crop_height", 800)))

            self.remove_metadata_check.setChecked(bool(state.get("remove_metadata", True)))
            self.jpg_quality_spin.setValue(int(state.get("jpg_quality", 95)))
            self.overwrite_check.setChecked(bool(state.get("overwrite", False)))

            self.preview.clear()

            self._update_resize_mode_ui()
            self._sync_crop_to_preview()
            self._on_overwrite_toggled(self.overwrite_check.isChecked())
            self._update_mode_ui()
        finally:
            self._loading_settings = False
        self._append_log("[INFO] 保存済み設定を読み込みました")
