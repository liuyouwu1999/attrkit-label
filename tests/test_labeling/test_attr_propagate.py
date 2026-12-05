# tests/test_labeling/test_attr_propagate.py
"""attr_propagate 纯函数测试：匹配/应用/原子写/文本级 diff。"""
import json
import os
import tempfile
import unittest

from anylabeling.views.labeling.utils.attr_propagate import (
    bbox_from_points,
    match_pairs,
    propagate,
    rect_iou,
    write_json_atomic,
)


def shape(label, x1, y1, x2, y2, **attrs):
    return {"label": label, "points": [[x1, y1], [x2, y1], [x2, y2], [x1, y2]],
            "shape_type": "rectangle", "attributes": dict(attrs)}


def make_img_json(shapes, w=1000, h=800):
    return {"version": "4.3.2", "flags": {}, "shapes": shapes,
            "imagePath": "x.jpg", "imageData": None,
            "imageHeight": h, "imageWidth": w}


class TestMatchPairs(unittest.TestCase):
    SRC = [{"label": "car", "bbox": (100, 100, 300, 300)}]

    def test_normal_match(self):
        tgt = [{"label": "car", "bbox": (105, 105, 305, 305)}]
        self.assertEqual(match_pairs(self.SRC, tgt, 0.5), [(0, 0)])

    def test_target_missing_skips(self):
        self.assertEqual(match_pairs(self.SRC, [], 0.5), [])

    def test_drift_below_threshold(self):
        tgt = [{"label": "car", "bbox": (400, 400, 600, 600)}]  # IoU=0
        self.assertEqual(match_pairs(self.SRC, tgt, 0.5), [])

    def test_new_unrelated_target_ignored(self):
        tgt = [{"label": "bus", "bbox": (100, 100, 300, 300)}]  # label 不同
        self.assertEqual(match_pairs(self.SRC, tgt, 0.5), [])

    def test_ambiguous_picks_highest_iou(self):
        tgt = [{"label": "car", "bbox": (280, 100, 480, 300)},   # IoU 低
               {"label": "car", "bbox": (104, 104, 304, 304)}]   # IoU 高
        self.assertEqual(match_pairs(self.SRC, tgt, 0.1), [(0, 1)])

    def test_no_double_booking(self):
        src = [{"label": "car", "bbox": (100, 100, 300, 300)},
               {"label": "car", "bbox": (110, 100, 310, 300)}]
        tgt = [{"label": "car", "bbox": (105, 100, 305, 300)}]
        pairs = match_pairs(src, tgt, 0.1)
        self.assertEqual(len(pairs), 1)
        used_t = [t for _, t in pairs]
        self.assertEqual(len(used_t), len(set(used_t)))

    def test_greedy_order_deterministic(self):
        src = [{"label": "car", "bbox": (0, 0, 100, 100)},
               {"label": "car", "bbox": (200, 0, 300, 100)}]
        tgt = [{"label": "car", "bbox": (2, 0, 102, 100)},
               {"label": "car", "bbox": (202, 0, 302, 100)}]
        self.assertEqual(match_pairs(src, tgt, 0.5), [(0, 0), (1, 1)])


class TestIoU(unittest.TestCase):
    def test_identical(self):
        self.assertAlmostEqual(rect_iou((0, 0, 10, 10), (0, 0, 10, 10)), 1.0)

    def test_disjoint(self):
        self.assertEqual(rect_iou((0, 0, 10, 10), (20, 20, 30, 30)), 0.0)

    def test_bbox_from_points_polygon(self):
        self.assertEqual(
            bbox_from_points([[5, 5], [20, 7], [15, 30], [2, 25]]),
            (2, 5, 20, 30),
        )


