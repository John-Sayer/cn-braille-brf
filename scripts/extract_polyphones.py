# -*- coding: utf-8 -*-
"""阶段 1：扫描中文文本，提取非词组多音字并按语境去重打包为消歧批次。"""

import argparse
import glob
import json
import os
import re
import time
from collections import defaultdict

from bwordx_bridge import BWordXEngine

# 现代汉语常见多音字默认配置：char -> (default_py, other_pys, hint)
# 可通过 --poly-spec 传入自定义 JSON 覆盖或扩展
DEFAULT_POLY_SPEC = {
    "为": ("wei4", ["wei2"], "wei4=为了/因为/替(为大家/因为); wei2=作为/成为/认为/行为"),
    "地": ("di4", ["de5"], "di4=土地/地面/地方/地区(名词); de5=状语助词(慢慢地/认真地)"),
    "得": ("de2", ["de5", "dei3"], "de2=得到/获得/觉得/值得; de5=程度或可能补语(跑得快/看得见); dei3=必须(得早点出发)"),
    "着": ("zhe5", ["zhao2", "zhuo2", "zhao1"], "zhe5=动态助词(看着/拿着); zhao2=接触/入睡/燃起(睡着/着火/找着); zhuo2=穿着/着手/着落; zhao1=一着/高着"),
    "长": ("chang2", ["zhang3"], "chang2=长度/长短/长远/长期; zhang3=生长/长大/校长/班长/家长/增长"),
    "当": ("dang1", ["dang4"], "dang1=应当/当时/当前/面对; dang4=当作/恰当/当天/上当"),
    "还": ("hai2", ["huan2"], "hai2=还是/还有/仍然; huan2=归还/还书/偿还/交还"),
    "看": ("kan4", ["kan1"], "kan4=看见/观看/看法/查看; kan1=看守/看管/看门/看护"),
    "好": ("hao3", ["hao4"], "hao3=很好/友好/好处/良好; hao4=爱好/好奇/好学/好客"),
    "教": ("jiao4", ["jiao1"], "jiao4=教育/教师/教材/请教; jiao1=教书/教课/教唱歌"),
    "只": ("zhi3", ["zhi1"], "zhi3=只有/只是/只要/仅仅; zhi1=量词(一只/两只/船只)"),
    "处": ("chu4", ["chu3"], "chu4=到处/好处/处所/办事处; chu3=处理/相处/处于/处境"),
    "发": ("fa1", ["fa4"], "fa1=发现/出发/发送/发展; fa4=头发/理发/白发/毛发"),
    "倒": ("dao3", ["dao4"], "dao3=摔倒/倒塌/打倒/晕倒; dao4=倒水/倒车/反倒/倒退/颠倒"),
    "恶": ("e4", ["wu4", "e3"], "e4=恶劣/凶恶/恶果/恶性; wu4=厌恶/可恶/好逸恶劳; e3=恶心"),
    "分": ("fen1", ["fen4"], "fen1=分开/分配/分析/十分; fen4=成分/水分/本分/过分/名分"),
    "尽": ("jin4", ["jin3"], "jin4=尽力/尽头/全部/无尽; jin3=尽管/尽量/尽快/尽早"),
    "更": ("geng4", ["geng1"], "geng4=更加/更好/更是; geng1=更改/更换/更新/更正"),
    "降": ("jiang4", ["xiang2"], "jiang4=降低/降温/下降/降雨; xiang2=投降/归降"),
    "藏": ("cang2", ["zang4"], "cang2=隐藏/收藏/躲藏/储藏; zang4=宝藏/矿藏/藏族/西藏"),
    "结": ("jie2", ["jie1"], "jie2=结构/结束/结果(结局)/总结; jie1=结实/开花结果/结出果实"),
    "假": ("jia3", ["jia4"], "jia3=假设/假如/真假/虚假; jia4=假期/请假/放假/休假"),
    "称": ("cheng1", ["chen4"], "cheng1=称呼/名称/称赞/称重; chen4=对称/称职/称心/相称"),
    "差": ("cha4", ["cha1", "chai1", "ci1"], "cha4=差不多/相差/差一点; cha1=差别/差距/时差/差错; chai1=出差/差事/邮差; ci1=参差"),
    "转": ("zhuan3", ["zhuan4"], "zhuan3=转身/转变/转发/转移; zhuan4=旋转/转动/转圈/打转"),
    "数": ("shu4", ["shu3", "shuo4"], "shu4=数字/数量/数学/数据; shu3=数数/数不清/计算/数落; shuo4=数见不鲜"),
    "舍": ("she3", ["she4"], "she3=舍得/舍弃/取舍/四舍五入; she4=宿舍/校舍/旅舍/退避三舍"),
    "重": ("zhong4", ["chong2"], "zhong4=重要/重量/沉重/严重; chong2=重复/重新/重叠/重来"),
    "落": ("luo4", ["la4"], "luo4=落下/降落/落后/坐落; la4=丢三落四/落下东西"),
    "难": ("nan2", ["nan4"], "nan2=困难/难题/难以/为难; nan4=灾难/遇难/难民/责难"),
    "干": ("gan1", ["gan4"], "gan1=干燥/干净/饼干/干扰; gan4=干活/树干/骨干/能干"),
    "量": ("liang4", ["liang2"], "liang4=数量/容量/力量/尽量/度量; liang2=测量/丈量/量体温/量一量"),
    "号": ("hao4", ["hao2"], "hao4=号码/信号/口号/型号/记号; hao2=怒号/北风怒号/号啕"),
    "少": ("shao3", ["shao4"], "shao3=多少/减少/稀少/至少; shao4=少年/青少年/少女/年少"),
    "强": ("qiang2", ["qiang3", "jiang4"], "qiang2=强大/强调/强烈/加强; qiang3=勉强/强迫/强求/强词夺理; jiang4=倔强"),
    "散": ("san4", ["san3"], "san4=分散/散步/解散/扩散; san3=松散/零散/散文/散漫"),
    "参": ("can1", ["shen1", "cen1"], "can1=参加/参考/参观/参数; shen1=人参/海参; cen1=参差"),
    "背": ("bei4", ["bei1"], "bei4=背后/背景/背诵/违背; bei1=背书包/背负/背着"),
    "种": ("zhong3", ["zhong4"], "zhong3=种类/品种/物种/种子; zhong4=种植/种树/种花/种菜"),
    "几": ("ji3", ["ji1"], "ji3=几个/几次/几何/几十; ji1=几乎/茶几/窗明几净"),
    "露": ("lu4", ["lou4"], "lu4=露水/显露/暴露/透露; lou4=露面/露馅/露马脚"),
    "乐": ("le4", ["yue4"], "le4=快乐/乐观/乐趣/乐意; yue4=乐器/乐队/乐曲/乐谱/管弦乐"),
    "塞": ("sai1", ["se4", "sai4"], "sai1=塞满/瓶塞/堵塞/塞住; se4=阻塞/闭塞/敷衍塞责; sai4=边塞/要塞"),
    "盛": ("sheng4", ["cheng2"], "sheng4=盛大/茂盛/旺盛/盛开; cheng2=盛饭/盛汤/盛水/盛满"),
    "供": ("gong1", ["gong4"], "gong1=供应/提供/供给/供暖; gong4=口供/招供/翻供"),
    "省": ("sheng3", ["xing3"], "sheng3=省份/省会/节省/省略; xing3=反省/省悟/自省/不省人事"),
    "朝": ("chao2", ["zhao1"], "chao2=朝向/朝代/朝南/朝着; zhao1=朝阳/朝霞/朝夕/今朝"),
    "吐": ("tu3", ["tu4"], "tu3=吐露/谈吐/吐气/吞吐; tu4=呕吐/上吐下泻"),
    "铺": ("pu1", ["pu4"], "pu1=铺路/铺设/铺开/平铺; pu4=店铺/商铺/床铺/卧铺"),
    "宁": ("ning2", ["ning4"], "ning2=安宁/宁静/平安; ning4=宁可/宁愿/宁肯"),
    "没": ("mei2", ["mo4"], "mei2=没有/没事/没关系; mo4=淹没/沉没/出没/没收/埋没"),
    "奇": ("qi2", ["ji1"], "qi2=奇怪/好奇/奇迹/稀奇; ji1=奇数"),
    "埋": ("mai2", ["man2"], "mai2=埋藏/掩埋/埋头/埋伏; man2=埋怨"),
    "相": ("xiang1", ["xiang4"], "xiang1=相同/相信/互相/相关; xiang4=相片/照相/真相/相貌"),
    "空": ("kong1", ["kong4"], "kong1=空气/天空/空间/空白; kong4=空闲/空缺/空隙/腾空/有空"),
    "觉": ("jue2", ["jiao4"], "jue2=觉得/感觉/发觉/视觉; jiao4=睡觉/午觉/一觉"),
    "切": ("qie4", ["qie1"], "qie4=一切/密切/切实/确切; qie1=切菜/切开/切换/切割"),
    "弹": ("tan2", ["dan4"], "tan2=弹性/弹跳/弹钢琴/反弹; dan4=子弹/炮弹/导弹/弹弓"),
    "挑": ("tiao1", ["tiao3"], "tiao1=挑选/挑剔/挑水/挑担; tiao3=挑战/挑拨/挑明/挑动"),
    "担": ("dan1", ["dan4"], "dan1=担心/承担/担当/分担; dan4=担子/扁担/一担"),
    "系": ("xi4", ["ji4"], "xi4=系统/关系/联系/系列; ji4=系鞋带/系扣子/系上"),
    "度": ("du4", ["duo2"], "du4=温度/速度/程度/制度/角度; duo2=揣度/测度/忖度/审时度势"),
    "折": ("zhe2", ["she2", "zhe1"], "zhe2=折叠/打折/挫折/转折/折断; she2=腿折了/折本/枝条折了; zhe1=折腾/翻转"),
    "调": ("tiao2", ["diao4"], "tiao2=调整/调节/调和/协调; diao4=调查/调动/声调/语调/曲调"),
    "禁": ("jin4", ["jin1"], "jin4=禁止/禁令/严禁/禁用; jin1=不禁/禁不住/情不自禁/禁得起"),
    "卷": ("juan4", ["juan3"], "juan4=试卷/书卷/案卷/问卷; juan3=卷起/卷入/席卷/卷尺"),
    "乘": ("cheng2", ["sheng4"], "cheng2=乘坐/乘车/乘法/乘机; sheng4=古代车辆量词(千乘)"),
    "载": ("zai4", ["zai3"], "zai4=下载/加载/装载/承载/载体; zai3=记载/刊载/登载/三年五载"),
    "应": ("ying1", ["ying4"], "ying1=应该/应当/应有; ying4=应用/回应/响应/适应/应付/对应"),
    "兴": ("xing1", ["xing4"], "xing1=兴奋/兴起/新兴/振兴; xing4=兴趣/高兴/兴致/扫兴"),
    "薄": ("bo2", ["bao2"], "bo2=单薄/微薄/薄弱/刻薄; bao2=薄片/薄板/薄雾/皮薄"),
    "率": ("lv4", ["shuai4"], "lv4=效率/频率/概率/比率; shuai4=率领/直率/坦率/草率"),
    "撒": ("sa1", ["sa3"], "sa1=撒手/撒谎/撒娇; sa3=洒落/撒落/撒开/播撒"),
}

