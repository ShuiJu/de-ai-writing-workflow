import argparse
import json
import os
import pathlib
import re
import statistics
import sys
import time
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import humanize_pipeline as hp


EXTRA_FILLER_PATTERNS = [
    r"未必是[^，。！？\n]{2,20}，更可能是",
    r"不能只看[^，。！？\n]{2,16}",
    r"需要按[^，。！？\n]{2,12}理解",
    r"只回答各自测试里的问题",
    r"很好概括",
    r"并不表示单条连接",
    r"不表示单条连接",
    r"不能直接换算游戏帧率",
    r"不是[^，。！？\n]{1,18}[，,]?(?:而是|是)",
    r"换了一个量级",
    r"不能直接外推",
    r"解释了[^，。！？\n]{1,10}溢价",
    r"体现了[^，。！？\n]{1,10}倾向",
]


def detect_announcer_openers(text: str) -> list:
    """Detect paragraph-opening 'announcer' sentences: short standalone first sentence with no comma."""
    hits = []
    for para in re.split(r"\n\s*\n", text.strip()):
        para = para.strip()
        if not para or para.startswith("#") or para.startswith("-") or para.startswith("参考"):
            continue
        m = re.match(r"^([^。！？\n]+[。！？])", para)
        if not m:
            continue
        first_sent = m.group(1).strip()
        # Only a period/exclamation at the end, no internal comma/colon, and short (<= 24 chars),
        # with remaining body after it.
        rest = para[len(first_sent):].strip()
        if rest and len(first_sent) <= 24 and not re.search(r"[，,、：:]", first_sent):
            hits.append(first_sent)
    return hits


def enhanced_lint(text: str, original: str) -> dict:
    base = hp.lint_text(text, original)
    openers = detect_announcer_openers(text)
    extra_hits = []
    for pat in EXTRA_FILLER_PATTERNS:
        found = re.findall(pat, text)
        if found:
            extra_hits.append(f"{pat}×{len(found)}")
    base["announcer_openers_cnt"] = len(openers)
    base["announcer_openers"] = openers
    base["extra_filler_cnt"] = len(extra_hits)
    base["extra_fillers"] = extra_hits
    return base


POSITIVE_KIMI_GUIDE = """【通用非虚构写作正面原则（核心目标：一次成型、逻辑流畅、地道中文、零心智负担）】
1. 标题与小节直面核心问题，平实有力：用设问或直白判断点出文章真正要讨论的取舍（例如“……买的到底是 A 还是 B”），通篇（含主标题、小标题和正文）都用顺向陈述推进，彻底不用“不是 A，而是 B / 不是 A，是 B”这种先否定再反转的修辞套路。
2. 顺着读者的注意力定主语，用中文自然语序：上文正在追问什么对象（如溢价、差距、成本），下一句就把那个对象放句首做主语，用“来源于 / 取决于 / 主要花在”自然展开，绝不用“A 解释了 B / A 体现了 B / A 指向了 B”这种英文无灵主语翻译腔。
3. 段落第一句直接落在具体事实或判断上：每段开头直接给对比对象、核心数据或明确判断，不写没有逗号、纯预告下文的孤立报幕短句（如“回到价格。”、“有两点需要说明。”）。
4. 一件事从正面说透就停，绝不做反面同义反复：前半分句已经说清钱花在了哪或价值落在哪，就干脆收住，不再多补一句“不会转化为另一件事”做反面复述；每一分句都要带来新信息。
5. 用平实日常书面语讲透客观因果与取舍：过渡和动词用最朴素的表达（如“而对比……时，差距明显扩大”、“只要放弃……，同样的预算就能换来……”），主语完整、主从顺畅；谈优缺点直接说清核心吸引点和对应代价，不用“未必是 A，更可能是 B”式端水委婉语，也不居高临下地教读者“你应该先干嘛再干嘛”。
6. 用“陈述客观现实约束”替代“论文 Limitations / 警告式免责”：交代数据或容量边界时，直接客观说明实际运行中还会多出哪些开销或变量（例如“18.4 GB 只是静态权重，实际跑起来还要给上下文缓存、运行时和并发留出空间”），不写“不能直接外推到……”、“只能说明……都要用目标模型实测”这类学术免责或说教腔；也不科普 0 人会误解的常识。"""


