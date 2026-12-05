# anylabeling/views/labeling/utils/attr_dialogs.py
"""属性对话框调度层。"""
import json
import os

from anylabeling.views.labeling.widgets.attribute_edit_dialog import (
    QuickAttributeEditDialog,
)
from anylabeling.views.labeling.widgets.attribute_manager_dialog import (
    AttributeManagerDialog,
    BatchAttributeEditDialog,
)
from anylabeling.views.labeling.widgets.attribute_statistics_dialog import (
    AttributeStatisticsDialog,
)


def quick_edit_attributes(self):
    shapes = self.canvas.selected_shapes
    if len(shapes) != 1:
        return
    shape = shapes[0]
    if shape.label not in self.attributes:
        return
    dlg = QuickAttributeEditDialog(self, shape, self.attributes)
    if dlg.exec():
        shape.attributes.update(dlg.get_attributes())  # 合并写回（保留配置外键）
        self._normalize_shape_attributes(shape)  # 属性补全不变式
        self.set_dirty()
        self.save_attributes(self.canvas.shapes)
        self.canvas.update()


def batch_edit_attributes(self):
    shapes = self.canvas.selected_shapes
    if len(shapes) < 2:
        return
    dlg = BatchAttributeEditDialog(self, shapes, self.attributes)
    if dlg.exec():
        for sp in self.canvas.selected_shapes:
            self._normalize_shape_attributes(sp)  # 属性补全不变式
        self.set_dirty()
        self.save_attributes(self.canvas.shapes)
        self.canvas.update()


def manage_attributes(self):
    dlg = AttributeManagerDialog(
        self, current_attributes=self.attributes,
        widget_types=getattr(self, "attribute_widget_types", {}),
    )
    if dlg.exec():
        cfg = os.path.join(
            os.path.dirname(self.filename or "."), "attributes.json")
        merged = dict(dlg.get_attributes())
        wt = dlg.widget_types
        if wt:
            merged["__widget_types__"] = wt
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
        # 运行态双刷新：剥离 __ 前缀键
        self.attributes = {k: v for k, v in merged.items()
                           if not k.startswith("__")}
        self.attribute_widget_types = wt
        self.canvas.attribute_values = self.attributes
        # 同步刷新当前选中框的属性面板
        sel = self.canvas.selected_shapes
        if len(sel) == 1 and sel[0].label in self.attributes:
            try:
                self.update_attributes(
                    self.canvas.shapes.index(sel[0]))
            except (ValueError, IndexError):
                self.hide_attributes_panel()
        else:
            self.hide_attributes_panel()


def show_attribute_statistics(self):
    import os as _os

    from anylabeling.views.labeling.classifier.utils import (
        get_label_file_path,
    )

    if not self.image_list:
        return
    # 直接传标注 JSON 路径：兼容 output_dir 语义，且天然排除 attributes.json
    label_paths = []
    for img in self.image_list:
        jp = get_label_file_path(img, self.output_dir)
        if _os.path.basename(jp) == "attributes.json" or not _os.path.exists(jp):
            continue
        label_paths.append(jp)
    AttributeStatisticsDialog(self, label_paths, self.attributes).exec()


