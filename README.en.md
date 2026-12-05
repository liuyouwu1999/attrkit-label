<div align="center">

<img src=".github/assets/logo.png" width="140" alt="attrkit logo"/>

# attrkit-label — attr-YOLO

**Per-instance attribute annotation for detection boxes**

[![License: GPL v3](https://img.shields.io/badge/License-GPL%20v3-blue.svg)](LICENSE)
![Based on](https://img.shields.io/badge/based%20on-X--AnyLabeling%20v4.3.2-0B5CB5)

[简体中文](README.md) | English

> Based on [CVHub520/X-AnyLabeling](https://github.com/CVHub520/X-AnyLabeling); not affiliated with or endorsed by the upstream authors; the X-AnyLabeling name belongs to its authors.

An attribute-annotation extension on top of
[X-AnyLabeling](https://github.com/CVHub520/X-AnyLabeling) v4.3.2: detection boxes carry
attributes besides the class label; the attribute schema is declared in an `attributes.json`
file (e.g. `helmet: no/yes`).

[Install](#install--run) · [Features](#key-features) · [Usage](#usage) · [Toolkit](#the-attrkit-toolkit) · [License](#license)

</div>

## The attrkit toolkit

- [attrkit-train](https://github.com/liuyouwu1999/attrkit-train) (AGPL-3.0): trains detection+attribute models from these labels
- [attrkit-infer](https://github.com/liuyouwu1999/attrkit-infer) (MIT): C++ inference side
- The three repos connect only through three file types: attribute label format, ONNX model, attribute INI

## Why attributes instead of splitting classes?

To tell whether a person wears a helmet or whether a car is a truck, the common approaches
are: a detection model plus cascaded classifiers for the state, or encoding the state into
classes, treating `person_no_helmet` as one class. In attrkit, the state does not occupy the
class table: "person" remains one class, and helmet on/off, reflective vest on/off and
dangerous item carried are output as attributes together with each detection box. Five
benefits:

1. With states as classes, the class count grows with attribute combinations; with attributes,
   a new state only needs one more set of attribute labels, and the class table stays
   unchanged.
2. A person on the phone differs little in appearance from one who isn't. As separate classes,
   the detector tends to output two heavily overlapping boxes with different classes on the
   same person, and both boxes can survive. With attributes, the options within one attribute
   are mutually exclusive — decoding picks exactly one value per attribute, so a box never
   carries both "on the phone" and "not on the phone", and the number of boxes is decided by
   the detection head alone.
3. Deployment uses a single model: one forward pass outputs boxes and attributes together,
   without cascaded classifiers. Memory usage and latency are lower, which suits edge devices.
4. Adding an attribute means adding one set of labels and fine-tuning the attribute head; the
   detector backbone is not retrained.
5. Validation reports per-attribute AP. In the cascade approach, the state is judged by a
   classifier whose metrics are separate from the detection metrics, so a failing state means
   checking several models. With states as classes, a single class AP mixes localization error
   with state error, and the state's own accuracy cannot be separated out. Attributes are
   evaluated per group, so a weak attribute value can be found directly and targeted with more
   data.

## Install & run

```bash
# Python >= 3.11
git clone https://github.com/liuyouwu1999/attrkit-label && cd attrkit-label
pip install -e .
xanylabeling        # or: python anylabeling/app.py
```

## Changes relative to upstream v4.3.2

Upstream X-AnyLabeling v4.3.2 already ships an attribute panel and edit-dialog attributes;
this fork adds:

- `attributes.json` sidecar schema: auto-loaded when opening an image folder, with
  `__widget_types__` declaring the widget per group (combobox / radio / lineedit)
- Attribute completeness validation (`F4`): scans all label files, reports boxes with missing
  or out-of-schema values
- Attribute statistics, quick-edit, batch-edit and attribute-manager dialogs
- Cross-frame attribute propagation + continuation mode (`Ctrl+Shift+G`): carries attributes
  to the matching box on the next frame; exits automatically on count change or large shifts
- YOLO export/import carrying attribute value columns (`cls cx cy w h a1 a2...`, -1 when
  unset) plus a `--attributes` CLI flag

## Key features

- Attribute keys and value enums are declared per class; pick values in the panel after drawing
- Newly drawn boxes get default attributes automatically; unconfirmed values show a `?` on canvas
- Attributes propagate along named/adjacent frames — annotate a video sequence once
- `F4` validates every label file for missing and out-of-schema values; switching a label clears stale attributes
- Attributes are editable in the edit-label dialog as well
- Localized (Chinese) statistics dialog

## Usage

1. Put an `attributes.json` next to your images; it loads automatically on open. Attributes
   render as comboboxes by default; `__widget_types__` switches to `radiobutton` / `lineedit`
   and so on:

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

2. Draw a box and pick values in the attribute panel; values are saved per box in the session
   JSON (each shape's `attributes` field). New boxes get default values automatically;
   unconfirmed ones show a `?` on canvas.
3. `F4` validates all label files and reports boxes with missing or out-of-schema values.
   Switching a label clears stale attributes; attribute-less classes are unaffected.
4. Attributes propagate along named/adjacent frames — annotate a video sequence once.
5. Continuation mode (right-click menu or `Ctrl+Shift+G`): select a box and press Next
   Image (D) — its attributes carry over to the same-label box with the highest IoU on
   the next frame, which gets selected; keep editing and pressing D to walk the whole
   sequence. Auto-exits with a hint when the same-label box count changes or the box
   moves too far (IoU < 0.5).
6. YOLO export writes attribute values as index columns (`cls cx cy w h a1 a2...`,
   -1 when unset) — the training label format of attrkit-train. Menu export picks up
   `attributes.json` from the images folder automatically; GUI import looks in both
   the images folder and the annotation folder. The CLI takes it explicitly:

```bash
xanylabeling convert --task xlabel2yolo --mode detect --images ./images \
    --labels ./labels --output ./labels_yolo --classes classes.txt \
    --attributes ./attributes.json
```

   `--attributes` also applies to `yolo2xlabel` (attributes restored on import).

The image acceptance status widget (pending / pass / fail) is an upstream feature, unrelated to
attributes. Drawing and shortcuts work the same as upstream — see the
[upstream repo](https://github.com/CVHub520/X-AnyLabeling).

## Screenshots

Select an instance and pick values in the attribute panel; every box overlays its
`type: car/truck` on canvas:

![Attribute panel and canvas overlay](.github/assets/screenshot_panel_car.jpg)

Double-click a box to edit its attributes right in the label dialog:

![Edit dialog with attributes](.github/assets/screenshot_edit_dialog.jpg)

Continuation mode in the right-click menu (`Ctrl+Shift+G`): select a box, press D,
attributes follow frame by frame:

![Continuation mode](.github/assets/screenshot_continue_mode.jpg)

![architecture](docs/architecture_en.png)

*Training and deployment overview of the detection+attribute model: attribute labels produced
by this tool feed attrkit-train, and attrkit-infer handles inference.*

![head](docs/head_architecture.svg)

*The `DetectWithAttributes` head in attrkit-train consumes the per-instance attribute labels this tool
produces (each box carries Dc attribute logits).*

## Tests

```bash
pip install PyQt6 pytest PyYAML pillow openai requests termcolor tqdm importlib_metadata natsort markdown qrcode jsonlines \
    json_repair qimage2ndarray opencv-python-headless
QT_QPA_PLATFORM=offscreen pytest tests/test_labeling/test_attr_propagate.py \
    tests/test_labeling/test_attr_propagate_mode.py tests/test_labeling/test_label_widget_attributes.py \
    tests/test_labeling/test_label_dialog_attributes.py tests/test_utils/test_label_converter.py -q
```

## License

GPL-3.0 (follows upstream) — see [LICENSE](LICENSE). Based on
[CVHub520/X-AnyLabeling](https://github.com/CVHub520/X-AnyLabeling) v4.3.2; upstream copyright
belongs to its authors, this repo's modifications are distributed under GPL-3.0.