class TestWriteAtomic(unittest.TestCase):
    def test_keeps_chinese_and_indent(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.json")
            data = make_img_json([shape("car", 0, 0, 10, 10, 状态="开启车门")])
            write_json_atomic(p, data)
            text = open(p, encoding="utf-8").read()
            self.assertIn("开启车门", text)          # 未转义
            self.assertIn('\n  "version"', text)      # indent=2

    def test_atomic_replace_no_tmp_left(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.json")
            write_json_atomic(p, make_img_json([]))
            self.assertEqual(os.listdir(d), ["a.json"])


class TestPropagate(unittest.TestCase):
    SRC = [{"label": "car", "bbox": (100, 100, 300, 300)}]
    SRC_ATTRS = [{"door": "open", "orientation": "upright"}]

    def _mk_targets(self, d, n, shapes_fn):
        paths = []
        for i in range(n):
            p = os.path.join(d, f"t{i}.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(make_img_json(shapes_fn(i)), f, ensure_ascii=False, indent=2)
            paths.append(p)
        return paths

    def test_apply_creates_missing_attributes_dict(self):
        """目标 shape 缺 attributes 键时创建而非 KeyError。"""
        with tempfile.TemporaryDirectory() as d:
            paths = self._mk_targets(
                d, 1, lambda i: [shape("car", 105, 100, 305, 300)])
            for p in paths:
                data = json.load(open(p, encoding="utf-8"))
                del data["shapes"][0]["attributes"]
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            report = propagate(self.SRC, self.SRC_ATTRS, paths, 1, 0.5,
                               ["door", "orientation"])
            self.assertEqual(len(report["applied"]), 1)
            got = json.load(open(paths[0], encoding="utf-8"))
            self.assertEqual(got["shapes"][0]["attributes"],
                             {"door": "open", "orientation": "upright"})

    def test_partial_keys_fills_missing_from_config(self):
        """属性补全不变式：只勾部分键时，被触碰的框缺失键补配置首选项。"""
        cfg = {"car": {"door": ["open", "head_up", "none"],
                       "orientation": ["upright", "flat", "sitting"]}}
        with tempfile.TemporaryDirectory() as d:
            paths = self._mk_targets(
                d, 1, lambda i: [shape("car", 105, 100, 305, 300,
                                       door="none")])
            report = propagate(self.SRC, [{"orientation": "flat"}], paths, 1,
                               0.5, ["orientation"], attr_config=cfg)
            self.assertEqual(len(report["applied"]), 1)
            got = json.load(open(paths[0], encoding="utf-8"))
            # 勾选键照常覆盖；未勾且缺失的键补首选项；已有键不动
            self.assertEqual(got["shapes"][0]["attributes"],
                             {"door": "none", "orientation": "flat"})

    def test_partial_keys_without_config_keeps_old_behavior(self):
        with tempfile.TemporaryDirectory() as d:
            paths = self._mk_targets(
                d, 1, lambda i: [shape("car", 105, 100, 305, 300)])
            report = propagate(self.SRC, [{"orientation": "flat"}], paths, 1,
                               0.5, ["orientation"])
            self.assertEqual(len(report["applied"]), 1)
            got = json.load(open(paths[0], encoding="utf-8"))
            self.assertEqual(got["shapes"][0]["attributes"], {"orientation": "flat"})

    def test_full_run_text_level_diff(self):
        import difflib
        with tempfile.TemporaryDirectory() as d:
            # 目标已有全部键（改值场景）：diff 必须只落在属性值行
            paths = self._mk_targets(
                d, 3, lambda i: [shape("car", 105, 100, 305, 300,
                                       door="none", orientation="flat")])
            originals = [open(p, encoding="utf-8").read() for p in paths]

            report = propagate(self.SRC, self.SRC_ATTRS, paths, 3, 0.5,
                               ["door", "orientation"])

            self.assertEqual(len(report["applied"]), 3)
            self.assertEqual(report["skipped"], [])
            self.assertFalse(report["cancelled"])
            for p, orig in zip(paths, originals):
                new_text = open(p, encoding="utf-8").read()
                changed = [l for l in difflib.unified_diff(
                    orig.splitlines(), new_text.splitlines(), n=0)
                    if l[:1] in "+-" and l[:3] not in ("+++", "---")]
                # attributes 键位于 shapes(4)->shape 键(6)->attributes 键(8)，
                # orientation 是 dict 尾键故无行尾逗号（json.dump 标准行为）
                self.assertEqual(
                    sorted(changed),
                    sorted(['-        "door": "none",',
                            '+        "door": "open",',
                            '-        "orientation": "flat"',
                            '+        "orientation": "upright"']),
                    f"diff 超出属性值行: {changed}")

    def test_attr_keys_subset_only(self):
        with tempfile.TemporaryDirectory() as d:
            paths = self._mk_targets(
                d, 1, lambda i: [shape("car", 105, 100, 305, 300,
                                       door="none", orientation="flat")])
            propagate(self.SRC, self.SRC_ATTRS, paths, 1, 0.5, ["door"])
            got = json.load(open(paths[0], encoding="utf-8"))["shapes"][0]["attributes"]
            self.assertEqual(got, {"door": "open", "orientation": "flat"})

    def test_no_label_file_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            missing = os.path.join(d, "ghost.json")
            report = propagate(self.SRC, self.SRC_ATTRS, [missing], 1, 0.5, ["door"])
            self.assertEqual(report["applied"], [])
            self.assertEqual(report["skipped"][0][1], "no_label_file")

    def test_invalid_json_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.json")
            open(p, "w").write("{not json")
            report = propagate(self.SRC, self.SRC_ATTRS, [p], 1, 0.5, ["door"])
            self.assertEqual(report["skipped"][0][1], "invalid_json")

    def test_no_match_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            paths = self._mk_targets(
                d, 1, lambda i: [shape("car", 500, 500, 700, 700)])  # 完全漂走
            report = propagate(self.SRC, self.SRC_ATTRS, paths, 1, 0.5, ["door"])
            self.assertEqual(report["skipped"][0][1], "no_match")

    def test_truncate_beyond_list_end(self):
        with tempfile.TemporaryDirectory() as d:
            paths = self._mk_targets(
                d, 2, lambda i: [shape("car", 105, 100, 305, 300)])
            report = propagate(self.SRC, self.SRC_ATTRS, paths, 10, 0.5,
                               ["door"])
            self.assertEqual(len(report["applied"]), 2)  # N=10 只有 2 个，截断

    def test_source_missing_key_skipped_for_that_key(self):
        with tempfile.TemporaryDirectory() as d:
            paths = self._mk_targets(
                d, 1, lambda i: [shape("car", 105, 100, 305, 300,
                                       door="none", orientation="flat")])
            report = propagate(
                self.SRC, [{"door": "open"}],  # 源缺 orientation
                paths, 1, 0.5, ["door", "orientation"])
            self.assertEqual(report["applied"][0][2], 1)  # 只应用了 1 个键
            got = json.load(open(paths[0], encoding="utf-8"))["shapes"][0]["attributes"]
            self.assertEqual(got, {"door": "open", "orientation": "flat"})

    def test_cancel_midway_keeps_done(self):
        with tempfile.TemporaryDirectory() as d:
            paths = self._mk_targets(
                d, 4, lambda i: [shape("car", 105, 100, 305, 300)])
            report = propagate(self.SRC, self.SRC_ATTRS, paths, 4, 0.5,
                               ["door"],
                               should_cancel=lambda: True)  # 立即取消
            self.assertTrue(report["cancelled"])




class TestStructuralJson(unittest.TestCase):
    """回归：合法 JSON 但缺 shapes 键 → invalid_json 跳过不炸轮。"""

    def test_missing_shapes_skipped(self):
        import json
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "broken.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"foo": 1}, f)
            src = [{"label": "car", "bbox": (0, 0, 100, 100)}]
            report = propagate(src, [{"door": "open"}],
                               [p], 1, 0.5, ["door"])
            self.assertEqual(report["applied"], [])
            self.assertEqual(report["skipped"][0][1], "invalid_json")
            with open(p, encoding="utf-8") as f:
                self.assertNotIn('"shapes"', f.read())  # 未被写入


if __name__ == "__main__":
    unittest.main()
