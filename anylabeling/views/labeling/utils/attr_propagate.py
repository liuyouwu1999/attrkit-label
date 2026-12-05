# anylabeling/views/labeling/utils/attr_propagate.py
"""跨帧属性延续：纯函数核心（无 Qt 依赖）。

匹配规则：同 label + IoU >= 阈值；全局按 (-iou, src_idx,
tgt_idx) 排序贪心一一配对；写盘走 dict 级往返 + 原子替换，不经 LabelFile。
"""
import json
import os
import tempfile


def bbox_from_points(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def rect_iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def match_pairs(sources, targets, iou_threshold=0.5):
    cands = []
    for si, s in enumerate(sources):
        for ti, t in enumerate(targets):
            if s["label"] != t["label"]:
                continue
            iou = rect_iou(s["bbox"], t["bbox"])
            if iou >= iou_threshold:
                cands.append((iou, si, ti))
    cands.sort(key=lambda c: (-c[0], c[1], c[2]))
    used_s, used_t, pairs = set(), set(), []
    for iou, si, ti in cands:
        if si in used_s or ti in used_t:
            continue
        used_s.add(si)
        used_t.add(ti)
        pairs.append((si, ti))
    return pairs


def write_json_atomic(path, data):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass  # 清理失败不掩盖原始异常
        raise


def propagate(sources, source_attrs_list, target_paths, n, iou_threshold,
              attr_keys, on_progress=None, should_cancel=None,
              attr_config=None):
    report = {"applied": [], "skipped": [], "cancelled": False}
    for path in target_paths[:n]:
        if should_cancel is not None and should_cancel():
            report["cancelled"] = True
            break
        if not os.path.exists(path):
            report["skipped"].append((path, "no_label_file", ""))
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or not isinstance(
                    data.get("shapes"), list):
                raise ValueError("missing or invalid 'shapes' field")
        except Exception as e:  # 损坏/结构非法 JSON 不炸整轮
            report["skipped"].append((path, "invalid_json", str(e)))
            continue
        targets = [{"label": s.get("label", ""),
                    "bbox": bbox_from_points(s["points"])}
                   for s in data["shapes"]]
        pairs = match_pairs(sources, targets, iou_threshold)
        if not pairs:
            no_match = [(s["label"], i) for i, s in enumerate(sources)]
            report["skipped"].append((path, "no_match", no_match))
            continue
        n_keys = 0
        matched_src = set()
        for si, ti in pairs:
            matched_src.add(si)
            t_shape = data["shapes"][ti]
            if "attributes" not in t_shape:  # 目标缺失 attributes 键时补建
                t_shape["attributes"] = {}
            for k in attr_keys:
                if k in source_attrs_list[si]:
                    if t_shape["attributes"].get(k) != source_attrs_list[si][k]:
                        t_shape["attributes"][k] = source_attrs_list[si][k]
                        n_keys += 1
            # 属性补全不变式：被触碰的框，配置内缺失键补首选项（与面板路径一致）
            cfg = (attr_config or {}).get(t_shape.get("label")) or {}
            for k, options in cfg.items():
                if (k not in t_shape["attributes"]
                        and isinstance(options, list) and options):
                    t_shape["attributes"][k] = options[0]
        unmatched = [(s["label"], i) for i, s in enumerate(sources)
                     if i not in matched_src]
        write_json_atomic(path, data)
        report["applied"].append((path, len(pairs), n_keys))
        if unmatched:
            report["skipped"].append((path, "no_match", unmatched))
        if on_progress is not None:
            on_progress(path)
    return report
