# anylabeling/views/labeling/widgets/attr_validation_dialog.py
"""F4 属性完整性校验：扫描 image_list 全部 JSON，报告缺属性/非法值。
只报告不修改。"""
import csv

from PyQt6 import QtWidgets


class AttrValidationDialog(QtWidgets.QDialog):
    def __init__(self, parent, rows):
        super().__init__(parent)
        self.rows = rows  # [(img_path, label, kind, detail, shape_idx)]
        self.setWindowTitle(self.tr("属性完整性校验"))
        self.resize(760, 480)
        v = QtWidgets.QVBoxLayout(self)
        self.table = QtWidgets.QTableWidget(len(rows), 4)
        self.table.setHorizontalHeaderLabels(
            [self.tr("图片"), self.tr("类别"), self.tr("问题"), self.tr("明细")])
        for r, (img, label, kind, detail, _idx) in enumerate(rows):
            for c, val in enumerate([img, label, kind, detail]):
                self.table.setItem(r, c, QtWidgets.QTableWidgetItem(str(val)))
        self.table.cellDoubleClicked.connect(self._jump)
        v.addWidget(self.table)
        h = QtWidgets.QHBoxLayout()
        export_btn = QtWidgets.QPushButton(self.tr("导出 CSV"))
        export_btn.clicked.connect(self._export)
        close_btn = QtWidgets.QPushButton(self.tr("关闭"))
        close_btn.clicked.connect(self.reject)
        h.addWidget(export_btn)
        h.addStretch(1)
        h.addWidget(close_btn)
        v.addLayout(h)

    def _jump(self, row, _col):
        img, _label, _kind, _detail, shape_idx = self.rows[row]
        self.reject()
        self.parent().load_file(img)
        if 0 <= shape_idx < len(self.parent().canvas.shapes):
            self.parent().canvas.select_shapes(
                [self.parent().canvas.shapes[shape_idx]])

    def _export(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, self.tr("导出 CSV"), "attribute_validation.csv", "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["image", "label", "issue", "detail"])
            w.writerows([r[:4] for r in self.rows])