DEFAULT_SECTION_RE = re.compile(r"^(?:#{1,3}\s+(.+)|第[零一二三四五六七八九十百千万0-9]+[章节回篇].*)$")


def apply_rules(text, rules):
    for old, new in rules:
        if old in text:
            text = text.replace(old, new)
    return text


def parse_plain_file(fp, section_re):
    """解析单个 .txt 或 .md 文件为标准文档结构。"""
    title = os.path.splitext(os.path.basename(fp))[0]
    with open(fp, "r", encoding="utf-8", errors="replace") as f:
        raw = f.read()
    sections = []
    cur_title = ""
    cur_paras = []

    def flush():
        if cur_paras:
            sections.append({
                "title": cur_title,
                "paragraphs": list(cur_paras),
            })

    for raw_ln in raw.splitlines():
        s = raw_ln.strip()
        if not s:
            continue
        m = section_re.match(s)
        if m:
            flush()
            cur_title = (m.group(1) if m.lastindex and m.group(1) else s).strip()
            cur_paras = []
        else:
            cur_paras.append(s)
    flush()
    if not sections:
        return None
    return {"id": title, "title": title, "sections": sections}


def load_input_documents(input_path, section_re):
    """加载 .json、单文件 .txt/.md 或目录为统一文档列表。"""
    if os.path.isfile(input_path) and input_path.lower().endswith(".json"):
        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data["documents"] if isinstance(data, dict) and "documents" in data else data

    files = []
    if os.path.isfile(input_path):
        files = [input_path]
    elif os.path.isdir(input_path):
        for ext in ("*.txt", "*.md"):
            files.extend(glob.glob(os.path.join(input_path, ext)))
        files = sorted(set(files))
    else:
        raise FileNotFoundError(f"输入路径不存在: {input_path}")

    docs = []
    for fp in files:
        doc = parse_plain_file(fp, section_re)
        if doc:
            docs.append(doc)
    return docs