def propagate_attributes(self):
    from PyQt6 import QtCore, QtWidgets

    from anylabeling.views.labeling.classifier.utils import get_label_file_path
    from anylabeling.views.labeling.utils.attr_propagate import (
        bbox_from_points,
        propagate,
    )
    from anylabeling.views.labeling.widgets.attr_propagate_dialog import (
        AttrPropagateDialog,
        AttrPropagateReportDialog,
    )

    sel = self.canvas.selected_shapes
    if not sel:
        return
    labels_config = {}
    for s in sel:
        labels_config.update({s.label: self.attributes.get(s.label, {})})
    dlg = AttrPropagateDialog(self, labels_config)
    if not dlg.exec():
        return
    n, iou_thr, key_pairs = dlg.params()

    # 源取内存 canvas.shapes（spec：可能有未保存修改）
    sources = [{"label": s.label,
                "bbox": bbox_from_points([[p.x(), p.y()] for p in s.points])}
               for s in sel]

    # 目标：image_list 当前文件之后 N 张
    try:
        cur_idx = self.image_list.index(self.filename)
    except ValueError:
        return
    following = self.image_list[cur_idx + 1: cur_idx + 1 + n]
    # 同名图去重：output_dir 平铺时 basename 冲突会互写，首图优先
    uniq_following, seen_bn = [], set()
    for img in following:
        bn = os.path.basename(img)
        if bn in seen_bn:
            continue
        seen_bn.add(bn)
        uniq_following.append(img)
    dropped = len(following) - len(uniq_following)
    following = uniq_following
    target_paths = [get_label_file_path(p, self.output_dir) for p in following]

    # 源属性按（label,attr）对过滤后逐源构造
    source_attrs = [
        {k: v for k, v in s.attributes.items()
         if (s.label, k) in key_pairs}
        for s in sel]

    prog = QtWidgets.QProgressDialog(
        self.tr("延续中..."), self.tr("取消"), 0, len(target_paths), self)
    prog.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
    state = {"cancel": False}
    prog.canceled.connect(lambda: state.update(cancel=True))
    report = {"applied": [], "skipped": [], "cancelled": False}
    for i in range(0, len(target_paths), 16):  # 分批驱动事件循环，保证取消可见
        r = propagate(
            sources, source_attrs, target_paths[i:i + 16],
            len(target_paths[i:i + 16]), iou_thr,
            sorted({attr for _, attr in key_pairs}),
            should_cancel=lambda: state["cancel"],
            attr_config=self.attributes)
        report["applied"] += r["applied"]
        report["skipped"] += r["skipped"]
        prog.setValue(min(i + 16, len(target_paths)))
        QtWidgets.QApplication.processEvents()
        if r["cancelled"]:
            report["cancelled"] = True
            break
    prog.close()

    # 报告行携带图像路径（_jump 直接 load_file），label JSON 路径仅作查表键
    img_of = dict(zip(target_paths, following))
    reason_zh = {"no_label_file": "无标注文件", "invalid_json": "JSON 损坏",
                 "no_match": "无匹配框"}
    rows = [(img_of.get(p, p), "已应用", f"{s} 框 / {k} 项属性")
            for p, s, k in report["applied"]]
    rows += [(img_of.get(p, p), reason_zh.get(reason, reason), str(detail))
             for p, reason, detail in report["skipped"]]
    if report["cancelled"]:
        rows.append(("", "已取消", "已完成帧保留"))
    if dropped:
        rows.append(("", "重名跳过", f"{dropped} 张因文件重名未处理"))
    AttrPropagateReportDialog(self, rows).exec()


def validate_attributes(self):
    import json

    from PyQt6 import QtWidgets

    from anylabeling.views.labeling.classifier.utils import get_label_file_path
    from anylabeling.views.labeling.widgets.attr_validation_dialog import (
        AttrValidationDialog,
    )

    if not self.attributes:
        QtWidgets.QMessageBox.warning(
            self, self.tr("属性"),
            self.tr("请先在上传菜单导入 attributes.json 属性配置"))
        return
    images = list(self.image_list)
    if not images:
        QtWidgets.QMessageBox.warning(
            self, self.tr("属性"),
            self.tr("请先打开图片目录"))
        return
    rows = []
    for img in images:
        jp = get_label_file_path(img, self.output_dir)
        if not os.path.exists(jp) or os.path.basename(jp) == "attributes.json":
            continue
        try:
            with open(jp, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            rows.append((img, "-", "invalid_json", str(e), -1))
            continue
        for i, s in enumerate(data.get("shapes", [])):
            label = s.get("label", "")
            if label not in self.attributes:
                continue
            attrs = s.get("attributes", {})
            for name, options in self.attributes[label].items():
                if name not in attrs or attrs[name] in (None, "", []):
                    rows.append((img, label, "missing", name, i))
                elif isinstance(options, list) and attrs[name] not in options:
                    rows.append((img, label, "invalid", str(attrs[name]), i))
    if not rows:
        QtWidgets.QMessageBox.information(
            self, self.tr("属性完整性校验"), self.tr("全部属性完整，未发现问题"))
        return
    AttrValidationDialog(self, rows).exec()


def auto_load_attributes(self, filename):
    """打开图片时自动加载同目录 attributes.json（迁移自旧版 2.5.0 体验）。

    目录级去重（同目录只加载一次）；文件不存在或解析失败时静默跳过，
    不打断开图流程。
    """
    import json
    import os

    from anylabeling.views.labeling.logger import logger
    from anylabeling.views.labeling.utils.upload import (
        validate_shape_attributes_config,
    )

    if not filename:
        return
    cfg = os.path.join(os.path.dirname(os.path.abspath(filename)),
                       "attributes.json")
    if getattr(self, "_attr_cfg_loaded", None) == cfg:
        return
    if not os.path.exists(cfg):
        return
    try:
        with open(cfg, "r", encoding="utf-8") as f:
            data = json.load(f)
        attributes, widget_types = validate_shape_attributes_config(data)
        self.attributes = attributes
        self.attribute_widget_types = widget_types
        self.canvas.attribute_values = self.attributes
        for label in self.attributes:
            if not self.unique_label_list.find_items_by_label(label):
                item = self.unique_label_list.create_item_from_label(label)
                self.unique_label_list.addItem(item)
                rgb = self._get_rgb_by_label(label)
                self.unique_label_list.set_item_label(
                    item, label, rgb, 128)
        self._attr_cfg_loaded = cfg
        logger.info(f"Auto-loaded attributes config: {cfg}")
    except Exception as e:
        logger.error(f"Auto-load attributes.json failed ({cfg}): {e}")