def run_kimi_workflow(original_text: str, out_dir: pathlib.Path, genre: str = "非虚构分析文章",
                      style_anchor: str = "", single_pass: bool = True, reuse_dir: str = ""):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "00_original.txt").write_text(original_text, encoding="utf-8")
    orig_lint = enhanced_lint(original_text, original_text)
    print(
        f"[Original] chars={orig_lint['chars']} slop={orig_lint['slop_total_hits']} "
        f"openers={orig_lint['announcer_openers_cnt']} long(>35)={orig_lint['long_sents_gt35']}",
        flush=True,
    )

    # Stage 1 & 2: Reuse clean ledger/skeleton if provided, else extract fresh
    reuse_p = pathlib.Path(reuse_dir) if reuse_dir else None
    if reuse_p and (reuse_p / "01_fact_ledger.md").exists() and (reuse_p / "02_signal_skeleton.md").exists():
        fact_ledger = (reuse_p / "01_fact_ledger.md").read_text(encoding="utf-8")
        skeleton = (reuse_p / "02_signal_skeleton.md").read_text(encoding="utf-8")
        (out_dir / "01_fact_ledger.md").write_text(fact_ledger, encoding="utf-8")
        (out_dir / "02_signal_skeleton.md").write_text(skeleton, encoding="utf-8")
        print(f"[Stage 1 & 2] Reused clean ledger ({len(fact_ledger)} chars) & signal skeleton ({len(skeleton)} chars)", flush=True)
    else:
        print("[Stage 1] Extracting Hard Fact Ledger (DeepSeek official, temp=0.1)...", flush=True)
        s1 = hp.ds_official_low(
            "你是严谨的事实核查员。只抽取客观硬事实，不润色不评价。",
            "请把下面文章里的全部硬事实抽成编号清单，保留：\n"
            "1. 所有数字、百分比、金额、规格参数；\n"
            "2. 所有时间、日期、专有名词、产品型号与参考来源 URL；\n"
            "3. 核心结论、因果方向与关键前提（如厂商自测/直流功率/拆解估算）。\n\n"
            f"原文：\n{original_text}",
        )
        fact_ledger = s1["content"]
        (out_dir / "01_fact_ledger.md").write_text(fact_ledger, encoding="utf-8")
        print(f"  -> Done ({s1['elapsed_s']}s, {len(fact_ledger)} chars)", flush=True)

        print("[Stage 2] Building Signal-Only Skeleton (stripping obvious-fact padding)...", flush=True)
        s2 = hp.ds_official_low(
            "你是极度挑剔的资深非虚构编辑，专门把 AI 草稿脱壳成高信息密度的纯干货事实大纲，绝不把 AI 废话和法务免责词带进大纲。",
            "请把下面这篇 AI 味很重的文章彻底脱壳，整理成【纯干货要点大纲】。\n"
            "整理规则：\n"
            "1. 保留所有影响读者认知与判断的硬数据、时间、专有名词、核心机制、反直觉细节、关键测算与完整参考 URL；\n"
            "2. 直接删掉“0 人会误解的常识废话”（例如把规格字面定义再解释一遍、或者强调两个风马牛不相及的指标不能直接换算）；\n"
            "3. 直接删掉空洞的法务免责套话、端水句和“A 与 B 是两件事”这类正确的废话；数据前提只用 4~8 个字的括号标注即可（如“（厂商自测）”、“（估算）”、“（行业预测）”）。\n\n"
            f"原文：\n{original_text}",
        )
        skeleton = s2["content"]
        (out_dir / "02_signal_skeleton.md").write_text(skeleton, encoding="utf-8")
        print(f"  -> Done ({s2['elapsed_s']}s, {len(skeleton)} chars)", flush=True)

    # Stage 3: CodeBuddy Pure Kimi K3.1 Pro — Single-Pass Full Generation
    print("[Stage 3] Generating full article via CodeBuddy Pure Kimi K3.1 Pro...", flush=True)
    sys_p3 = (
        f"你是一位擅长撰写高质量{genre}的真人作者。你用平实、顺畅、主从清晰的自然汉语写作，"
        "讲透客观的因果与取舍，绝不用“不是 A，而是 B”式的反转套路，也不写段首报幕短句和说教口号。"
    )
    style_block = f"【语感参考范文】（只感受句长节奏与自然口吻，绝不照抄内容）：\n{style_anchor}\n\n" if style_anchor else ""
    target_min = max(400, int(len(original_text) * 0.72))
    target_max = max(600, int(len(original_text) * 0.95))
    user_p3 = (
        f"请根据下面的【纯干货要点大纲】，一次性写出一篇逻辑顺畅、读起来毫无心智负担的完整{genre}。\n\n"
        f"{POSITIVE_KIMI_GUIDE}\n\n"
        f"{style_block}"
        f"【硬性要求】：\n"
        f"- 完整保留大纲里的关键数据、专有名词、因果与文末完整参考链接，绝不篡改或捏造数字；\n"
        f"- 全文控制在约 {target_min}~{target_max} 字，紧凑有力，绝不注水；\n"
        f"- 直接输出完整正文（含标题与文末参考来源），不要输出前言或说明。\n\n"
        f"【纯干货要点大纲】：\n{skeleton}"
    )
    r3 = hp.codebuddy_pure_call("kimi-k3.1-pro", sys_p3, user_p3, effort="low")
    draft1 = r3["content"]
    (out_dir / "03_kimi_draft1.txt").write_text(draft1, encoding="utf-8")
    l1 = enhanced_lint(draft1, original_text)
    print(
        f"  -> Draft 1 ({r3['elapsed_s']}s): chars={l1['chars']} slop={l1['slop_total_hits']} "
        f"openers={l1['announcer_openers_cnt']} extra_fillers={l1['extra_filler_cnt']} "
        f"burst={l1['sent_std_burstiness']} 5gram={l1['ngram5_overlap_pct']}%",
        flush=True,
    )
    if l1["announcer_openers"]:
        print(f"     Openers caught: {l1['announcer_openers']}", flush=True)
    if l1["extra_fillers"]:
        print(f"     Extra fillers caught: {l1['extra_fillers']}", flush=True)

    if single_pass:
        final_draft = draft1
        l2 = l1
        r4 = {"elapsed_s": 0.0}
        (out_dir / "04_kimi_final.txt").write_text(final_draft, encoding="utf-8")
    else:
        print("[Stage 4] Red-Pen Editor Pass via CodeBuddy Pure Kimi K3.1 Pro...", flush=True)
        opener_feedback = (
            f"脚本检测出初稿中仍存在以下段首孤立报幕句，请务必直接删掉或与后句合并：{l1['announcer_openers']}"
            if l1["announcer_openers"]
            else "脚本未检出明显段首孤立报幕句，请继续人工排查隐性过渡废句。"
        )
        slop_feedback = (
            f"脚本检测出以下套话/委婉废话，请改写或删除：{l1['slop_matched'] + l1['extra_fillers']}"
            if (l1["slop_matched"] or l1["extra_fillers"])
            else "套话脚本零命中，请重点打磨节奏与干脆度。"
        )
        sys_p4 = (
            "你是极其严格、惜字如金的非虚构总编。你的工作是拿红笔把初稿里所有“删掉也不影响意思”的废句、"
            "段首孤立报幕句、常识科普句、段尾说教句和端水委婉语全部砍掉，让每一句话都有信息量且读起来丝滑。"
        )
        user_p4 = (
            "请对下面这篇初稿做一次【总编红笔精修】，输出最终定稿：\n"
            "1. 逐段检查第一句话：凡是去掉后对下文毫无影响的段首报幕短句（无逗号、只起“下面我要说/回到价格/这组结果很清楚”作用的句子），直接删除或揉进下一句；\n"
            "2. 砍掉所有“正确的废话”（0 人会误解的常识、段尾“选购时要注意……”之类的说教尾句）；\n"
            "3. 把“未必是 A，更可能是 B”与“不是 A，而是/是 B”这类表达，改成直白的顺向因果陈述；\n"
            "4. 绝对不得篡改或删除文中的核心数据、价格、跑分、成本测算与参考来源 URL；\n"
            "5. 直接输出精修后的完整终稿，不要输出修改说明。\n\n"
            f"【本地脚本体检提示】：\n- {opener_feedback}\n- {slop_feedback}\n\n"
            f"【待精修初稿】：\n{draft1}"
        )
        r4 = hp.codebuddy_pure_call("kimi-k3.1-pro", sys_p4, user_p4, effort="low")
        final_draft = r4["content"]
        (out_dir / "04_kimi_final.txt").write_text(final_draft, encoding="utf-8")
        l2 = enhanced_lint(final_draft, original_text)
        print(
            f"  -> Final ({r4['elapsed_s']}s): chars={l2['chars']} slop={l2['slop_total_hits']} "
            f"openers={l2['announcer_openers_cnt']} extra_fillers={l2['extra_filler_cnt']} "
            f"burst={l2['sent_std_burstiness']} 5gram={l2['ngram5_overlap_pct']}%",
            flush=True,
        )

    # Stage 5: Fact Fidelity Audit (focusing strictly on numbers, specs, causality, URLs)
    print("[Stage 5] Final Fact Fidelity Audit (DeepSeek official, temp=0.1)...", flush=True)
    s5 = hp.ds_official_low(
        "你是严格的硬事实核查员。只核对数字、型号、价格、性能数据、因果方向和来源链接是否准确无篡改（不要因为改了标题、删了废话或省略了栏目名而判错）。",
        "对照【硬事实账本】核查【最终定稿】：\n"
        "1. 第一行只输出：PASS（全部核心数据与因果准确） / WARN（有轻微遗漏但不影响事实） / FAIL（有数值错误、来源搞混或捏造事实）；\n"
        "2. 列出任何数值篡改、来源归属错误或关键数据遗漏（若无则写“全部核心数据、型号、成本测算与出处准确无误”）。\n\n"
        f"【硬事实账本】：\n{fact_ledger}\n\n【最终定稿】：\n{final_draft}",
    )
    audit_txt = s5["content"]
    (out_dir / "05_fact_audit.md").write_text(audit_txt, encoding="utf-8")
    verdict = audit_txt.splitlines()[0].strip() if audit_txt else "UNKNOWN"
    print(f"  -> Fact Audit: {verdict}", flush=True)

    summary = {
        "original": orig_lint,
        "draft1": {"elapsed_s": r3["elapsed_s"], "lint": l1},
        "final": {"elapsed_s": r4["elapsed_s"], "lint": l2, "fact_verdict": verdict, "audit": audit_txt},
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDone! Final draft: {out_dir / '04_kimi_final.txt'}", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Universal 5-Stage Non-Fiction De-AI Workflow (CodeBuddy Pure Kimi K3.1 Pro)")
    ap.add_argument("--input", required=True, help="Input AI draft file")
    ap.add_argument("--genre", default="非虚构分析文章", help="Target writing type (generic by default)")
    ap.add_argument("--style", default="", help="Optional path to your own human style anchor text")
    ap.add_argument("--two-pass", action="store_true", help="Enable optional Stage 4 red-pen second pass")
    ap.add_argument("--reuse-dir", default="", help="Optional prior run dir to reuse 01_fact_ledger.md & 02_signal_skeleton.md")
    ap.add_argument("--out", default="", help="Output directory")
    args = ap.parse_args()
    orig = pathlib.Path(args.input).read_text(encoding="utf-8-sig").strip()
    style = pathlib.Path(args.style).read_text(encoding="utf-8-sig").strip() if args.style else ""
    out_dir = pathlib.Path(args.out) if args.out else pathlib.Path(__file__).resolve().parent / "runs" / ("kimi_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    run_kimi_workflow(orig, out_dir, genre=args.genre, style_anchor=style, single_pass=(not args.two_pass), reuse_dir=args.reuse_dir)


if __name__ == "__main__":
    main()
