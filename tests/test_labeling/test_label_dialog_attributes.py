import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt6 import QtWidgets

    from anylabeling.views.labeling.widgets.label_dialog import LabelDialog

    PYQT_AVAILABLE = True
except Exception:
    PYQT_AVAILABLE = False


@unittest.skipUnless(PYQT_AVAILABLE, "PyQt6 is required for label dialog tests")
class TestLabelDialogAttributes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance()
        if cls.app is None:
            cls.app = QtWidgets.QApplication([])

    def _dialog(self):
        dialog = LabelDialog(text="vehicle", labels=["vehicle"])
        dialog.edit.setText("vehicle")
        return dialog

    def test_radiobutton_build_collect_and_result(self):
        dialog = self._dialog()
        dialog._build_attribute_widgets(
            {"type": ["bus", "car", "truck"]}, {"type": "radiobutton"},
            {"type": "car"},
        )
        self.assertTrue(dialog._attribute_container.isVisibleTo(dialog))
        dialog.validate()
        self.assertEqual(dialog.get_attribute_result(), {"type": "car"})

    def test_missing_current_defaults_to_first_option(self):
        dialog = self._dialog()
        dialog._build_attribute_widgets(
            {"type": ["bus", "car", "truck"]}, {"type": "radiobutton"}, {}
        )
        dialog.validate()
        self.assertEqual(dialog.get_attribute_result(), {"type": "bus"})

    def test_radio_selection_change_is_collected(self):
        dialog = self._dialog()
        dialog._build_attribute_widgets(
            {"type": ["bus", "car", "truck"]}, {"type": "radiobutton"}, {}
        )
        for button in dialog._attribute_widgets["type"][1]:
            button.setChecked(button.text() == "truck")
        dialog.validate()
        self.assertEqual(dialog.get_attribute_result(), {"type": "truck"})

    def test_combobox_and_scalar_lineedit(self):
        dialog = self._dialog()
        dialog._build_attribute_widgets(
            {"color": ["red", "blue"], "vehicle_id": ""},
            {"color": "combobox"},
            {"color": "blue"},
        )
        dialog._attribute_widgets["vehicle_id"][1].setText("v-001")
        dialog.validate()
        self.assertEqual(
            dialog.get_attribute_result(), {"color": "blue", "vehicle_id": "v-001"}
        )

    def test_empty_schema_hides_area_and_result_is_none(self):
        dialog = self._dialog()
        dialog._build_attribute_widgets({}, {}, {})
        self.assertFalse(dialog._attribute_container.isVisibleTo(dialog))
        dialog.validate()
        self.assertIsNone(dialog.get_attribute_result())


if __name__ == "__main__":
    unittest.main()