def extract_tasks(docs, engine, poly_spec=None, pre_split_rules=None, chunk_size=320, pack_limit=260):
    """用本地引擎初扫全文，输出归一化文档与去重多音字消歧批次。"""
    spec = poly_spec or DEFAULT_POLY_SPEC
    pre_split_rules = pre_split_rules or []
    ctx_map = defaultdict(dict)
    normalized_docs = []
    total_paras = 0
    total_occ = 0

    for d_idx, doc in enumerate(docs, 1):
        doc_id = doc.get("id") or f"doc_{d_idx:02d}"
        doc_title = doc.get("title") or doc_id
        doc_out = {"id": doc_id, "title": doc_title, "sections": []}

        for s_idx, sec in enumerate(doc.get("sections", []), 1):
            sec_title = sec.get("title", "")
            sec_out = {"title": sec_title, "items": []}

            for p_idx, para in enumerate(sec.get("paragraphs", []), 1):
                if isinstance(para, dict):
                    rid = para.get("id") or f"{doc_id}:{s_idx}:{p_idx}"
                    raw_txt = para["text"].strip()
                else:
                    rid = f"{doc_id}:{s_idx}:{p_idx}"
                    raw_txt = str(para).strip()
                if not raw_txt:
                    continue

                total_paras += 1
                seg_txt = apply_rules(raw_txt, pre_split_rules)
                sec_out["items"].append({
                    "id": rid,
                    "raw": raw_txt,
                    "seg": seg_txt,
                })

                res = engine.translate(seg_txt)
                for p in res.get("pieces", []):
                    for sy in p.get("syllables", []):
                        hz = sy["hanzi"]
                        if hz not in spec or sy["source"] == "phrase":
                            continue
                        pos = sy["pos"]
                        total_occ += 1
                        l3 = seg_txt[max(0, pos - 3):pos]
                        r3 = seg_txt[pos + 1:pos + 4]
                        ctx7 = f"{l3}[{hz}]{r3}"
                        if ctx7 not in ctx_map[hz]:
                            l6 = seg_txt[max(0, pos - 6):pos]
                            r6 = seg_txt[pos + 1:pos + 7]
                            ctx_map[hz][ctx7] = {
                                "sample": f"{l6}[{hz}]{r6}",
                                "refs": [[rid, pos]],
                            }
                        else:
                            ctx_map[hz][ctx7]["refs"].append([rid, pos])

            if sec_out["items"]:
                doc_out["sections"].append(sec_out)
        if doc_out["sections"]:
            normalized_docs.append(doc_out)

    tasks = []
    task_seq = 0
    ordered_chars = sorted(ctx_map.keys(), key=lambda c: -len(ctx_map[c]))
    big_chars = [c for c in ordered_chars if len(ctx_map[c]) >= 100]
    small_chars = [c for c in ordered_chars if len(ctx_map[c]) < 100]

    for hz in big_chars:
        default_py, other_pys, hint = spec[hz]
        items_list = list(ctx_map[hz].items())
        for start in range(0, len(items_list), chunk_size):
            sub = items_list[start:start + chunk_size]
            task_seq += 1
            sec_items = [
                {"id": i, "ctx7": ctx7, "sample": info["sample"], "refs": info["refs"]}
                for i, (ctx7, info) in enumerate(sub, 1)
            ]
            tasks.append({
                "task_id": f"T{task_seq:02d}_{hz}_{start // chunk_size + 1}",
                "kind": "single",
                "total_items": len(sec_items),
                "sections": [{
                    "char": hz,
                    "default_py": default_py,
                    "other_pys": other_pys,
                    "hint": hint,
                    "items": sec_items,
                }],
            })

    cur_secs = []
    cur_count = 0
    for hz in small_chars:
        default_py, other_pys, hint = spec[hz]
        items_list = list(ctx_map[hz].items())
        if cur_secs and (cur_count + len(items_list) > pack_limit or len(cur_secs) >= 10):
            task_seq += 1
            tag = "".join(s["char"] for s in cur_secs[:4])
            tasks.append({
                "task_id": f"T{task_seq:02d}_MIX_{tag}",
                "kind": "multi",
                "total_items": cur_count,
                "sections": cur_secs,
            })
            cur_secs = []
            cur_count = 0
        sec_items = [
            {"id": i, "ctx7": ctx7, "sample": info["sample"], "refs": info["refs"]}
            for i, (ctx7, info) in enumerate(items_list, 1)
        ]
        cur_secs.append({
            "char": hz,
            "default_py": default_py,
            "other_pys": other_pys,
            "hint": hint,
            "items": sec_items,
        })
        cur_count += len(sec_items)
    if cur_secs:
        task_seq += 1
        tag = "".join(s["char"] for s in cur_secs[:4])
        tasks.append({
            "task_id": f"T{task_seq:02d}_MIX_{tag}",
            "kind": "multi",
            "total_items": cur_count,
            "sections": cur_secs,
        })

    stats = {
        "documents": len(normalized_docs),
        "paragraphs": total_paras,
        "occurrences": total_occ,
        "unique_ctx": sum(t["total_items"] for t in tasks),
        "turns": len(tasks),
    }
    return normalized_docs, tasks, stats


