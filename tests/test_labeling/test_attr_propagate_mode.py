"""Walk-forward propagate mode 单测（交互设计：开关自由，按 D 时取
当前选中为携带源，无选中则链式继续；应用后自动选中匹配框）。
unbound-method + SimpleNamespace 手法，与 test_label_widget_attributes.py 同款。
"""
import os
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt6 import QtWidgets
    from PyQt6.QtCore import QPointF

    from anylabeling.views.labeling.label_widget import LabelingWidget

    PYQT_AVAILABLE = True
except Exception:
    PYQT_AVAILABLE = False


def shape(label, x1, y1, x2, y2, **attrs):
    return SimpleNamespace(
        label=label,
        points=[QPointF(x1, y1), QPointF(x2, y1), QPointF(x2, y2),
                QPointF(x1, y2)],
        attributes=dict(attrs),
    )


def widget(shapes, selected=None):
    w = SimpleNamespace(
        tr=lambda t, *a: t,
        _propagate_mode=False,
        _propagate_carriers=[],
        _propagate_label_counts={},
        _propagate_last_file=None,
        image_path="/d/a.jpg",
        attributes={},
        label_file=SimpleNamespace(),  # 默认有标注 JSON；空帧用例显式置 None
        canvas=SimpleNamespace(shapes=list(shapes),
                               selected_shapes=selected or [],
                               select_shapes=Mock(),
                               update=Mock()),
        set_dirty=Mock(),
        save_attributes=Mock(),
        actions=SimpleNamespace(propagate_mode=Mock()),
    )
    # 绑定真类常量与真 _exit（方法间经 self 互调，SimpleNamespace 解析不到类属性）
    w._PROPAGATE_IOU_MIN = LabelingWidget._PROPAGATE_IOU_MIN
    w._normalize_shape_attributes = (
        lambda sp: LabelingWidget._normalize_shape_attributes(w, sp))
    w._exit_propagate_mode = (
        lambda auto, reason: LabelingWidget._exit_propagate_mode(
            w, auto=auto, reason=reason))
    return w


def navigate_to(w, shapes, img_path):
    """模拟换图：load_file 入口捕获选中 → 画布换成新帧 → 步进。"""
    LabelingWidget._propagate_capture_selection(w)
    w.canvas.shapes = list(shapes)
    w.canvas.selected_shapes = []  # 换图后画布清空选中
    w.image_path = img_path
    LabelingWidget._propagate_mode_step(w)


