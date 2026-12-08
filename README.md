# docscan-mac

把手机拍的纸质文档照片，自动处理成“扫描件”并合并为一个 A4 PDF。

适合批量处理合同、发票、论文、表格等照片。整个流程在本机离线运行，不上传图片。

## 它做什么

- 自动检测纸张四角（Apple Vision）
- 透视矫正，把倾斜/梯形页面拉正
- 裁掉桌面和背景
- 输出 A4 / 300 dpi
- 文本页自动黑白增强，带红章的页面自动保留彩色
- 自动清理页边阴影、黑边和纸张纹理
- 支持单页旋转、擦白、裁切、彩色/黑白覆盖
- 生成逐页预览图，方便交付前检查
- 合并为一个 PDF，按文件名自然排序（`IMG_2` 在 `IMG_10` 前）

## 环境

- macOS 12 或更新版本
- Python 3.10+
- 依赖 Apple Vision、OpenCV、Pillow、img2pdf

Linux/Windows 不可用，因为核心找边使用的是 macOS Vision。

## 安装

```bash
cd docscan-mac
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

如果只想运行测试：

```bash
python -m pip install -e ".[dev]"
pytest
```

## 快速开始

```bash
docscan ./照片目录 -o 合同扫描版.pdf
```

可以复制 `examples/contract.json` 来设置单页擦白、旋转、彩色模式和页边清理。配置中的文件名仅作演示，使用前请将 `pages` 中的键替换为自己的照片文件名。

```bash
docscan ./照片目录 -o 合同扫描版.pdf --config examples/contract.json
```

默认按文件名自然排序，输出：

- `合同扫描版.pdf`
- `合同扫描版_preview.jpg`（逐页预览）
- 临时逐页 JPEG 会在 PDF 写完后自动删除

保留逐页 JPEG：

```bash
docscan ./照片目录 -o 合同扫描版.pdf --keep-pages ./pages
```

## 常用参数

```text
--config FILE          JSON 配置（默认参数 + 单页覆盖）
--mode auto|color|bw   全局模式；auto 按红色印章自动判断
--border T,R,B,L       页边清理比例，默认 0.04,0.08,0.04,0.03
--crop T,R,B,L         裁切比例，默认 0,0,0,0
--rotate-all 90        所有页面先旋转，单页覆盖优先
--rotate NAME=90       单页旋转，可重复
--erase NAME=x,y,w,h   单页擦白区域，可重复
--dpi 300              输出分辨率
--quality 92           JPEG 质量
--no-contact-sheet     不生成预览
--debug                保存检测框调试图
--recursive            递归查找子目录
--reverse              反向排序
--force                覆盖已有 PDF
--dry-run              只列出图片，不处理
```

例子：

```bash
# 第 2 页是横向表格，顺时针转 90 度
docscan ./照片 -o out.pdf --rotate page-02.jpg=90

# 第 1 页左上角有夹子，擦掉顶部 8% / 左侧 20% 的区域
docscan ./照片 -o out.pdf --erase page-01.jpg=0,0,0.2,0.08

# 使用配置里的单页彩色/旋转/擦白设置
docscan ./照片 -o out.pdf --config examples/contract.json
```

## 单页配置

`--config` 适合固定批次的覆盖参数：

```json
{
  "defaults": {
    "mode": "auto",
    "border": [0.05, 0.13, 0.05, 0.04]
  },
  "pages": {
    "page-01.jpg": {
      "mode": "color",
      "erase": [[0.0, 0.0, 0.2, 0.08]]
    },
    "page-02.jpg": {
      "rotate": 90,
      "border": [0.05, 0.08, 0.05, 0.04]
    }
  }
}
```

字段说明：

| 字段 | 说明 |
|---|---|
| `mode` | `auto` / `color` / `bw` |
| `rotate` | 顺时针 `0/90/180/270` |
| `border` | 上、右、下、左的页边清理比例，0~1 |
| `crop` | 上、右、下、左的裁切比例，0~1 |
| `erase` | 擦白矩形列表，`[x, y, w, h]`，相对页面尺寸 |

`pages` 的 key 可以是文件名（`page-02.jpg`），也可以是去掉扩展名的 stem（`page-02`）。

没有配置文件时，所有页面使用默认值。

## 输出质量控制

- 文本页默认用黑白模式，纸更白、字更黑。
- 有红色印章/签字的页面会自动改用彩色模式；也可以用配置强制彩色。
- 横向内容页需要 `rotate: 90`，输出 PDF 会自动变成 A4 横向页。
- 自动裁边会收掉少量空白页面边，但不会主动裁掉正文。

## 已知限制

这是二维图像矫正，不是 3D 扫描：

- 纸张严重卷曲、折角、强反光无法完全消除。
- 页面被手指遮住、缺角、强烈阴影时，需要重拍或手动擦白。
- 自动找边失败时，可以加 `--rotate` 重试；仍失败时应换一张更清晰的照片。
- 本工具不包含 OCR；如果需要可搜索文字，可后续接入 `ocrmypdf`。

## 隐私

**不要提交真实扫描件。** 合同、病历、发票通常包含姓名、电话、身份证号、公章等信息。

仓库的 `.gitignore` 已忽略常见图片和 PDF 输出；测试只使用合成图片或脱敏样本。

## 项目结构

```text
src/docscan/
├── cli.py           # 命令行入口
├── detect.py        # Vision 找纸边
├── rectify.py       # 旋转、透视变换、裁切
├── enhance.py       # 黑白/彩色增强、页边清理
├── pdf.py           # img2pdf 合并
├── settings.py      # 配置、自然排序、单页覆盖
├── pipeline.py      # 端到端流程
└── contactsheet.py  # 预览图
```

## 开发

```bash
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest
docscan --help
```

测试默认使用合成文档照片，不需要真实合同。

## 依赖与许可

本项目代码默认作为私有项目使用，尚未添加开源许可证。

第三方依赖：

- Apple Vision（系统框架）
- OpenCV（Apache-2.0）
- Pillow（HPND）
- img2pdf（LGPL-3.0）
- PyObjC（MIT）

如果要再分发，请根据实际使用方式确认 `img2pdf` 的 LGPL 义务。
