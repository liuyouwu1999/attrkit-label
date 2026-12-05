# anylabeling/views/labeling/widgets/attr_propagate_dialog.py
"""跨帧属性延续：参数对话框 + 进度 + 结果报告。"""
import os

from PyQt6 import QtWidgets


class AttrPropagateDialog(QtWidgets.QDialog):
    def __init__(self, parent, labels_config):
        super().__init__(parent)
        self.labels_config = labels_config  # {label: {attr: [options]}}
        self.setWindowTitle(self.tr("跨帧延续属性"))
        self.n_spin = QtWidgets.QSpinBox()
        self.n_spin.setRange(1, 1000)
        self.n_spin.setValue(20)
        self.iou_spin = QtWidgets.QDoubleSpinBox()
        self.iou_spin.setRange(0.1, 1.0)
        self.iou_spin.setSingleStep(0.05)
        self.iou_spin.setValue(0.5)
        self.attr_checks = {}  # attr_name -> QCheckBox

        form = QtWidgets.QFormLayout(self)
        form.addRow(self.tr("延续帧数 (N):"), self.n_spin)
        form.addRow(self.tr("IoU 匹配阈值:"), self.iou_spin)
        box = QtWidgets.QGroupBox(self.tr("要应用的属性"))
        grid = QtWidgets.QGridLayout(box)
        row = 0
        for label, attrs in labels_config.items():
            for attr in attrs:
                cb = QtWidgets.QCheckBox(f"{label}.{attr}")
                cb.setChecked(True)
                self.attr_checks[f"{label}.{attr}"] = cb
                grid.addWidget(cb, row, 0)
                row += 1
        form.addRow(box)
        btns = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def params(self):
        keys = set()
        for name, cb in self.attr_checks.items():
            if cb.isChecked():
                label, attr = name.split(".", 1)
                keys.add((label, attr))
        return self.n_spin.value(), self.iou_spin.value(), keys


class AttrPropagateReportDialog(QtWidgets.QDialog):
    """延续结果报告：双击行跳转到该图。"""

    def __init__(self, parent, rows):
        super().__init__(parent)
        self.rows = rows  # [(img_path, status, detail)]
        self.setWindowTitle(self.tr("延续结果"))
        self.resize(720, 420)
        v = QtWidgets.QVBoxLayout(self)
        self.table = QtWidgets.QTableWidget(len(rows), 3)
        self.table.setHorizontalHeaderLabels(
            [self.tr("图片"), self.tr("状态"), self.tr("明细")])
        for r, (img, status, detail) in enumerate(rows):
            for c, val in enumerate([os.path.basename(img or "-"), status, detail]):
                self.table.setItem(r, c, QtWidgets.QTableWidgetItem(str(val)))
        self.table.cellDoubleClicked.connect(self._jump)
        v.addWidget(self.table)
        btn = QtWidgets.QPushButton(self.tr("关闭"))
        btn.clicked.connect(self.accept)
        v.addWidget(btn)

    def _jump(self, row, _col):
        img = self.rows[row][0]
        if not img:
            return
        self.accept()
        self.parent().load_file(img)
