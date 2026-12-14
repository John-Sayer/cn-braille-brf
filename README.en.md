[简体中文](README.md) | English

# cn-braille-brf

A Python toolkit and Agent Skill for converting Chinese text, Markdown, or structured documents into pure ASCII `.brf` files conforming to the Chinese National Common Braille Standard (`GF 0019-2018`).

## Highlights

- **Flexible width and layout**: Line width (`--width`) defaults to `0` (no wrapping) and accepts any positive integer; output can be a single `.brf` per document or split per section (`--split-sections`).
- **Low-cost polyphone disambiguation**: A local engine scans the full text first, extracts only non-phrase polyphone occurrences deduplicated by local context, and lets an agent or LLM classify exceptions in sparse JSON before replaying overrides via the engine's manual override API.
- **Automated verification and hardware-free review**: Built-in validation checks pure NABCC ASCII bytes, zero blank lines, and line width bounds; `inspect_brf.py` decodes `.brf` back to Unicode Braille (`U+2800..U+283F`) and prints word segmentation and pinyin sources for review without Braille hardware.
- **CLI and Agent Skill**: Works as standalone Python scripts and includes a standard `SKILL.md` for Agent Skill-compatible clients.

## External Engine Requirement

This repository contains only Apache-2.0 licensed orchestration scripts and documentation. It does **not** bundle third-party Braille engine binaries or dictionary data.

Prepare a local directory containing a BWordX FFI-compatible engine (such as an unpacked release of [ShiKuangBrailleTranslate](https://github.com/TomJoey/ShiKuangBrailleTranslate) containing `lib/x64/braille_ffi.dll` or `lib/x86/braille_ffi.dll` and `lib/data/`), then pass `--engine-dir` or set `BWORDX_DIR`:

```bash
export BWORDX_DIR=/path/to/bwordx-unpacked
```

## Quick Start

### 1. Extract documents and polyphone batches

```bash
python scripts/extract_polyphones.py \
  --input ./article.md \
  --work-dir ./work \
  --engine-dir /path/to/bwordx-unpacked
```

Supports single `.txt`/`.md` files, directories of text files, or structured `.json`.

### 2. Disambiguate polyphones (optional)

Process `./work/poly_tasks.json` in batches to record non-default readings into `./work/poly_decisions.jsonl` (one JSON object per line with `task_id` and `decisions`). Short texts or pre-built override maps can skip this step.

### 3. Render `.brf` and validate

```bash
python scripts/render_brf.py \
  --docs ./work/documents.json \
  --tasks ./work/poly_tasks.json \
  --decisions ./work/poly_decisions.jsonl \
  --out-dir ./out \
  --engine-dir /path/to/bwordx-unpacked \
  --width 32
```

### 4. Inspect and decode

```bash
python scripts/inspect_brf.py --decode ./out/article.brf --limit 20
python scripts/inspect_brf.py --text "今天天气很好，我们在地里种菜。" --overrides "{\"10\":\"di4\"}"
```

## Structured JSON Input

```json
{
  "documents": [
    {
      "id": "sample",
      "title": "Sample Collection",
      "sections": [
        {
          "title": "Chapter 1",
          "paragraphs": [
            {"id": "sample:1:1", "text": "你好，世界。"}
          ]
        }
      ]
    }
  ]
}
```

`paragraphs` may also be a plain array of strings.

## Tests

```bash
python -m unittest discover -s tests -v
```

When `BWORDX_DIR` is set, integration tests against the local engine run automatically.

## License

Licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for third-party interface and standard attributions.
