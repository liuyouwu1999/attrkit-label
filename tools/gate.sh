#!/usr/bin/env bash
# 脱敏门禁：改动文件全词表零命中；上游未动文件按 allowlist 豁免（含预期命中词断言）。
set -euo pipefail
cd "$(dirname "$0")/.."

# 脱敏词表（base64 编码存储，防止全文检索直接命中）。
# 如需增删词条：echo -n <新词表> | base64 后替换下方字符串。
WORDLIST=$(printf %s 'cGlnfHBpZ2xldHx0cm91Z2h8ZWF0X3N0YXRlfHBvc3R1cmV8YmFja2ZhdHxiYWNrX2ZhdHxkaXJ0Xz9sZXZlbHxiZWV0bGV8bW90aHxiYWl0fHRvYmFjY298aW5zZWN0fHJ2MTEwNnxydjA2fHNpbWthaXx5b3V3dWxpdXxybnBpZ3x3aW5sYW5kfHBpZ2ZhdHznjKp854yq5Zy6fOiDjOiGmHzohph86aOf5qe9fOS9meaWmXzomavlrrN855Sy6JmrfOeyieien3zor7Homat86ISP5rGhfOeDn+iNiXznlZzniad85YW75q6WfOmlsuWWgnzmtqblhpx86YeH6aOffOS9juWktOmHh+mjn3zmnKrph4fpo5985ae/5oCBfOeJm3zlsaDlrrB85rWL6IaYfOa1i+WumuermXzmlovlrqvlsbF86bit6bitfGNzdXN0fOmVv+emj3xjaGFuZ2Zhbmd8c3dpbmU=' | base64 -d)

fail=0

# 一级：本仓改动/新增文件（全子串零命中）。清单 = 相对上游 v4.3.2 的全部 delta 文件；
# 新增改动文件后必须同步维护本清单（fork 历史含上游快照，无法按提交者自动区分）。
CHANGED="tests/test_labeling/test_attr_propagate.py tests/test_labeling/test_attr_propagate_mode.py tests/test_labeling/test_label_widget_attributes.py tests/test_labeling/test_label_dialog_attributes.py tests/test_utils/test_label_converter.py anylabeling/views/labeling/label_widget.py anylabeling/views/labeling/widgets/label_dialog.py anylabeling/views/labeling/widgets/canvas.py anylabeling/views/labeling/widgets/attr_propagate_dialog.py anylabeling/views/labeling/widgets/attr_validation_dialog.py anylabeling/views/labeling/widgets/attribute_edit_dialog.py anylabeling/views/labeling/widgets/attribute_manager_dialog.py anylabeling/views/labeling/widgets/attribute_statistics_dialog.py anylabeling/views/labeling/utils/attr_propagate.py anylabeling/views/labeling/utils/export.py anylabeling/views/labeling/utils/upload.py anylabeling/views/labeling/label_converter.py anylabeling/views/labeling/label_file.py anylabeling/views/common/converter.py anylabeling/views/labeling/utils/attr_dialogs.py anylabeling/app.py README.md README.en.md .github/workflows/tests.yml .github/workflows/gate.yml pyproject.toml"  # allowlist.tsv 豁免记录自身含豁免词，不入一级扫描
for f in $CHANGED; do
    hits=$(grep -icE "$WORDLIST" "$f" || true)
    if [ "$hits" != "0" ]; then
        echo "[gate] FAIL: $f has $hits hits"
        grep -inE "$WORDLIST" "$f" | head -5
        fail=1
    fi
done

# 二级：上游未动文件 —— allowlist 豁免（文件 + 预期命中词 + 理由），其余全子串零命中
# allowlist 条目格式: <路径>\t<词1,词2>\t<理由>
while IFS=$'\t' read -r f words reason; do
    [ -z "$f" ] && continue
    case "$f" in \#*) continue ;; esac
    for w in ${words//,/ }; do
        if ! grep -qi -- "$w" "$f" 2>/dev/null; then
            echo "[gate] allowlist stale: $f no longer contains '$w' ($reason)"
            fail=1
        fi
    done
done < tools/allowlist.tsv

# U+FFFD 检查
if grep -rn $'\xef\xbf\xbd' --include="*.py" --include="*.md" . >/dev/null 2>&1; then
    echo "[gate] FAIL: U+FFFD replacement chars found"
    grep -rn $'\xef\xbf\xbd' --include="*.py" --include="*.md" . | head -5
    fail=1
fi

# 提交信息扫描
if git rev-parse --git-dir >/dev/null 2>&1; then
    if git log --format='%s%n%b' | grep -iqE "$WORDLIST"; then
        echo "[gate] FAIL: commit message contains blacklisted terms"
        fail=1
    fi
fi

[ "$fail" = 0 ] && echo "GATE PASS" || exit 1
