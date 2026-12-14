# -*- coding: utf-8 -*-
"""阶段 3：按国家通用盲文 (GF 0019-2018) 生成纯 ASCII .brf 并执行全量校验。"""

import argparse
import json
import os
import shutil
import time
from collections import Counter, defaultdict

from bwordx_bridge import BWordXEngine, wrap_brf


def load_overrides_from_decisions(tasks_path, decisions_path):
    with open(tasks_path, "r", encoding="utf-8") as f:
        tasks = json.load(f)["tasks"]
    decisions_by_task = {}
    with open(decisions_path, "r", encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                rec = json.loads(ln)
                decisions_by_task[rec["task_id"]] = rec["decisions"]

    missing = [t["task_id"] for t in tasks if t["task_id"] not in decisions_by_task]
    if missing:
        raise RuntimeError(f"仍有 {len(missing)} 批任务未完成: {missing[:10]}")

    para_overrides = defaultdict(dict)
    py_stats = Counter()
    for task in tasks:
        dec = decisions_by_task[task["task_id"]]
        for sec in task["sections"]:
            hz = sec["char"]
            default_py = sec["default_py"]
            char_dec = dec.get(hz, {})
            id_to_py = {}
            for opy, id_list in char_dec.items():
                for lid in id_list:
                    id_to_py[lid] = opy
            for it in sec["items"]:
                py = id_to_py.get(it["id"], default_py)
                for rid, pos in it["refs"]:
                    para_overrides[rid][str(pos)] = py
                    py_stats[f"{hz}[{py}]"] += 1
    return para_overrides, py_stats


def load_overrides_direct(overrides_path):
    with open(overrides_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, dict) and "overrides" in raw:
        raw = raw["overrides"]
    return {rid: {str(k): v for k, v in mp.items()} for rid, mp in raw.items()}, Counter()


def validate_output_dir(out_dir, max_width=0):
    brf_files = []
    for root, _, files in os.walk(out_dir):
        for fn in sorted(files):
            if fn.endswith(".brf"):
                brf_files.append(os.path.join(root, fn))

    bad_bytes = 0
    blank_lines = 0
    observed_max_width = 0

    for fp in brf_files:
        with open(fp, "rb") as f:
            raw = f.read()
        for b in raw:
            if not (0x20 <= b <= 0x5F or b in (0x0D, 0x0A)):
                bad_bytes += 1
        lines = raw.decode("ascii").split("\r\n")
        if lines[-1] != "":
            raise AssertionError(f"缺少结尾 CRLF: {fp}")
        for ln in lines[:-1]:
            if not ln.strip():
                blank_lines += 1
            if len(ln) > observed_max_width:
                observed_max_width = len(ln)

    report = {
        "files": len(brf_files),
        "bad_bytes": bad_bytes,
        "blank_lines": blank_lines,
        "max_width": observed_max_width,
    }
    assert len(brf_files) > 0, "未生成任何 .brf 文件"
    assert bad_bytes == 0, f"发现 {bad_bytes} 个非法字节"
    assert blank_lines == 0, f"发现 {blank_lines} 处空行"
    if max_width > 0:
        assert observed_max_width <= max_width, f"行宽超限: {observed_max_width} > {max_width}"
    return report


def render_documents(
    documents,
    engine,
    out_dir,
    para_overrides=None,
    width=0,
    split_sections=False,
):
    para_overrides = para_overrides or {}
    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir, exist_ok=True)

    unhandled_total = 0
    total_sections = 0
    total_paragraphs = 0

    for doc in documents:
        doc_id = doc.get("id") or doc.get("title") or "document"
        title = doc.get("title") or doc_id
        sections = doc.get("sections", [])
        total_sections += len(sections)

        title_brf, t_data = engine.encode_brf(title)
        unhandled_total += len(t_data.get("unhandled", []))
        full_lines = list(wrap_brf(title_brf, width))

        sec_dir = os.path.join(out_dir, doc_id)
        pad_w = max(2, len(str(len(sections))))
        if split_sections:
            os.makedirs(sec_dir, exist_ok=True)

        for s_idx, sec in enumerate(sections, 1):
            sec_title = sec.get("title", "")
            sec_lines = []
            if sec_title:
                st_brf, st_data = engine.encode_brf(sec_title)
                unhandled_total += len(st_data.get("unhandled", []))
                wrapped_st = wrap_brf(st_brf, width)
                full_lines.extend(wrapped_st)
                sec_lines.extend(wrapped_st)

            for it in sec.get("items", []):
                total_paragraphs += 1
                rid = it["id"]
                seg_txt = it["seg"]
                ov = para_overrides.get(rid)
                body_brf, b_data = engine.encode_brf(seg_txt, overrides=ov)
                unhandled_total += len(b_data.get("unhandled", []))
                wrapped = wrap_brf(body_brf, width)
                full_lines.extend(wrapped)
                sec_lines.extend(wrapped)

            if split_sections and sec_lines:
                sec_path = os.path.join(sec_dir, f"{s_idx:0{pad_w}d}.brf")
                with open(sec_path, "wb") as f:
                    f.write(("\r\n".join(sec_lines) + "\r\n").encode("ascii"))

        if not split_sections:
            doc_path = os.path.join(out_dir, f"{doc_id}.brf")
            with open(doc_path, "wb") as f:
                f.write(("\r\n".join(full_lines) + "\r\n").encode("ascii"))

    report = validate_output_dir(out_dir, max_width=width)
    report["documents"] = len(documents)
    report["sections"] = total_sections
    report["paragraphs"] = total_paragraphs
    report["unhandled"] = unhandled_total
    return report


def main():
    parser = argparse.ArgumentParser(description="按国家通用盲文生成 BRF 并执行全量校验")
    parser.add_argument("--docs", required=True, help="阶段 1 生成的 documents.json 路径")
    parser.add_argument("--out-dir", required=True, help="BRF 输出目录")
    parser.add_argument("--engine-dir", default="", help="本地引擎根目录（也可通过 BWORDX_DIR 指定）")
    parser.add_argument("--tasks", default="", help="poly_tasks.json 路径（与 --decisions 配合）")
    parser.add_argument("--decisions", default="", help="poly_decisions.jsonl 路径")
    parser.add_argument("--overrides", default="", help="直接传入合并好的段落级读音覆写表 JSON")
    parser.add_argument("--width", type=int, default=0, help="每行最大方数（0 表示不折行）")
    parser.add_argument("--split-sections", action="store_true", help="按文档内小节拆分为独立 .brf 文件")
    args = parser.parse_args()

    t0 = time.time()
    with open(args.docs, "r", encoding="utf-8") as f:
        documents = json.load(f)["documents"]
    para_overrides = {}
    if args.overrides:
        para_overrides, _ = load_overrides_direct(args.overrides)
    elif args.tasks and args.decisions:
        para_overrides, _ = load_overrides_from_decisions(args.tasks, args.decisions)

    engine = BWordXEngine(engine_dir=args.engine_dir or None)
    report = render_documents(
        documents,
        engine,
        args.out_dir,
        para_overrides=para_overrides,
        width=args.width,
        split_sections=args.split_sections,
    )
    print(f"渲染与验收通过 ({time.time() - t0:.1f}s): {json.dumps(report, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
