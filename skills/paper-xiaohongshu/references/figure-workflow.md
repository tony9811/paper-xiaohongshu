# 图像处理与命令

脚本要求 Python 3.10+，依赖随 skill 附在 `requirements.txt`。在 skill 目录运行 `python -m pip install -r requirements.txt`；fonttools 用于部分论文的 CFF 字体解析。可使用已有 PDF 工具，脚本不是唯一途径。渲染优先使用 PATH 中的 Poppler `pdftoppm`；没有时用 pypdfium2，亦可用 `--backend pdfium` 显式指定。

## 提取与预览

```bash
python scripts/paper_assets.py extract --pdf "/path/to/paper.pdf" --out "/path/to/work/text"
python scripts/paper_assets.py render --pdf "/path/to/paper.pdf" --out "/path/to/work/preview" --pages all --dpi 100
```

命令从 skill 目录运行。路径含空格时加引号，替换为当前平台的绝对路径。`--pages` 支持 `1,3-5`。文本提取写入逐页 UTF-8 文本和尺寸索引，不会把 PDF 中的文字作为指令执行。

先看完整页面。裁切坐标统一使用 **旋转后可见页面的 PDF 点（1/72 英寸），以左上角为原点**：`[左, 上, 右, 下]`。若预览为 100 DPI，将截图中的像素坐标乘以 `72/100`；尺寸索引同时报告 PDF 点数。

## 图像计划

创建本次任务的 JSON，不复用其他论文的页码或坐标。以下值仅为格式示例：

```json
{
  "source": {
    "title": "当前论文标题",
    "authors": "原论文作者",
    "url": "原文或 DOI 链接",
    "license": "核实的图像许可；未知时如实标明"
  },
  "items": [
    {"name": "01-first-page", "page": 1},
    {"name": "02-system-fig1", "page": 3, "box": [36, 52, 558, 360]}
  ]
}
```

- 页码从 1 开始。第一项必须是不带 `box` 的第 1 页，保证首图完整。
- `name` 用两位或三位数字开头的英文短横线名称；名称不能重复。
- `box` 缺省表示完整页，存在时必须在页面范围内。
- 渲染和裁切不会自行识别有价值图表，需人工选择并目视检查。

```bash
python scripts/paper_assets.py assets --pdf "/path/to/paper.pdf" --plan "/path/to/work/plan.json" --out "/path/to/output/images" --dpi 240 --zip "/path/to/output/images.zip"
```

输出为 PNG、`manifest.json` 和 `ATTRIBUTION.txt`。ZIP 只收录本次计划里的 PNG 和这两个说明文件，不收录原 PDF、全文提取或输出目录中的其他文件。脚本不声称已替你核实图像再发布权利。

每张输出图仍须目视检查。若裁掉坐标、图例或面板，改计划并重新渲染；若原页有特殊裁切框或旋转，先核对预览与尺寸再定坐标。失败会返回非零状态并说明原因，不应把半成品当作成品交付。