def main():
    parser = argparse.ArgumentParser(description="提取中文文本的多音字去重消歧批次")
    parser.add_argument("--input", required=True, help="输入文件 (.txt/.md/.json) 或目录")
    parser.add_argument("--work-dir", required=True, help="中间文件输出目录")
    parser.add_argument("--engine-dir", default="", help="本地引擎根目录（也可通过 BWORDX_DIR 指定）")
    parser.add_argument("--poly-spec", default="", help="可选自定义多音字词表 JSON")
    parser.add_argument("--pre-split", default="", help="可选预分词替换规则 JSON（[[old, new], ...]）")
    parser.add_argument("--section-regex", default="", help="可选自定义章节标题正则")
    parser.add_argument("--chunk-size", type=int, default=320, help="单字批次上限")
    parser.add_argument("--pack-limit", type=int, default=260, help="小字合并批次上限")
    args = parser.parse_args()

    t0 = time.time()
    os.makedirs(args.work_dir, exist_ok=True)
    section_re = re.compile(args.section_regex) if args.section_regex else DEFAULT_SECTION_RE
    pre_split_rules = []
    if args.pre_split:
        with open(args.pre_split, "r", encoding="utf-8") as f:
            pre_split_rules = json.load(f)
    poly_spec = None
    if args.poly_spec:
        with open(args.poly_spec, "r", encoding="utf-8") as f:
            raw_spec = json.load(f)
        poly_spec = {k: tuple(v) for k, v in raw_spec.items()}

    engine = BWordXEngine(engine_dir=args.engine_dir or None)
    docs = load_input_documents(args.input, section_re)
    normalized_docs, tasks, stats = extract_tasks(
        docs,
        engine,
        poly_spec=poly_spec,
        pre_split_rules=pre_split_rules,
        chunk_size=args.chunk_size,
        pack_limit=args.pack_limit,
    )

    docs_path = os.path.join(args.work_dir, "documents.json")
    tasks_path = os.path.join(args.work_dir, "poly_tasks.json")
    with open(docs_path, "w", encoding="utf-8") as f:
        json.dump({"documents": normalized_docs}, f, ensure_ascii=False)
    with open(tasks_path, "w", encoding="utf-8") as f:
        json.dump({"tasks": tasks}, f, ensure_ascii=False)

    print(
        f"提取完成 ({time.time() - t0:.1f}s): "
        f"documents={stats['documents']}, paragraphs={stats['paragraphs']}, "
        f"occurrences={stats['occurrences']} -> unique_ctx={stats['unique_ctx']}, turns={stats['turns']}"
    )
    print(f"  文档缓存: {docs_path}")
    print(f"  任务文件: {tasks_path}")


if __name__ == "__main__":
    main()
