# -*- coding: utf-8 -*-
"""反向审校与单句诊断工具：
1. --decode: 把 .brf 文件还原为 Unicode 盲文，方便无硬件环境审阅；
2. --text:   直接用本地引擎分析中文例句的分词、多音字读音来源、Unicode 盲文与 BRF 输出。
"""

import argparse
import json
import sys

from bwordx_bridge import BWordXEngine, brf_to_uni, uni_to_brf


def cmd_decode(path, limit):
    with open(path, "rb") as f:
        raw = f.read().decode("ascii")
    lines = raw.splitlines()
    if limit > 0:
        lines = lines[:limit]
    for idx, ln in enumerate(lines, 1):
        print(f"{idx:4d} BRF: {ln}")
        print(f"     UNI: {brf_to_uni(ln)}")


def cmd_inspect_text(text, engine_dir, overrides_json):
    eng = BWordXEngine(engine_dir=engine_dir)
    overrides = json.loads(overrides_json) if overrides_json else None
    data = eng.translate(text, overrides=overrides)
    segs = "|".join(p["text"] for p in data.get("pieces", []))
    polys = []
    for p in data.get("pieces", []):
        for sy in p.get("syllables", []):
            if len(sy.get("candidates", [])) > 1 or sy.get("source") == "manual":
                polys.append(f"{sy['pos']}:{sy['hanzi']}({sy['pinyin']}/{sy['source']})")
    uni = data["braille"]
    print("TXT:", text)
    print("SEG:", segs)
    print("PLY:", " ".join(polys))
    print("UNI:", uni)
    print("BRF:", uni_to_brf(uni))


def main():
    parser = argparse.ArgumentParser(description="BRF 反向解码与盲文逐字审校工具")
    parser.add_argument("--decode", default="", help="要转为 Unicode 盲文审阅的 .brf 文件路径")
    parser.add_argument("--limit", type=int, default=30, help="--decode 时最多输出行数（0 表示全部）")
    parser.add_argument("--text", default="", help="要逐字诊断的中文句子")
    parser.add_argument("--overrides", default="", help="手动读音覆写 JSON，例如 {\"0\":\"di4\"}")
    parser.add_argument("--engine-dir", default="", help="本地引擎根目录（也可通过 BWORDX_DIR 指定）")
    args = parser.parse_args()

    if args.decode:
        cmd_decode(args.decode, args.limit)
    elif args.text:
        cmd_inspect_text(args.text, args.engine_dir or None, args.overrides)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
