# -*- coding: utf-8 -*-
# =========================================================================
# Plugin: igz_soapbubble
# Arquivo: core/dialogs.py
# Descrição: Dialogs for Soap Bubble with English default keys/labels,
#            group creation toggle, and face orientation control.
# =========================================================================
"""Dialogs for Soap Bubble plugin."""

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QRubberBand,
    QSlider,
    QSpinBox,
    QVBoxLayout,
)

MODE_FROM_SELECTION = "from_selection"
MODE_PNEUMATIC = "pneumatic"
MODE_HYPER_PARABOLOID = "hyper_paraboloid"
MODE_SADDLE = "saddle"

HIGH_DENSITY_DIVISIONS = 48

DEFAULT_DIALOG_STRINGS = {
    "WIN_CREATE_TITLE": "Soap Bubble — Create Surface",
    "INFO_HAS_SELECTION": (
        "Contour detected in current selection: choose 'From Selected 3D Contour' "
        "to build a skin over the existing 3D boundary while keeping it editable."
    ),
    "INFO_NO_SELECTION": (
        "No active contour selection detected: generate a parametric surface or "
        "select 3D edges/contour in the Viewport and run again."
    ),
    "LBL_SURFACE_TYPE": "Surface type:",
    "MODE_FROM_SELECTION": "From Selected 3D Contour",
    "MODE_PNEUMATIC": "Pneumatic / Circular Bubble",
    "MODE_HYPER_PARABOLOID": "Hyperbolic Paraboloid",
    "MODE_SADDLE": "Saddle Surface",
    "LBL_RADIUS": "Radius / Half-width:",
    "LBL_HEIGHT": "Height / Bulge:",
    "LBL_SUBDIVISIONS": "Mesh subdivisions:",
    "LBL_DENSITY": "Estimated density:",
    "DENSITY_FMT": "{verts} vertices · {faces} faces ({tris} triangles)",
    "LBL_RELAX_STEPS": "Relaxation steps:",
    "LBL_CREATE_GROUP": "Create surface as a group",
    "LBL_FLIP_NORMALS": "Flip face orientation (front face up)",
    "WARN_HIGH_DENSITY": (
        "Warning: {divisions} subdivisions create {faces} faces. Higher values "
        "increase mesh size and generation time."
    ),
    "WARN_CONFIRM_TITLE": "Soap Bubble — High Mesh Density",
    "WARN_CONFIRM_MSG": (
        "You selected {divisions} subdivisions ({faces} faces).\n"
        "Do you want to create this surface in the Viewport?"
    ),
    "WIN_RESULT_TITLE": "Soap Bubble — Completed",
    "RESULT_CREATE_MSG": (
        "Surface created directly in the Viewport.\n\n"
        "Type: {mode_label}\n"
        "Vertices: {vertices}\n"
        "Faces: {faces}\n"
        "Group: {group_status}{elapsed_line}"
    ),
    "RESULT_GROUP_YES": "Yes",
    "RESULT_GROUP_NO": "No (direct mesh)",
    "RESULT_ELAPSED_FMT": "\nGeneration time: {elapsed_ms:.1f} ms",
    "WIN_PRESSURE_TITLE": "Soap Bubble — Apply Bubble Pressure",
    "INFO_PRESSURE": (
        "Inflate or depress an existing skin/mesh along vertex normals. "
        "Positive values inflate outward; negative values pull inward."
    ),
    "LBL_PRESSURE": "Pressure:",
    "LBL_PRESSURE_STEPS": "Relaxation steps:",
    "RESULT_PRESSURE_MSG": (
        "Bubble pressure applied directly in the Viewport.\n\n"
        "Pressure: {pressure:+.3f} m\n"
        "Vertices updated: {updated_vertices} / {total_vertices}{elapsed_line}"
    ),
}


def _tr_dlg(strings, key, **kwargs):
    template = strings.get(key, DEFAULT_DIALOG_STRINGS.get(key, key))
    return template.format(**kwargs) if kwargs else template


