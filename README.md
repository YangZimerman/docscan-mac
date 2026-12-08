# docscan-mac

在 macOS 上，把一整个文件夹里的文档照片离线整理成一份 A4 PDF。适合批量处理手机拍摄的合同、发票和表格，或用同一份配置重复处理类似的文档。

- 用 Apple Vision 找到纸张四角，裁掉照片背景并矫正透视。
- 普通文字页做高对比度灰度增强。红色像素达到阈值时改用彩色增强，适合有红章或红笔签字的页面。
- 支持逐页旋转、裁切、擦白和指定彩色模式。默认生成整批缩略图，方便核对页序和裁切效果。

## 处理示例

| 脱敏后的原始照片 | Apple Vision 四角检测 | 透视矫正与彩色增强 |
| --- | --- | --- |
| ![石纹桌面上的金冠酒家收据，四周保留背景](docs/images/receipt-input.jpg) | ![红色检测框沿收据纸边连接四个角](docs/images/receipt-detected.jpg) | ![去除背景并矫正后的收据页面](docs/images/receipt-corrected.jpg) |

右图来自实际生成的横向 A4 PDF 页面。运行以下命令可复现，并保留四角检测图和逐页 JPEG。这个示例关闭了页边清理，以保留贴近纸边的手写内容。

```bash
mkdir -p receipt-demo
cp docs/images/receipt-input.jpg receipt-demo/receipt.jpg
docscan ./receipt-demo -o receipt.pdf --debug --keep-pages ./receipt-pages --border 0,0,0,0
```

示例图片采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。原照由 Collection of My Community SG 提供。输入图裁去部分桌面、移除二维码标签并遮盖姓名和签名。检测图和矫正图均由脱敏后的输入生成，矫正图缩小后用于展示。[Wikimedia Commons 馆藏照片](https://commons.wikimedia.org/wiki/File:Golden_Crown_Restaurant_Receipt.jpg)

## 安装

需要 **macOS 12+** 和 **Python 3.10+**。下载源码后，在仓库根目录运行：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
docscan --help
```

## 快速开始

将照片放到 `photos` 目录，再运行：

```bash
# 查看待处理图片和顺序
docscan ./photos -o contract.pdf --dry-run

# 确认顺序后生成 PDF
docscan ./photos -o contract.pdf
```

支持 JPEG、PNG 和 TIFF。文件按名称自然排序，比如 `IMG_2.jpg` 排在 `IMG_10.jpg` 前。默认输出 `contract.pdf` 和汇总预览 `contract_preview.jpg`，PDF 页面为 A4，目标分辨率为 300 DPI。

```bash
# 保留逐页 JPEG，并输出标记纸张四角的调试图
docscan ./photos -o contract-debug.pdf --keep-pages ./pages --debug
```

## 逐页配置

当一批照片里混有横向表格、红章或需要擦白的页角时，可复制 [合同示例配置](examples/contract.json)，将 `pages` 下的键换成自己的文件名。

```bash
cp examples/contract.json contract.json
docscan ./photos -o contract-configured.pdf --config contract.json
```

示例中，`page-01.jpg` 强制使用彩色增强，并擦白左上角宽 20%、高 8% 的矩形。`page-02.jpg` 在检测纸边前顺时针旋转 90°，并单独设置页边清理范围。

| 字段 | 含义 |
| --- | --- |
| `mode` | `auto` 按红色像素占比选择模式，`color` 使用彩色增强，`bw` 使用高对比度灰度增强 |
| `rotate` | 顺时针旋转角度，可选 `0`、`90`、`180`、`270` |
| `border` | 页边清理范围，依次为上、右、下、左，使用 0～1 的比例 |
| `crop` | 裁掉的页边比例，顺序与 `border` 相同 |
| `erase` | 擦白矩形列表，每项为 `[x, y, w, h]`。坐标原点在页面左上角，位置和尺寸均使用相对页面宽高的比例 |

`defaults` 应用于全批。命令行的全局参数覆盖 `defaults` 中的对应字段，逐页设置优先于全局设置。

`pages` 支持完整文件名（`page-01.jpg`）和不带扩展名的名称（`page-01`）。两种键同时匹配时，只采用完整文件名对应的逐页设置。要叠加配置和命令行参数，两处请使用完全相同的键。例如，配置用 `page-01.jpg` 设置了 `erase`，再传入 `--rotate page-01.jpg=90`，就会保留擦白区域并顺时针旋转 90°。两处设置同一字段时，以命令行为准。

## 常用参数

| 参数 | 用途 |
| --- | --- |
| `--mode auto\|color\|bw` | 指定全批默认增强模式 |
| `--rotate-all 90` | 批量顺时针旋转 90° |
| `--rotate page-02.jpg=90` | 指定单页旋转，可重复传入 |
| `--erase page-01.jpg=0,0,0.2,0.08` | 指定单页擦白区域，可重复传入 |
| `--dpi 300`、`--quality 92` | 设置目标分辨率和中间 JPEG 质量 |
| `--contact-sheet PATH`、`--no-contact-sheet` | 指定预览图路径或关闭预览 |
| `--force` | 覆盖已有 PDF |

## 处理限制

- 红章保色依据红色像素比例。红色页眉或图案也可能触发彩色模式，颜色较浅的印章可对该页显式指定 `color`。
- 输出是图像型 PDF，暂不包含 OCR 文本层。HEIC 照片需先转为 JPEG 或 PNG。
- 透视变换适用于平整纸张。遇到纸张卷曲、遮挡或强反光，建议重新拍摄。单页找边失败会中止整批处理，可根据报错文件名检查原图或尝试调整旋转角度。
- `--recursive` 包含子目录图片，`--reverse` 反转页序。可先用相同参数加 `--dry-run` 核对。输出路径与本批输入图片重合时会报错，包括使用 `--force` 时。

## 隐私与开发

图片在本机处理。PDF、预览图、保留的逐页 JPEG 和调试图都可能包含原始文档内容。提交问题或示例时，请使用合成样本或妥善脱敏的图片。

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

测试使用合成图片。端到端测试依赖 macOS 上可用的 Apple Vision。主要代码位于 [src/docscan](src/docscan)，命令行入口在 [cli.py](src/docscan/cli.py)，批处理流程在 [pipeline.py](src/docscan/pipeline.py)。

## 许可

本项目采用 [MIT 许可证](LICENSE)。版权所有 © 2026 YangZimerman。

第三方依赖包括 Apple Vision 系统框架、PyObjC、NumPy、OpenCV、Pillow 和 img2pdf，各自适用其上游许可。依赖声明见 [pyproject.toml](pyproject.toml)。
