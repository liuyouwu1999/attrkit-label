import os
import json

from PyQt6 import QtWidgets
from PyQt6.QtGui import QFont
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QLineEdit,
    QPlainTextEdit,
    QFileDialog,
    QMessageBox,
    QGroupBox,
    QHeaderView,
)

from anylabeling.views.labeling.logger import logger


class AttributeEditDialog(QDialog):
    """Dialog for editing a single attribute (name and values)"""

    def __init__(self, parent=None, attribute_name="", attribute_values=None):
        super(AttributeEditDialog, self).__init__(parent)
        self.attribute_name = attribute_name
        self.attribute_values = attribute_values or []
        self.init_ui()

    def init_ui(self):
        """Initialize the user interface"""
        self.setWindowTitle(self.tr("编辑属性"))
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.resize(400, 300)
        self.move_to_center()

        # Main layout
        layout = QVBoxLayout()

        # Attribute name input
        name_layout = QHBoxLayout()
        name_label = QLabel(self.tr("属性名:"))
        self.name_input = QLineEdit()
        self.name_input.setText(self.attribute_name)
        self.name_input.setPlaceholderText(self.tr("例如: type, 封条状态, 等级..."))
        name_layout.addWidget(name_label)
        name_layout.addWidget(self.name_input)
        layout.addLayout(name_layout)

        # Attribute values input
        values_label = QLabel(self.tr("取值 (每行一个):"))
        layout.addWidget(values_label)

        self.values_input = QPlainTextEdit()
        self.values_input.setPlaceholderText(
            self.tr("是\n否\n\n或者:\n\n开启\n关闭\n破损")
        )
        # Set initial values
        if self.attribute_values:
            self.values_input.setPlainText("\n".join(self.attribute_values))
        layout.addWidget(self.values_input)

        # Tip label
        tip_label = QLabel(self.tr("ⓘ 输入 2-10 个取值，每行一个"))
        tip_label.setStyleSheet("color: gray; font-size: 10px;")
        layout.addWidget(tip_label)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        ok_button = QPushButton(self.tr("确定"))
        ok_button.clicked.connect(self.validate_and_accept)
        cancel_button = QPushButton(self.tr("取消"))
        cancel_button.clicked.connect(self.reject)

        button_layout.addWidget(ok_button)
        button_layout.addWidget(cancel_button)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def move_to_center(self):
        """Move dialog to screen center"""
        screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
        size = self.geometry()
        self.move(
            int((screen.width() - size.width()) / 2),
            int((screen.height() - size.height()) / 2),
        )

    def validate_and_accept(self):
        """Validate input and accept dialog"""
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(
                self,
                self.tr("Warning"),
                self.tr("属性名不能为空!")
            )
            return

        values_text = self.values_input.toPlainText().strip()
        values = [v.strip() for v in values_text.split("\n") if v.strip()]

        if len(values) < 2:
            QMessageBox.warning(
                self,
                self.tr("Warning"),
                self.tr("请至少输入 2 个取值!")
            )
            return

        if len(values) > 10:
            QMessageBox.warning(
                self,
                self.tr("Warning"),
                self.tr("取值太多! 最多允许 10 个。")
            )
            return

        self.accept()

    def get_attribute_data(self):
        """Get the attribute name and values"""
        name = self.name_input.text().strip()
        values_text = self.values_input.toPlainText().strip()
        values = [v.strip() for v in values_text.split("\n") if v.strip()]
        return name, values


