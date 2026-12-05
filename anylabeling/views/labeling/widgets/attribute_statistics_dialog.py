import os
import os.path as osp
import json

from PyQt6 import QtCore
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QProgressDialog,
    QMessageBox,
    QFileDialog,
)

from anylabeling.views.labeling.logger import logger


class AttributeStatisticsDialog(QDialog):
    """Dialog for displaying attribute value statistics"""

    def __init__(self, parent, image_file_list, attributes_config):
        super().__init__(parent)
        self.parent = parent
        self.image_file_list = image_file_list
        self.attributes_config = attributes_config
        self.current_stats = {}

        self.setWindowTitle(self.tr("属性统计"))
        self.resize(800, 600)
        self.init_ui()
        self.populate_table()

    def init_ui(self):
        layout = QVBoxLayout()

        # Category filter
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel(self.tr("类别:")))

        self.category_combo = QComboBox()
        self.category_combo.addItem(self.tr("全部类别"))
        if self.attributes_config:
            self.category_combo.addItems(list(self.attributes_config.keys()))
        self.category_combo.currentTextChanged.connect(self.populate_table)

        filter_layout.addWidget(self.category_combo)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        # Statistics table
        self.table = QTableWidget()
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.table)

        # Buttons
        button_layout = QHBoxLayout()
        export_btn = QPushButton(self.tr("导出 CSV"))
        close_btn = QPushButton(self.tr("关闭"))

        export_btn.clicked.connect(self.export_statistics)
        close_btn.clicked.connect(self.accept)

        button_layout.addStretch()
        button_layout.addWidget(export_btn)
        button_layout.addWidget(close_btn)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def collect_statistics(self):
        """Collect attribute value statistics from all annotation files"""
        stats = {}  # {category: {attribute: {value: count}}}

        if not self.image_file_list:
            return stats

        # Show progress dialog
        progress = QProgressDialog(
            self.tr("正在分析标注..."),
            self.tr("取消"),
            0,
            len(self.image_file_list),
            self
        )
        progress.setWindowModality(QtCore.Qt.WindowModality.WindowModal)

        for idx, image_file in enumerate(self.image_file_list):
            progress.setValue(idx)
            if progress.wasCanceled():
                break

            # Read annotation file
            json_file = osp.splitext(image_file)[0] + ".json"
            if not osp.exists(json_file):
                continue

            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                for shape in data.get('shapes', []):
                    category = shape.get('label')
                    attributes = shape.get('attributes', {})

                    if not category:
                        continue

                    if category not in stats:
                        stats[category] = {}

                    for attr_name, attr_value in attributes.items():
                        if attr_name not in stats[category]:
                            stats[category][attr_name] = {}

                        if attr_value not in stats[category][attr_name]:
                            stats[category][attr_name][attr_value] = 0

                        stats[category][attr_name][attr_value] += 1

            except Exception as e:
                logger.warning("Failed to read {}: {}".format(json_file, str(e)))
                continue

        progress.setValue(len(self.image_file_list))
        return stats

    def populate_table(self):
        """Fill statistics table"""
        self.current_stats = self.collect_statistics()
        selected_category = self.category_combo.currentText()

        # Prepare table data
        rows = []

        for category, attrs in self.current_stats.items():
            if selected_category != self.tr("全部类别") and category != selected_category:
                continue

            for attr_name, values in attrs.items():
                for value, count in sorted(values.items(), key=lambda x: x[1], reverse=True):
                    rows.append([category, attr_name, value, str(count)])

        # Set table
        self.table.setRowCount(len(rows))
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels([
            self.tr("类别"),
            self.tr("属性"),
            self.tr("取值"),
            self.tr("数量")
        ])

        for row_idx, row_data in enumerate(rows):
            for col_idx, value in enumerate(row_data):
                item = QTableWidgetItem(value)
                self.table.setItem(row_idx, col_idx, item)

        self.table.resizeColumnsToContents()

        # Show total count
        total_objects = sum(
            sum(sum(values.values()) for values in attrs.values())
            for attrs in self.current_stats.values()
        )
        self.setWindowTitle(
            self.tr("属性统计 - 已分析 {} 个对象").format(total_objects)
        )

    def export_statistics(self):
        """Export statistics data to CSV"""
        if not self.current_stats:
            QMessageBox.information(
                self,
                self.tr("导出"),
                self.tr("没有可导出的统计结果")
            )
            return

        # Ask for save location
        filename, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("导出属性统计"),
            "attribute_statistics.csv",
            self.tr("CSV 文件 (*.csv)")
        )

        if not filename:
            return

        try:
            with open(filename, 'w', encoding='utf-8') as f:
                # Write header
                f.write("Category,Attribute,Value,Count\n")

                # Write data
                for row_idx in range(self.table.rowCount()):
                    row_data = []
                    for col_idx in range(self.table.columnCount()):
                        item = self.table.item(row_idx, col_idx)
                        if item:
                            row_data.append(item.text())
                    f.write(",".join(row_data) + "\n")

            QMessageBox.information(
                self,
                self.tr("导出成功"),
                self.tr("统计已导出到:\n{}").format(filename)
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                self.tr("导出失败"),
                self.tr("导出统计失败:\n{}").format(str(e))
            )
