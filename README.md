简体中文 | [English](README.en.md)

# cn-braille-brf

将中文书籍、文章或结构化文档转换为符合《国家通用盲文方案》（GF 0019-2018）的纯 ASCII `.brf` 工具集与 Agent Skill。

## 核心特点

- **格式与行宽可选**：每行最大方数（`--width`）默认不折行，可按需指定任意正整数；支持整篇单文件输出或按小节拆分（`--split-sections`）。
- **低成本高精度多音字消歧**：本地引擎初扫全文后，仅抽取非词组高频多音字并按上下文去重，以“默认读音 + 仅返回例外编号”的稀疏格式交由代理或语言模型校验，再通过引擎手动覆写接口精确回放。
- **全量校验与无硬件审校**：渲染结束后自动校验全部 `.brf` 的字节合法性、零空行与行宽上限；自带 BRF 转 Unicode 盲文及单句分词/读音诊断工具，无盲文设备也能协同审校。
- **双形态可用**：既可作为独立 Python CLI 运行，也包含标准 `SKILL.md`，可直接安装到支持 Skill 规范的 AI 代理中。

## 引擎依赖说明

本仓库仅包含 Apache License 2.0 许可的转换编排脚本与文档，**不包含**任何第三方盲文引擎二进制文件或加密词库数据。

运行前请自行准备兼容 BWordX FFI 的本地引擎（如上游项目 [ShiKuangBrailleTranslate](https://github.com/TomJoey/ShiKuangBrailleTranslate) 的发行包解压目录，其内含 `lib/x64/braille_ffi.dll` 或 `lib/x86/braille_ffi.dll` 与 `lib/data/`），然后设置环境变量或在命令中传入 `--engine-dir`：

```bash
export BWORDX_DIR=/path/to/bwordx-unpacked
```

## 快速开始

### 1. 抽取文档与多音字任务

```bash
python scripts/extract_polyphones.py \
  --input ./article.md \
  --work-dir ./work \
  --engine-dir /path/to/bwordx-unpacked
```

输入支持单个 `.txt` / `.md` 文件、包含多篇文本的目录，或标准结构化 `.json`（格式见下文）。

### 2. 生成多音字消歧结果（可选）

读取 `./work/poly_tasks.json`，按批次判断每个 `[字]` 在语境中的非默认读音，逐批写入 `./work/poly_decisions.jsonl`（每行一个 JSON 对象，含 `task_id` 与 `decisions`）。

如果文本较短或已有现成覆写表，可跳过此步，直接用引擎默认结果或 `--overrides` 渲染。

### 3. 渲染 `.brf` 并执行验收

```bash
python scripts/render_brf.py \
  --docs ./work/documents.json \
  --tasks ./work/poly_tasks.json \
  --decisions ./work/poly_decisions.jsonl \
  --out-dir ./out \
  --engine-dir /path/to/bwordx-unpacked \
  --width 32
```

### 4. 反向审校与单句测试

```bash
python scripts/inspect_brf.py --decode ./out/article.brf --limit 20
python scripts/inspect_brf.py --text "今天天气很好，我们在地里种菜。" --overrides "{\"10\":\"di4\"}"
```

## 标准 JSON 输入格式

如需接入 EPUB、HTML、Docx 等其他格式解析器，可先转为以下 JSON 再交给 `extract_polyphones.py`：

```json
{
  "documents": [
    {
      "id": "sample",
      "title": "示例文集",
      "sections": [
        {
          "title": "第一章",
          "paragraphs": [
            {"id": "sample:1:1", "text": "你好，世界。"}
          ]
        }
      ]
    }
  ]
}
```

`paragraphs` 也可直接为纯字符串数组。

## 测试

```bash
python -m unittest discover -s tests -v
```

若设置了 `BWORDX_DIR`，测试会自动额外执行基于真实引擎的多音字覆写与端到端渲染验收测试。

## 许可证

本仓库源码与文档采用 [Apache License 2.0](LICENSE)。外部盲文引擎与上游数据文件受其各自原许可证约束。