@unittest.skipUnless(PYQT_AVAILABLE, "PyQt6 required")
class TestPropagateMode(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance()
        if cls.app is None:
            cls.app = QtWidgets.QApplication([])

    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_toggle_on_without_selection_ok(self, popup):
        """开关归开关：没选框也能开模式。"""
        w = widget([shape("car", 0, 0, 100, 100)], selected=[])
        LabelingWidget._toggle_propagate_mode(w)
        self.assertTrue(w._propagate_mode)
        self.assertEqual(w._propagate_carriers, [])
        w.actions.propagate_mode.setChecked.assert_called_with(True)

    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_manual_toggle_off_makes_d_inert(self, popup):
        """再次 Ctrl+Shift+G 关闭后：换图不再有任何动作。"""
        src = shape("car", 100, 100, 300, 300, door="open")
        w = widget([src], selected=[src])
        LabelingWidget._toggle_propagate_mode(w)
        LabelingWidget._toggle_propagate_mode(w)  # 再按一次
        self.assertFalse(w._propagate_mode)
        self.assertEqual(w._propagate_carriers, [])
        w.actions.propagate_mode.setChecked.assert_called_with(False)
        navigate_to(w, [shape("car", 100, 100, 300, 300)], "/d/b.jpg")
        w.save_attributes.assert_not_called()
        w.canvas.select_shapes.assert_not_called()

    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_select_then_d_applies_and_autoselects(self, popup):
        """选框 → D → 属性替换到匹配框并自动选中它。"""
        src = shape("car", 100, 100, 300, 300, door="open",
                    orientation="upright")
        w = widget([src], selected=[src])
        LabelingWidget._toggle_propagate_mode(w)
        nxt = shape("car", 110, 105, 310, 305)
        navigate_to(w, [nxt], "/d/b.jpg")
        self.assertEqual(nxt.attributes,
                         {"door": "open", "orientation": "upright"})
        w.set_dirty.assert_called()
        w.save_attributes.assert_called_once()
        w.canvas.select_shapes.assert_called_once_with([nxt])
        self.assertTrue(w._propagate_mode)  # 仍开启

    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_chain_without_reselect(self, popup):
        """没再选框也继续链：匹配框自动选中，成为下一棒。"""
        src = shape("car", 100, 100, 300, 300, door="open")
        w = widget([src], selected=[src])
        LabelingWidget._toggle_propagate_mode(w)
        b = shape("car", 105, 100, 305, 300)
        navigate_to(w, [b], "/d/b.jpg")
        c = shape("car", 108, 102, 308, 302)
        navigate_to(w, [c], "/d/c.jpg")  # 无选中，链式继续
        self.assertEqual(c.attributes, {"door": "open"})
        self.assertEqual(w.save_attributes.call_count, 2)
        self.assertIs(w._propagate_carriers[0]["shape_ref"], c)

    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_reselect_overrides_chain(self, popup):
        """中途重新选框：以新选中为源（含改过的属性）。"""
        src = shape("car", 100, 100, 300, 300, door="open",
                    orientation="upright")
        w = widget([src], selected=[src])
        LabelingWidget._toggle_propagate_mode(w)
        b = shape("car", 105, 100, 305, 300)
        navigate_to(w, [b], "/d/b.jpg")
        # 用户在 b 帧改 orientation 并保持选中，然后按 D
        b.attributes["orientation"] = "flat"
        w.canvas.selected_shapes = [b]
        c = shape("car", 108, 102, 308, 302)
        navigate_to(w, [c], "/d/c.jpg")
        self.assertEqual(c.attributes,
                         {"door": "open", "orientation": "flat"})

    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_step_exits_on_count_mismatch(self, popup):
        src = shape("car", 100, 100, 300, 300, door="open")
        w = widget([src, shape("bus", 0, 0, 50, 50)], selected=[src])
        LabelingWidget._toggle_propagate_mode(w)
        w.canvas.selected_shapes = [src]
        LabelingWidget._propagate_capture_selection(w)
        w.canvas.shapes = [shape("car", 105, 100, 305, 300),
                           shape("car", 400, 400, 600, 600)]  # 第 1->2 帧
        w.canvas.selected_shapes = []
        w.image_path = "/d/b.jpg"
        LabelingWidget._propagate_mode_step(w)
        self.assertFalse(w._propagate_mode)
        w.save_attributes.assert_not_called()  # 不落盘
        popup.assert_called()  # 自动退出有提示

    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_step_exits_on_low_iou(self, popup):
        src = shape("car", 100, 100, 300, 300, door="open")
        w = widget([src], selected=[src])
        LabelingWidget._toggle_propagate_mode(w)
        navigate_to(w, [shape("car", 500, 500, 700, 700)], "/d/b.jpg")
        self.assertFalse(w._propagate_mode)
        w.save_attributes.assert_not_called()

    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_mode_on_no_source_d_is_normal_nav(self, popup):
        """开了模式但从未选框：D 就是普通翻图，无动作。"""
        w = widget([shape("car", 0, 0, 100, 100)], selected=[])
        LabelingWidget._toggle_propagate_mode(w)
        navigate_to(w, [shape("car", 0, 0, 100, 100)], "/d/b.jpg")
        w.save_attributes.assert_not_called()
        w.canvas.select_shapes.assert_not_called()
        self.assertTrue(w._propagate_mode)  # 模式不因此退出

    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_same_file_load_does_not_step(self, popup):
        """同图重建（union/自动标注追加）不触发步进。"""
        src = shape("car", 100, 100, 300, 300, door="open")
        w = widget([src], selected=[src])
        LabelingWidget._toggle_propagate_mode(w)
        LabelingWidget._propagate_capture_selection(w)
        LabelingWidget._propagate_mode_step(w)  # image_path 未变
        self.assertTrue(w._propagate_mode)
        w.save_attributes.assert_not_called()


    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_keep_prev_empty_frame_no_phantom_write(self, popup):
        """回归：空帧 + keep_prev 预览框 → 不延续、不落盘、不退出。"""
        src = shape("car", 100, 100, 300, 300, door="open")
        w = widget([src], selected=[src])
        LabelingWidget._toggle_propagate_mode(w)
        LabelingWidget._propagate_capture_selection(w)  # D 前捕获选中为携带源
        # 空帧：label_file=None，画布上是 keep_prev 带过来的上一张框
        w.label_file = None
        prev = shape("car", 105, 100, 305, 300)
        w.canvas.shapes = [prev]
        w.canvas.selected_shapes = []
        w.image_path = "/d/empty.jpg"
        LabelingWidget._propagate_mode_step(w)
        self.assertTrue(w._propagate_mode)       # 不退出，继续走
        self.assertEqual(w._propagate_carriers[0]["shape_ref"], src)  # 链未动
        w.save_attributes.assert_not_called()    # 不落盘（无幻影 JSON）
        w.canvas.select_shapes.assert_not_called()


    @patch("anylabeling.views.labeling.label_widget.Popup")
    def test_step_normalizes_partial_attributes(self, popup):
        """属性补全不变式：源框残缺时，应用后目标框补齐配置键（默认首选项）。"""
        from types import SimpleNamespace as NS
        src = shape("car", 100, 100, 300, 300, door="open")
        w = widget([src], selected=[src])
        w.attributes = {"car": {"door": ["open", "head_up", "none"],
                                "orientation": ["upright", "flat", "sitting"]}}
        LabelingWidget._toggle_propagate_mode(w)
        LabelingWidget._propagate_capture_selection(w)
        nxt = shape("car", 105, 100, 305, 300)
        navigate_to(w, [nxt], "/d/b.jpg")
        self.assertEqual(nxt.attributes,
                         {"door": "open", "orientation": "upright"})




class TestSaveAttributesLabelFileContract(unittest.TestCase):
    """回归：save_attributes 会把全新的 LabelFile 赋回 self.label_file，
    load_file 尾部读 .flags——全新实例必须带 flags 属性（实测闪退回归）。"""

    def test_fresh_labelfile_has_flags(self):
        from anylabeling.views.labeling.label_file import LabelFile
        lf = LabelFile()
        self.assertIsNone(lf.flags)  # 未 load 时为 None，:7151 判断安全跳过
        self.assertEqual(lf.shapes, [])


if __name__ == "__main__":
    unittest.main()
