from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QPushButton,
)


class QuickAttributeEditDialog(QDialog):
    """Dialog for quickly editing attributes of a single shape"""

    def __init__(self, parent, shape, attributes_config):
        """
        Args:
            parent: Parent widget
            shape: Shape object to edit attributes for
            attributes_config: Dict of {category: {attr_name: [values]}}
        """
        super().__init__(parent)
        self.shape = shape
        self.attributes_config = attributes_config
        self.attribute_combos = {}

        self.setWindowTitle(self.tr("编辑属性 - {}").format(shape.label))
        self.setMinimumWidth(400)
        self.init_ui()

    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()

        # Info label
        info_label = QLabel(
            self.tr("类别: <b>{}</b>").format(self.shape.label)
        )
        layout.addWidget(info_label)

        # Form layout for attributes
        form_layout = QFormLayout()
        form_layout.setSpacing(10)

        # Get attributes for this category
        category_attrs = self.attributes_config.get(self.shape.label, {})

        if not category_attrs:
            # No attributes defined for this category
            no_attrs_label = QLabel(
                self.tr("该类别未配置属性。")
            )
            layout.addWidget(no_attrs_label)
        else:
            # Create a combo box for each attribute
            for attr_name, attr_values in category_attrs.items():
                if not attr_values:
                    continue

                # Create label
                label = QLabel(attr_name + ":")

                # Create combo box
                combo = QComboBox()
                combo.addItems(attr_values)

                # Set current value if it exists
                current_value = self.shape.attributes.get(attr_name)
                if current_value and current_value in attr_values:
                    combo.setCurrentText(current_value)
                elif attr_values:
                    # Set to first value if no current value
                    combo.setCurrentIndex(0)

                self.attribute_combos[attr_name] = combo
                form_layout.addRow(label, combo)

        layout.addLayout(form_layout)

        # Buttons
        button_layout = QHBoxLayout()
        ok_btn = QPushButton(self.tr("确定"))
        cancel_btn = QPushButton(self.tr("取消"))

        ok_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)

        button_layout.addStretch()
        button_layout.addWidget(ok_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def get_attributes(self):
        """Get the selected attribute values"""
        attributes = {}
        for attr_name, combo in self.attribute_combos.items():
            attributes[attr_name] = combo.currentText()
        return attributes