class SoapBubbleDialog(QDialog):
    """Parameter dialog for creating a soap bubble / skin surface in Viewport."""

    def __init__(self, parent=None, has_selection=False, strings=None):
        super().__init__(parent)
        self._has_selection = bool(has_selection)
        self._strings = strings or DEFAULT_DIALOG_STRINGS
        self.setWindowTitle(_tr_dlg(self._strings, "WIN_CREATE_TITLE"))
        self.setModal(True)
        self.setMinimumWidth(440)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        status_key = "INFO_HAS_SELECTION" if self._has_selection else "INFO_NO_SELECTION"
        info = QLabel(_tr_dlg(self._strings, status_key), self)
        info.setWordWrap(True)
        root.addWidget(info)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setSpacing(8)

        self.cb_mode = QComboBox(self)
        self.cb_mode.addItem(
            _tr_dlg(self._strings, "MODE_FROM_SELECTION"), MODE_FROM_SELECTION
        )
        self.cb_mode.addItem(
            _tr_dlg(self._strings, "MODE_PNEUMATIC"), MODE_PNEUMATIC
        )
        self.cb_mode.addItem(
            _tr_dlg(self._strings, "MODE_HYPER_PARABOLOID"), MODE_HYPER_PARABOLOID
        )
        self.cb_mode.addItem(
            _tr_dlg(self._strings, "MODE_SADDLE"), MODE_SADDLE
        )

        self.cb_mode.setCurrentIndex(0 if self._has_selection else 1)
        self.cb_mode.currentIndexChanged.connect(self._on_mode_changed)
        form.addRow(_tr_dlg(self._strings, "LBL_SURFACE_TYPE"), self.cb_mode)

        self.sp_radius = QDoubleSpinBox(self)
        self.sp_radius.setRange(0.05, 10_000.0)
        self.sp_radius.setDecimals(3)
        self.sp_radius.setSuffix(" m")
        self.sp_radius.setValue(5.0)
        form.addRow(_tr_dlg(self._strings, "LBL_RADIUS"), self.sp_radius)

        self.sp_height = QDoubleSpinBox(self)
        self.sp_height.setRange(-10_000.0, 10_000.0)
        self.sp_height.setDecimals(3)
        self.sp_height.setSuffix(" m")
        self.sp_height.setValue(0.0 if self._has_selection else 1.5)
        form.addRow(_tr_dlg(self._strings, "LBL_HEIGHT"), self.sp_height)

        self.sp_subdivisions = QSpinBox(self)
        self.sp_subdivisions.setRange(4, 128)
        self.sp_subdivisions.setSingleStep(2)
        self.sp_subdivisions.setValue(20)
        self.sp_subdivisions.valueChanged.connect(self._update_density_estimate)
        form.addRow(_tr_dlg(self._strings, "LBL_SUBDIVISIONS"), self.sp_subdivisions)

        self.lbl_density = QLabel("", self)
        self.lbl_density.setWordWrap(True)
        form.addRow(_tr_dlg(self._strings, "LBL_DENSITY"), self.lbl_density)

        self.sp_relax_steps = QSpinBox(self)
        self.sp_relax_steps.setRange(0, 300)
        self.sp_relax_steps.setValue(45)
        form.addRow(_tr_dlg(self._strings, "LBL_RELAX_STEPS"), self.sp_relax_steps)

        self.chk_create_group = QCheckBox(_tr_dlg(self._strings, "LBL_CREATE_GROUP"), self)
        self.chk_create_group.setChecked(True)
        form.addRow("", self.chk_create_group)

        self.chk_flip_normals = QCheckBox(_tr_dlg(self._strings, "LBL_FLIP_NORMALS"), self)
        self.chk_flip_normals.setChecked(True)
        form.addRow("", self.chk_flip_normals)

        root.addLayout(form)

        self.lbl_warning = QLabel("", self)
        self.lbl_warning.setWordWrap(True)
        self.lbl_warning.setStyleSheet("color: #b45309; font-weight: bold;")
        root.addWidget(self.lbl_warning)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._on_mode_changed()
        self._update_density_estimate(self.sp_subdivisions.value())

    def _on_mode_changed(self):
        mode = self.cb_mode.currentData()
        is_sel = mode == MODE_FROM_SELECTION
        self.sp_radius.setEnabled(not is_sel)

    def _update_density_estimate(self, n):
        n = int(n)
        n_verts = (n + 1) * (n + 1)
        n_faces = n * n
        n_tris = 2 * n_faces
        self.lbl_density.setText(
            _tr_dlg(
                self._strings,
                "DENSITY_FMT",
                verts=f"{n_verts:,}",
                faces=f"{n_faces:,}",
                tris=f"{n_tris:,}",
            )
        )

        if n > HIGH_DENSITY_DIVISIONS:
            self.lbl_warning.setText(
                _tr_dlg(
                    self._strings,
                    "WARN_HIGH_DENSITY",
                    divisions=n,
                    faces=f"{n_faces:,}",
                )
            )
        else:
            self.lbl_warning.setText("")

    def _on_accept(self):
        n = int(self.sp_subdivisions.value())
        if n > HIGH_DENSITY_DIVISIONS:
            n_faces = n * n
            resp = QMessageBox.question(
                self,
                _tr_dlg(self._strings, "WARN_CONFIRM_TITLE"),
                _tr_dlg(
                    self._strings,
                    "WARN_CONFIRM_MSG",
                    divisions=n,
                    faces=f"{n_faces:,}",
                ),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if resp != QMessageBox.Yes:
                return
        self.accept()

    def parametros(self) -> dict:
        return {
            "mode": self.cb_mode.currentData(),
            "radius": float(self.sp_radius.value()),
            "height": float(self.sp_height.value()),
            "subdivisions": int(self.sp_subdivisions.value()),
            "relax_steps": int(self.sp_relax_steps.value()),
            "create_group": bool(self.chk_create_group.isChecked()),
            "flip_normals": bool(self.chk_flip_normals.isChecked()),
        }


class BubblePressureDialog(QDialog):
    """Dialog with zero-centered slider, QRubberBand indicator, and live preview."""

    SLIDER_SCALE = 100.0  # 100 slider units = 1.000 m (-5.00 m to +5.00 m)
    SLIDER_MIN = -1000
    SLIDER_MAX = 1000

    def __init__(self, parent=None, strings=None, on_preview=None):
        super().__init__(parent)
        self._strings = strings or DEFAULT_DIALOG_STRINGS
        self._on_preview = on_preview
        self.setWindowTitle(_tr_dlg(self._strings, "WIN_PRESSURE_TITLE"))
        self.setModal(False)
        self.setWindowModality(Qt.NonModal)
        self.setMinimumWidth(440)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        info = QLabel(_tr_dlg(self._strings, "INFO_PRESSURE"), self)
        info.setWordWrap(True)
        root.addWidget(info)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setSpacing(8)

        slider_col = QVBoxLayout()
        slider_col.setSpacing(2)

        slider_row = QHBoxLayout()
        slider_row.setSpacing(8)

        self.sld_pressure = QSlider(Qt.Horizontal, self)
        self.sld_pressure.setRange(self.SLIDER_MIN, self.SLIDER_MAX)
        self.sld_pressure.setValue(0)
        self.sld_pressure.setTickPosition(QSlider.TicksBelow)
        self.sld_pressure.setTickInterval(100)
        self.sld_pressure.valueChanged.connect(self._on_pressure_changed)
        slider_row.addWidget(self.sld_pressure, 1)

        self.lbl_pressure_val = QLabel("+0.000 m", self)
        self.lbl_pressure_val.setMinimumWidth(78)
        self.lbl_pressure_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        slider_row.addWidget(self.lbl_pressure_val)

        self.btn_zero = QPushButton("0", self)
        self.btn_zero.setFixedWidth(28)
        self.btn_zero.clicked.connect(lambda: self.sld_pressure.setValue(0))
        slider_row.addWidget(self.btn_zero)

        slider_col.addLayout(slider_row)

        # Rubber band visual indicator anchored at center (0)
        self._band_track = QLabel(self)
        self._band_track.setFixedHeight(8)
        self._band_track.setStyleSheet(
            "background: rgba(128,128,128,0.15); border-radius: 3px;"
        )
        self._rubber_band = QRubberBand(QRubberBand.Rectangle, self._band_track)
        self._rubber_band.show()
        slider_col.addWidget(self._band_track)

        form.addRow(_tr_dlg(self._strings, "LBL_PRESSURE"), slider_col)

        self.sp_relax_steps = QSpinBox(self)
        self.sp_relax_steps.setRange(0, 300)
        self.sp_relax_steps.setValue(25)
        self.sp_relax_steps.valueChanged.connect(lambda _v: self._emit_preview())
        form.addRow(_tr_dlg(self._strings, "LBL_PRESSURE_STEPS"), self.sp_relax_steps)

        root.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._update_rubber_band(0)

    def showEvent(self, event):
        super().showEvent(event)
        self._update_rubber_band(self.sld_pressure.value())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_rubber_band(self.sld_pressure.value())

    def _update_rubber_band(self, value: int):
        w = max(1, self._band_track.width())
        h = self._band_track.height()
        center_x = w // 2
        span = max(self.SLIDER_MAX, abs(self.SLIDER_MIN))
        offset = int((value / span) * (w // 2))
        if offset >= 0:
            rect = QRect(center_x, 0, max(2 if value > 0 else 0, offset), h)
        else:
            width = max(2, abs(offset))
            rect = QRect(max(0, center_x - width), 0, width, h)
        self._rubber_band.setGeometry(rect)

    def current_pressure(self) -> float:
        return float(self.sld_pressure.value()) / self.SLIDER_SCALE

    def _on_pressure_changed(self, value: int):
        p = float(value) / self.SLIDER_SCALE
        self.lbl_pressure_val.setText(f"{p:+.3f} m")
        self._update_rubber_band(value)
        self._emit_preview()

    def _emit_preview(self):
        if callable(self._on_preview):
            self._on_preview(self.current_pressure(), int(self.sp_relax_steps.value()))

    def parametros(self) -> dict:
        return {
            "pressure": self.current_pressure(),
            "relax_steps": int(self.sp_relax_steps.value()),
        }
        

class ResultDialog(QDialog):
    """Result confirmation dialog for surface creation or pressure application."""

    def __init__(
        self,
        mode_label=None,
        n_vertices=0,
        n_faces=0,
        elapsed_ms=None,
        created_in_group=False,
        pressure=None,
        updated_vertices=None,
        total_vertices=None,
        parent=None,
        strings=None,
    ):
        super().__init__(parent)
        self._strings = strings or DEFAULT_DIALOG_STRINGS
        self.setWindowTitle(_tr_dlg(self._strings, "WIN_RESULT_TITLE"))
        self.setModal(True)
        self.setMinimumWidth(390)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        elapsed_line = (
            _tr_dlg(self._strings, "RESULT_ELAPSED_FMT", elapsed_ms=elapsed_ms)
            if elapsed_ms is not None
            else ""
        )

        if pressure is not None:
            text = _tr_dlg(
                self._strings,
                "RESULT_PRESSURE_MSG",
                pressure=pressure,
                updated_vertices=updated_vertices,
                total_vertices=total_vertices,
                elapsed_line=elapsed_line,
            )
        else:
            group_status = _tr_dlg(
                self._strings,
                "RESULT_GROUP_YES" if created_in_group else "RESULT_GROUP_NO",
            )
            text = _tr_dlg(
                self._strings,
                "RESULT_CREATE_MSG",
                mode_label=mode_label or "",
                vertices=n_vertices,
                faces=n_faces,
                group_status=group_status,
                elapsed_line=elapsed_line,
            )

        msg = QLabel(text, self)
        msg.setWordWrap(True)
        msg.setTextInteractionFlags(Qt.TextSelectableByMouse)
        root.addWidget(msg)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok, self)
        buttons.accepted.connect(self.accept)
        root.addWidget(buttons)