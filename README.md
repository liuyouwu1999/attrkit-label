<div align="center">

<img src=".github/assets/logo.png" width="140" alt="attrkit logo"/>

# attrkit-label

**给检测框标注逐实例属性**

[![License: GPL v3](https://img.shields.io/badge/License-GPL%20v3-blue.svg)](LICENSE)
![Based on](https://img.shields.io/badge/based%20on-X--AnyLabeling%20v4.3.2-0B5CB5)

简体中文 | [English](README.en.md)

> 本项目基于 [CVHub520/X-AnyLabeling](https://github.com/CVHub520/X-AnyLabeling) 修改，与上游作者无隶属或背书关系；X-AnyLabeling 名称归其作者所有。

基于 [X-AnyLabeling](https://github.com/CVHub520/X-AnyLabeling) v4.3.2 的属性标注扩展：
检测框除类别外再标属性，属性键和取值在 `attributes.json` 里声明（如 `helmet: no/yes`）。

[安装与启动](#安装与启动) · [核心特性](#核心特性) · [使用](#使用) · [工具链](#与-attrkit-工具链) · [License](#license)

</div>

## 与 attrkit 工具链

- [attrkit-train](https://github.com/liuyouwu1999/attrkit-train)（AGPL-3.0）：消费本工具产出的属性标签，训练「检测+属性」模型
- [attrkit-infer](https://github.com/liuyouwu1999/attrkit-infer)（MIT）：C++ 推理端
- 三仓对接面只有属性标签格式、ONNX 模型、属性 INI 三种文件

## 为什么需要属性标注

现有算法在处理多状态判定或细致类型判定时，通常有两种范式：一是先由检测网络定位目标，再级联分类网络判定状态；二是将状态直接编码为检测类别联合训练。本工具对应的标注环节引入属性建模，用属性描述主体的状态：例如「人」是主体类别，是否戴头盔、是否穿反光衣、是否携带危险物品等是依附于主体的属性。目标类别与目标状态就此解耦，优势如下：

1. 类别空间稳定：若把状态纳入类别枚举（如 `person_no_helmet`），类别数会随属性组合增长，标注规范也要同步扩展；属性建模下新增状态只需补属性标注，类别表不变。
2. 没有重复框：部分状态和主体特征差异较小，拆成独立类别后，训练端容易出现同一目标多个类别不同、位置高度重叠的框；属性建模下每个主体只输出一个框并携带一组属性。
3. 部署高效：单模型单次前向同时完成主体检测与属性识别，不需要级联多个分类网络，适合边缘部署。
4. 状态扩展成本低：新增属性状态只需补标注并微调属性头，检测器主体不用动。
5. 弱项可观测：验证阶段输出逐属性 AP，哪个状态档位弱直接可见，便于针对性优化。

## 安装与启动

```bash
# Python >= 3.11
git clone https://github.com/liuyouwu1999/attrkit-label && cd attrkit-label
pip install -e .
xanylabeling        # 或 python anylabeling/app.py
```

## 相对上游 v4.3.2 的修改

上游 X-AnyLabeling v4.3.2 已具备属性面板与编辑弹窗属性；本 fork 在其上新增：

- `attributes.json` 侧车 schema：打开图像目录自动加载，`__widget_types__` 声明控件（下拉/单选/文本）
- 属性完整性校验（`F4`）：扫描全部标注文件，报告缺属性 / 取值越界的框
- 属性统计、快捷编辑、批量编辑、属性管理对话框
- 跨帧延续属性 + 延续模式（`Ctrl+Shift+G`）：同名框按属性带到下一帧，数量变化或位移过大自动退出
- YOLO 导出/导入携带属性取值列（`cls cx cy w h a1 a2...`，未标注为 -1）＋ `--attributes` CLI

## 核心特性

- 按类目声明属性键和取值枚举，画框后在属性面板选值
- 新画的框自动补默认属性，未确认值在画布上带 `?` 提示
- 属性沿同名/相邻帧传播，视频序列标一次即可
- `F4` 校验漏配和越界取值；换标签自动清残留属性
- 双击框的编辑标签弹窗内可直接改属性
- 统计对话框中文化

## 使用

1. 图片目录放一个 `attributes.json`，打开图片时自动加载。属性默认渲染成下拉框，
   `__widget_types__` 可以改成 `radiobutton` / `lineedit` 等：

```json
{
  "vehicle": {
    "type": ["bus", "car", "truck"]
  },
  "__widget_types__": {
    "vehicle": { "type": "radiobutton" }
  }
}
```

2. 画框后在属性面板选值，取值随框保存在会话 JSON（各 shape 的 `attributes` 字段）。
   新画的框自动补默认值，未确认的画布上带 `?`。
3. `F4` 校验全部标注文件，漏配属性、取值越界的框逐个报出。换标签自动清残留属性，
   无属性类目不受影响。
4. 属性沿同名/相邻帧传播，视频序列标一次即可。
5. 延续模式（右键菜单或 `Ctrl+Shift+G`，macOS 为 `⇧⌘G`）：选中框后按下一张（D），
   属性自动带到下一张的同名匹配框（IoU 最大者）并选中，接着改、接着按 D 走完整段序列；
   同名框数量变化或位移过大（IoU < 0.5）自动退出并提示。
6. 导出 YOLO 时属性写成取值下标列（`cls cx cy w h a1 a2...`，未标注为 -1），
   即 attrkit-train 的训练标签格式。菜单导出在图片目录带 `attributes.json` 时自动带上（GUI 导入则图片目录 / 标注目录都会查找）；
   命令行显式指定 schema：

```bash
xanylabeling convert --task xlabel2yolo --mode detect --images ./images \
    --labels ./labels --output ./labels_yolo --classes classes.txt \
    --attributes ./attributes.json
```

   `--attributes` 同样作用于 `yolo2xlabel`（导入还原属性）。

左下角的图像验收状态（未验收/合格/不合格）是上游功能，与属性标注无关。
画框、快捷键等操作与上游一致，参见[上游仓库](https://github.com/CVHub520/X-AnyLabeling)。

## 截图

选中实例后在属性面板点选取值，画布上每个框叠显 `type: car/truck`：

![属性面板与画布叠显](.github/assets/screenshot_panel_car.jpg)

双击框，编辑标签弹窗内直接改属性：

![编辑标签弹窗](.github/assets/screenshot_edit_dialog.jpg)

右键菜单「延续模式」（`Ctrl+Shift+G`），选中框按 D 逐帧带属性走完视频序列：

![延续模式](.github/assets/screenshot_continue_mode.jpg)

![architecture](docs/architecture.png)

*「检测+属性」模型的训练与部署全景：属性标注由本工具产出训练标签，训练与推理分别由
attrkit-train / attrkit-infer 完成。*

![head](docs/head_architecture_zh.svg)

*attrkit-train 的 `DetectWithAttributes` 检测头：本工具产出的逐实例属性标签即按此属性体系标注（每个检测框带 Dc 个属性 logits）。*

## 测试

```bash
pip install PyQt6 pytest PyYAML pillow openai requests termcolor tqdm importlib_metadata natsort markdown qrcode jsonlines \
    json_repair qimage2ndarray opencv-python-headless
QT_QPA_PLATFORM=offscreen pytest tests/test_labeling/test_attr_propagate.py \
    tests/test_labeling/test_attr_propagate_mode.py tests/test_labeling/test_label_widget_attributes.py \
    tests/test_labeling/test_label_dialog_attributes.py tests/test_utils/test_label_converter.py -q
```

## License

GPL-3.0（跟随上游）— 见 [LICENSE](LICENSE)。基于 [CVHub520/X-AnyLabeling](https://github.com/CVHub520/X-AnyLabeling)
v4.3.2 修改，上游版权归上游作者所有；本仓修改部分以 GPL-3.0 分发。
