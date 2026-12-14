---
name: cn-braille-brf
description: 将中文长文本、电子书或文档转换为符合《国家通用盲文方案》(GF 0019-2018) 的纯 ASCII `.brf` 文件。适用于需要将中文文档按可选行宽转为盲文，并对多音字做低成本语境消歧与全量点位验收的任务。
---

# 中文文本转国家通用盲文 BRF

将中文纯文本（`.txt` / `.md`）或结构化文档（`.json`）转换为纯 NABCC ASCII `.brf`，采用三阶段流水线控制多音字误读与模型开销：

1. **阶段 1（本地初扫与语境去重）**：调用本地 BWordX 引擎扫描全文，抽取高频歧义多音字的非词组出现，按前后各 3 字去重、保留前后各 6 字语境，打包成单字/多字批次。
2. **阶段 2（稀疏多音字消歧）**：对每批去重语境，按“给定默认读音、只返回例外条目编号”的稀疏格式由代理或语言模型判定读音，逐批写入 JSONL 断点文件。
3. **阶段 3（覆写渲染与全量验收）**：把判定后的读音通过 BWordX 手动覆写接口回放编码为 `.brf`，按可选行宽输出，并运行全量字节、空行与行宽校验。

## 前置依赖

本技能不包含第三方盲文引擎二进制与词库数据。运行前需自行获取兼容 BWordX FFI 接口的本地引擎目录（含 `lib/x64/braille_ffi.dll` 或 `lib/x86/braille_ffi.dll` 及 `lib/data/`），并通过环境变量 `BWORDX_DIR` 或命令行 `--engine-dir` 指定其路径。

## 执行步骤

### 1. 抽取文档与多音字批次

```bash
python scripts/extract_polyphones.py \
  --input <输入文件或目录> \
  --work-dir <中间目录> \
  --engine-dir <引擎目录>
```

可选参数：

- `--poly-spec custom.json`：传入自定义多音字词表覆盖默认配置。
- `--pre-split rules.json`：传入 `[["误合并词", "词1 词2"], ...]` 形式的 JSON，处理特定领域术语或易误合并的相邻词。
- `--section-regex`：自定义小节标题正则（默认识别 Markdown 标题与常见中文章节标题）。
- `--chunk-size` / `--pack-limit`：控制每轮单字与多字合并批次条目上限。

输出：`<中间目录>/documents.json` 与 `<中间目录>/poly_tasks.json`。

### 2. 分批多音字消歧（稀疏输出）

按 `poly_tasks.json` 中的每个 `task` 逐批判定：

- 每个任务只判断方括号 `[字]` 的规范普通话读音，不改写原文。
- 提示模型“默认读音为 `default_py`，仅返回应读作 `other_pys` 的条目整数编号数组”。
- 若使用多轮子代理，每组复用单个代理连续处理 5 到 8 轮后释放，以兼顾前缀复用与上下文长度；遇到配额或限流错误时立即停止，不吞错写回退记录。
- 每完成一轮立即追加一行 JSON 到 `<中间目录>/poly_decisions.jsonl`：

```json
{"task_id": "T01_为_1", "decisions": {"为": {"wei2": [1, 4, 9]}}}
```

若文本较短或无需多音字消歧，可跳过此步直接进入阶段 3。

### 3. 编码输出与全量验收

```bash
python scripts/render_brf.py \
  --docs <中间目录>/documents.json \
  --tasks <中间目录>/poly_tasks.json \
  --decisions <中间目录>/poly_decisions.jsonl \
  --out-dir <输出目录> \
  --engine-dir <引擎目录> \
  --width <每行最大方数，0为不折行>
```

可选参数：

- `--width N`：每行最大方数，`0` 表示不折行，可按需指定任意正整数。
- `--split-sections`：按文档内小节拆分为独立 `.brf` 文件；不加则每份输入文档输出单个 `.brf`。
- `--overrides map.json`：直接传入已合并好的段落级读音覆写表，跳过 `--tasks` 与 `--decisions`。

### 4. 反向解码与单句核对

无盲文硬件环境时，可用 `scripts/inspect_brf.py` 核对输出：

```bash
python scripts/inspect_brf.py --decode <输出文件.brf> --limit 20
python scripts/inspect_brf.py --text "请把材料分为两份，放在地上。" --overrides "{\"11\":\"di4\"}"
```

## 验收底线

- 输出全部为纯 NABCC ASCII（字节范围 `0x20`–`0x5F` 与 `\r\n`），无非 ASCII 字符。
- 正文零空行、零多余尾随空格，遵循 GF 0019-2018 词组连写与句末标点不空方规则。
- 若指定了 `--width`，全部输出行均不得超宽。
- 详细编码表与覆写协议见 [references/braille_notes.md](references/braille_notes.md)。