class AttributeManagerDialog(QDialog):
    """Dialog for managing attributes for all categories"""

    def __init__(self, parent=None, current_attributes=None, widget_types=None):
        super(AttributeManagerDialog, self).__init__(parent)
        self.parent = parent
        self.project_dir = (
            os.path.dirname(parent.filename)
            if getattr(parent, "filename", None) else os.getcwd())
        self.widget_types = widget_types or {}

        # Load existing attributes
        self.attributes = current_attributes.copy() if current_attributes else {}

        # Current selected category
        self.current_category = None

        self.init_ui()
        self.load_categories()

    def init_ui(self):
        """Initialize the user interface"""
        self.setWindowTitle(self.tr("属性管理器"))
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
        )
        self.resize(700, 500)
        self.move_to_center()

        # Main layout
        main_layout = QVBoxLayout()

        # Category selection area
        category_group = QGroupBox(self.tr("类别选择"))
        category_layout = QHBoxLayout()

        category_label = QLabel(self.tr("当前类别:"))
        self.category_combo = QComboBox()
        self.category_combo.currentIndexChanged.connect(self.on_category_changed)

        new_category_btn = QPushButton(self.tr("+ 新建"))
        new_category_btn.clicked.connect(self.add_new_category)

        delete_category_btn = QPushButton(self.tr("×"))
        delete_category_btn.setFixedWidth(40)
        delete_category_btn.clicked.connect(self.delete_current_category)

        category_layout.addWidget(category_label)
        category_layout.addWidget(self.category_combo, 1)
        category_layout.addWidget(new_category_btn)
        category_layout.addWidget(delete_category_btn)

        category_group.setLayout(category_layout)
        main_layout.addWidget(category_group)

        # Attributes table area
        attributes_group = QGroupBox(self.tr("属性列表: (无)"))
        self.attributes_group = attributes_group
        attributes_layout = QVBoxLayout()

        # Table widget
        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(3)
        self.table_widget.setHorizontalHeaderLabels([
            self.tr("属性名"),
            self.tr("取值"),
            self.tr("操作")
        ])

        # Set column widths
        header = self.table_widget.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table_widget.setColumnWidth(0, 150)
        self.table_widget.setColumnWidth(2, 100)

        # Set header font
        for i in range(3):
            self.table_widget.horizontalHeaderItem(i).setFont(
                QFont("Arial", 9, QFont.Weight.Bold)
            )

        attributes_layout.addWidget(self.table_widget)

        # Add new attribute button
        add_attr_btn = QPushButton(self.tr("+ 新增属性"))
        add_attr_btn.clicked.connect(self.add_new_attribute)
        attributes_layout.addWidget(add_attr_btn)

        attributes_group.setLayout(attributes_layout)
        main_layout.addWidget(attributes_group)

        # Bottom buttons
        button_layout = QHBoxLayout()

        import_btn = QPushButton(self.tr("导入..."))
        import_btn.clicked.connect(self.import_attributes)

        export_btn = QPushButton(self.tr("导出..."))
        export_btn.clicked.connect(self.export_attributes)

        button_layout.addWidget(import_btn)
        button_layout.addWidget(export_btn)
        button_layout.addStretch()

        apply_btn = QPushButton(self.tr("应用"))
        apply_btn.clicked.connect(self.apply_changes)

        cancel_btn = QPushButton(self.tr("取消"))
        cancel_btn.clicked.connect(self.reject)

        button_layout.addWidget(apply_btn)
        button_layout.addWidget(cancel_btn)

        main_layout.addLayout(button_layout)

        self.setLayout(main_layout)

    def move_to_center(self):
        """Move dialog to screen center"""
        screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
        size = self.geometry()
        self.move(
            int((screen.width() - size.width()) / 2),
            int((screen.height() - size.height()) / 2),
        )

    def load_categories(self):
        """Load categories from existing annotation files in project directory with caching"""
        self.category_combo.clear()

        # Get categories from attributes
        categories = set(self.attributes.keys())

        # Check if cache exists
        cache_file = os.path.join(self.project_dir, ".attribute_cache.json")
        attributes_cache_enabled = getattr(self.parent, 'attributes_cache_enabled', True)

        if attributes_cache_enabled and os.path.exists(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cache = json.load(f)
                    categories.update(cache.get('categories', []))
                    logger.info("Loaded categories from cache")
            except Exception as e:
                logger.warning("Failed to load cache: {}".format(str(e)))
        else:
            # Scan project directory for annotation JSON files to extract actual categories
            if self.project_dir and os.path.isdir(self.project_dir):
                try:
                    import glob
                    json_files = glob.glob(os.path.join(self.project_dir, "*.json"))

                    # Limit scanning to first 100 files for performance
                    for json_file in json_files[:100]:
                        # Skip attributes.json itself
                        if os.path.basename(json_file) == "attributes.json":
                            continue

                        try:
                            with open(json_file, 'r', encoding='utf-8') as f:
                                data = json.load(f)

                            # Extract categories from shapes
                            if 'shapes' in data and isinstance(data['shapes'], list):
                                for shape in data['shapes']:
                                    if isinstance(shape, dict) and 'label' in shape:
                                        label = shape['label']
                                        if label:
                                            categories.add(label)
                        except Exception as e:
                            # Skip invalid JSON files silently
                            continue
                except Exception as e:
                    logger.warning("Error scanning annotation files: {}".format(str(e)))

                # Save to cache
                try:
                    with open(cache_file, 'w', encoding='utf-8') as f:
                        json.dump({'categories': list(categories)}, f)
                except Exception as e:
                    logger.warning("Failed to save cache: {}".format(str(e)))

        # Try to get categories from parent's label list (fallback)
        if self.parent and hasattr(self.parent, 'unique_label_list'):
            label_list = self.parent.unique_label_list
            for i in range(label_list.count()):
                item = label_list.item(i)
                if item:
                    label_text = item.text()
                    if label_text:
                        categories.add(label_text)

        # Sort categories and add to combo box
        if categories:
            sorted_categories = sorted(categories)
            self.category_combo.addItems(sorted_categories)
            self.current_category = sorted_categories[0]
            self.update_attributes_table()
        else:
            self.attributes_group.setTitle(self.tr("属性列表: (无类别)"))

    def on_category_changed(self, index):
        """Handle category selection change"""
        if index >= 0:
            self.current_category = self.category_combo.currentText()
            self.update_attributes_table()

    def update_attributes_table(self):
        """Update the attributes table for current category"""
        if not self.current_category:
            return

        self.attributes_group.setTitle(
            self.tr("属性列表: {}").format(self.current_category)
        )

        # Clear table
        self.table_widget.setRowCount(0)

        # Get attributes for current category
        category_attrs = self.attributes.get(self.current_category, {})

        # Populate table
        for attr_name, attr_values in category_attrs.items():
            self.add_attribute_row(attr_name, attr_values)

    def add_attribute_row(self, attr_name, attr_values):
        """Add a row to the attributes table"""
        row_count = self.table_widget.rowCount()
        self.table_widget.insertRow(row_count)

        # Attribute name
        name_item = QTableWidgetItem(attr_name)
        name_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self.table_widget.setItem(row_count, 0, name_item)

        # Attribute values
        values_text = ", ".join(attr_values) if isinstance(attr_values, list) else str(attr_values)
        values_item = QTableWidgetItem(values_text)
        values_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self.table_widget.setItem(row_count, 1, values_item)

        # Edit button
        button_widget = QtWidgets.QWidget()
        button_layout = QHBoxLayout()
        button_layout.setContentsMargins(5, 2, 5, 2)

        edit_btn = QPushButton(self.tr("编辑"))
        edit_btn.clicked.connect(
            lambda checked, row=row_count: self.edit_attribute(row)
        )

        delete_btn = QPushButton(self.tr("删除"))
        delete_btn.clicked.connect(
            lambda checked, row=row_count: self.delete_attribute(row)
        )

        button_layout.addWidget(edit_btn)
        button_layout.addWidget(delete_btn)
        button_widget.setLayout(button_layout)

        self.table_widget.setCellWidget(row_count, 2, button_widget)

    def add_new_category(self):
        """Add a new category"""
        text, ok = QtWidgets.QInputDialog.getText(
            self,
            self.tr("新建类别"),
            self.tr("输入类别名:")
        )

        if ok and text:
            text = text.strip()
            if text in self.attributes:
                QMessageBox.warning(
                    self,
                    self.tr("Warning"),
                    self.tr("类别 '{}' 已存在!").format(text)
                )
                return

            # Add new category
            self.attributes[text] = {}
            self.category_combo.addItem(text)
            self.category_combo.setCurrentText(text)
            # Update current category and refresh the attributes table
            self.current_category = text
            self.update_attributes_table()

    def delete_current_category(self):
        """Delete current category"""
        if not self.current_category:
            return

        reply = QMessageBox.question(
            self,
            self.tr("确认删除"),
            self.tr("删除类别 '{}' 及其全部属性?").format(self.current_category),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            # Remove from attributes
            if self.current_category in self.attributes:
                del self.attributes[self.current_category]

            # Remove from combo box
            index = self.category_combo.currentIndex()
            self.category_combo.removeItem(index)

            # Update table
            if self.category_combo.count() > 0:
                self.current_category = self.category_combo.currentText()
                self.update_attributes_table()
            else:
                self.current_category = None
                self.table_widget.setRowCount(0)
                self.attributes_group.setTitle(
                    self.tr("属性列表: (无类别)")
                )

    def add_new_attribute(self):
        """Add a new attribute to current category"""
        if not self.current_category:
            QMessageBox.warning(
                self,
                self.tr("Warning"),
                self.tr("请先选择或新建一个类别!")
            )
            return

        dialog = AttributeEditDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            attr_name, attr_values = dialog.get_attribute_data()

            # Check if attribute already exists
            if self.current_category not in self.attributes:
                self.attributes[self.current_category] = {}

            if attr_name in self.attributes[self.current_category]:
                QMessageBox.warning(
                    self,
                    self.tr("Warning"),
                    self.tr("该类别下属性 '{}' 已存在!").format(attr_name)
                )
                return

            # Add attribute
            self.attributes[self.current_category][attr_name] = attr_values
            self.add_attribute_row(attr_name, attr_values)

    def edit_attribute(self, row):
        """Edit an attribute"""
        if row < 0 or row >= self.table_widget.rowCount():
            return

        attr_name_item = self.table_widget.item(row, 0)
        if not attr_name_item:
            return

        old_attr_name = attr_name_item.text()
        old_attr_values = self.attributes[self.current_category].get(old_attr_name, [])

        dialog = AttributeEditDialog(self, old_attr_name, old_attr_values)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_attr_name, new_attr_values = dialog.get_attribute_data()

            # Check if name changed and new name already exists
            if new_attr_name != old_attr_name:
                if new_attr_name in self.attributes[self.current_category]:
                    QMessageBox.warning(
                        self,
                        self.tr("Warning"),
                        self.tr("属性 '{}' 已存在!").format(new_attr_name)
                    )
                    return

                # Remove old attribute
                del self.attributes[self.current_category][old_attr_name]

            # Update attribute
            self.attributes[self.current_category][new_attr_name] = new_attr_values

            # Update table
            self.update_attributes_table()

    def delete_attribute(self, row):
        """Delete an attribute"""
        if row < 0 or row >= self.table_widget.rowCount():
            return

        attr_name_item = self.table_widget.item(row, 0)
        if not attr_name_item:
            return

        attr_name = attr_name_item.text()

        reply = QMessageBox.question(
            self,
            self.tr("确认删除"),
            self.tr("删除属性 '{}'?").format(attr_name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            # Remove from attributes
            if attr_name in self.attributes[self.current_category]:
                del self.attributes[self.current_category][attr_name]

            # Remove from table
            self.table_widget.removeRow(row)

    def import_attributes(self):
        """Import attributes from JSON file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            self.tr("导入属性"),
            self.project_dir,
            self.tr("JSON 文件 (*.json)")
        )

        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    imported_attrs = json.load(f)

                # Keep __widget_types__ out of the category map
                imported_widget_types = imported_attrs.pop(
                    "__widget_types__", None)

                # Merge with existing attributes
                for category, attrs in imported_attrs.items():
                    if category.startswith("__"):
                        continue
                    if category not in self.attributes:
                        self.attributes[category] = {}
                    self.attributes[category].update(attrs)

                if imported_widget_types:
                    self.widget_types.update(imported_widget_types)

                # Reload categories and update table
                self.load_categories()

                QMessageBox.information(
                    self,
                    self.tr("Success"),
                    self.tr("属性导入成功!")
                )
            except Exception as e:
                logger.error(f"Failed to import attributes: {e}")
                QMessageBox.critical(
                    self,
                    self.tr("Error"),
                    self.tr("属性导入失败: {}").format(str(e))
                )

    def export_attributes(self):
        """Export attributes to JSON file"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("导出属性"),
            os.path.join(self.project_dir, "attributes.json"),
            self.tr("JSON 文件 (*.json)")
        )

        if file_path:
            try:
                merged = dict(self.attributes)
                if self.widget_types:
                    merged["__widget_types__"] = self.widget_types
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(merged, f, indent=2, ensure_ascii=False)

                QMessageBox.information(
                    self,
                    self.tr("Success"),
                    self.tr("属性导出成功!")
                )
            except Exception as e:
                logger.error(f"Failed to export attributes: {e}")
                QMessageBox.critical(
                    self,
                    self.tr("Error"),
                    self.tr("属性导出失败: {}").format(str(e))
                )

    def apply_changes(self):
        """Apply changes and save to file"""
        # Save to project directory
        config_path = os.path.join(self.project_dir, "attributes.json")

        try:
            merged = dict(self.attributes)
            if self.widget_types:
                merged["__widget_types__"] = self.widget_types
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(merged, f, indent=2, ensure_ascii=False)

            logger.info(f"Attributes saved to: {config_path}")
            self.accept()

        except Exception as e:
            logger.error(f"Failed to save attributes: {e}")
            QMessageBox.critical(
                self,
                self.tr("Error"),
                self.tr("属性保存失败: {}").format(str(e))
            )

    def get_attributes(self):
        """Get the current attributes dictionary"""
        return self.attributes


class BatchAttributeEditDialog(QtWidgets.QDialog):
    """Dialog for batch editing attributes of multiple selected shapes"""

    def __init__(self, parent, selected_shapes, attributes_config):
        super().__init__(parent)
        self.parent = parent
        self.selected_shapes = selected_shapes
        self.attributes_config = attributes_config
        self.attribute_combos = {}

        self.setWindowTitle(self.tr("批量编辑属性"))
        self.resize(400, 300)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Show number of selected objects
        info_label = QLabel(
            self.tr("正在编辑 {} 个选中对象").format(len(self.selected_shapes))
        )
        info_label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        layout.addWidget(info_label)

        # Get all categories from selected shapes
        categories = set(shape.label for shape in self.selected_shapes)

        if len(categories) > 1:
            # Multiple categories: show warning
            warning = QLabel(
                self.tr("注意: 选中对象类别不同!")
            )
            warning.setStyleSheet("color: orange; font-weight: bold;")
            layout.addWidget(warning)

        # Create edit controls for each common attribute
        grid_layout = QtWidgets.QGridLayout()

        # Collect all possible attributes from selected shapes
        all_attrs = {}
        for shape in self.selected_shapes:
            if shape.label in self.attributes_config:
                for attr_name, options in self.attributes_config[shape.label].items():
                    if attr_name not in all_attrs:
                        all_attrs[attr_name] = options

        if not all_attrs:
            no_attr_label = QLabel(
                self.tr("选中对象未配置属性")
            )
            layout.addWidget(no_attr_label)
        else:
            row = 0
            for attr_name, options in all_attrs.items():
                label = QLabel("{}:".format(attr_name))
                combo = QComboBox()
                combo.addItem(self.tr("(保持不变)"))  # Option to keep existing values
                combo.addItems(options)

                grid_layout.addWidget(label, row, 0)
                grid_layout.addWidget(combo, row, 1)

                self.attribute_combos[attr_name] = combo
                row += 1

            layout.addLayout(grid_layout)

        # Buttons
        button_layout = QHBoxLayout()
        apply_btn = QPushButton(self.tr("应用"))
        cancel_btn = QPushButton(self.tr("取消"))

        apply_btn.clicked.connect(self.apply_changes)
        cancel_btn.clicked.connect(self.reject)

        button_layout.addStretch()
        button_layout.addWidget(apply_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def apply_changes(self):
        """Apply batch modifications to all selected shapes"""
        for shape in self.selected_shapes:
            # Only modify attributes that belong to this shape's category
            if shape.label not in self.attributes_config:
                continue

            for attr_name, combo in self.attribute_combos.items():
                selected_value = combo.currentText()

                # Skip "(Keep current)" option
                if selected_value == self.tr("(保持不变)"):
                    continue

                # Check if this attribute belongs to this category
                if attr_name in self.attributes_config[shape.label]:
                    shape.attributes[attr_name] = selected_value

        # Save all modifications
        self.parent.save_attributes(self.parent.canvas.shapes)
        self.accept()
