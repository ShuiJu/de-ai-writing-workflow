import argparse
import json
import pathlib
import sys
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import humanize_pipeline as hp
import kimi_humanizer as kh


VIDEO_SCRIPT_EXTRA_GUIDE = """【口播视频稿附加正面原则（自然口语、直接开讲、适合直接录音）】
7. 像面对面给懂行的朋友讲实测那样说话：开场第一句直接抛出反直觉现象或核心问题，不寒暄、不喊口号（不用“哈喽大家好”、“欢迎来到本期视频”、“废话不多说”、“点个三连”、“接下来让我们看看”）。
8. 句子短而顺口，念出来不卡壳：把长定语拆成自然停顿的短句，复杂数字用口语好听懂的对比方式报出来（例如“五百四十赫兹下，每帧只有一点八五毫秒”或直接用清晰阿拉伯数字方便字幕对照），每段控制在适合一口气讲清一个意思的长度。
9. 画面提示极简实用：仅在需要切数据图、帧时间曲线或实机对比画面时，用单行 `[画面：……]` 标出展示内容，不写冗长的运镜描写或情绪音效指示。
10. 段落与小节之间靠“观众此刻心里冒出的下一个问题”自然衔接：上一句说完反直觉结果，下一句顺着问“为什么平均帧率没超上限，还是有一半以上的帧撞了顶？”，彻底不用“接下来我们看第二点”、“总而言之”这类报幕词。"""


def load_source_bundle(paths: list[str], max_chars_per_file: int = 12000) -> str:
    chunks = []
    for raw in paths:
        p = pathlib.Path(raw)
        if not p.exists():
            print(f"[Warn] Source not found: {p}", flush=True)
            continue
        if p.is_dir():
            files = sorted(
                [f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in {".md", ".txt", ".csv"}]
            )
            for f in files:
                txt = f.read_text(encoding="utf-8-sig", errors="replace").strip()
                if len(txt) > max_chars_per_file:
                    txt = txt[:max_chars_per_file] + "\n...[truncated]..."
                chunks.append(f"=== FILE: {f} ===\n{txt}")
        else:
            txt = p.read_text(encoding="utf-8-sig", errors="replace").strip()
            if len(txt) > max_chars_per_file:
                txt = txt[:max_chars_per_file] + "\n...[truncated]..."
            chunks.append(f"=== FILE: {p} ===\n{txt}")
    return "\n\n".join(chunks)


def helper_call(helper_model: str, system_prompt: str, user_prompt: str) -> dict:
    if helper_model == "ds-official":
        return hp.ds_official_low(system_prompt, user_prompt)
    return hp.codebuddy_pure_call(helper_model, system_prompt, user_prompt, effort="low")


def run_stage0(
    source_bundle: str,
    thesis: str,
    out_dir: pathlib.Path,
    fmt: str = "video_script",
    structure: str = "linear",
    target_chars: str = "2200~3000",
    reuse_dir: str = "",
    helper_model: str = "deepseek-v4.1-flash",
    writer_model: str = "kimi-k3.1-pro",
    writer_effort: str = "low",
):
    out_dir.mkdir(parents=True, exist_ok=True)
    reuse_p = pathlib.Path(reuse_dir) if reuse_dir else None

    # Stage 0A: Evidence Harvester (no prose, pure structured facts + boundary tags)
    if reuse_p and (reuse_p / "00a_evidence_pack.md").exists():
        evidence_pack = (reuse_p / "00a_evidence_pack.md").read_text(encoding="utf-8")
        (out_dir / "00a_evidence_pack.md").write_text(evidence_pack, encoding="utf-8")
        print(f"[Stage 0A] Reused evidence pack ({len(evidence_pack)} chars)", flush=True)
    else:
        print(f"[Stage 0A] Harvesting thesis-relevant Evidence Pack ({helper_model})...", flush=True)
        s0a = helper_call(
            helper_model,
            "你是严谨的实证研究助理。只做信息筛选与结构化整理，绝不写润色段落，绝不把免责声明写成说教。",
            f"【作者核心论点】：\n{thesis}\n\n"
            "请阅读下面原始项目材料，输出两段清晰分隔的内容：\n"
            "第一部分：`## 00a 核心证据包`\n"
            "- 只保留与核心论点**直接相关**的硬数据、实测表格、物理/软件机制与实验条件；\n"
            "- 每组数据必须标明来源文件名与关键前提（如硬件、刷新率、同步模式、样本数——务必区分“每档多少发”和“总计多少发”以及单档占比与全轮总分母）；\n"
            "- 若不同轮次测试之间存在多个变量同时变化（如画质和 Reflex 同时变了），用一句简短标签注明【不可直接做单变量对比】；\n"
            "- 把“短间隔不等同于物理面板撕裂”这类口径说明压成 10 字以内的括号备注，绝不展开写学术免责。\n\n"
            "第二部分：`## 00b 主动舍弃的无关支线`\n"
            "- 用简短列表写出被主动排除的无关材料（如构建步骤、GUI 快捷键、不相关的测试模块），防止后续写作跑题。\n\n"
            f"【原始材料】：\n{source_bundle}",
        )
        raw_0a = s0a["content"]
        if "## 00b" in raw_0a:
            ev_part, noise_part = raw_0a.split("## 00b", 1)
            evidence_pack = ev_part.strip()
            discarded = "## 00b" + noise_part
        else:
            evidence_pack = raw_0a.strip()
            discarded = ""
        (out_dir / "00a_evidence_pack.md").write_text(evidence_pack, encoding="utf-8")
        (out_dir / "00b_discarded_noise.md").write_text(discarded, encoding="utf-8")
        print(f"  -> Done ({s0a['elapsed_s']}s, evidence={len(evidence_pack)} chars)", flush=True)

    # Stage 0B: Thesis Spine / Narrative Blueprint (skeleton only, ~600-900 chars)
    if reuse_p and (reuse_p / "00c_thesis_spine.md").exists():
        spine = (reuse_p / "00c_thesis_spine.md").read_text(encoding="utf-8")
        (out_dir / "00c_thesis_spine.md").write_text(spine, encoding="utf-8")
        print(f"[Stage 0B] Reused thesis spine ({len(spine)} chars)", flush=True)
    else:
        print(f"[Stage 0B] Building Thesis Spine ({helper_model})...", flush=True)
        arch_desc = (
            "线性因果链（从反直觉现象出发 → 追问底层机制 → 用实测数据逐步展开 → 落地到现实取舍与适用边界）"
            if structure == "linear"
            else "中心开花（从核心问题出发，分出 3~4 个独立切面各自说透，最后自然拼成完整结论）"
        )
        fmt_label = "口播视频稿" if fmt == "video_script" else "非虚构分析文章"
        s0b = helper_call(
            helper_model,
            "你是精通叙事结构的资深非虚构编辑。只排骨架，不写修饰语，不做标题党反转。",
            f"请根据【核心论点】和【核心证据包】，为一篇{fmt_label}设计极简的【论证主线骨架】。\n"
            f"结构模式：{arch_desc}\n"
            "输出要求：\n"
            "1. 先给 1 个平实直白、直面核心取舍的工作标题（绝不用“不是…而是…”反转句式）；\n"
            "2. 规划 4~6 个推进环节，每个环节严格只写 3 行：\n"
            "   - **本节核心判断**：一句话说清这一节只证明哪一件事；\n"
            "   - **硬数据支撑**：挑出最关键的 2~4 个数字（带口径，绝不堆砌整张表）；\n"
            "   - **自然引出下一节**：观众听完这里自然会产生什么疑问（末节写收束落点，不写鸡汤升华）；\n"
            "3. 全文骨架控制在 600~950 字，干净利落。\n\n"
            f"【核心论点】：\n{thesis}\n\n"
            f"【核心证据包】：\n{evidence_pack}",
        )
        spine = s0b["content"]
        (out_dir / "00c_thesis_spine.md").write_text(spine, encoding="utf-8")
        print(f"  -> Done ({s0b['elapsed_s']}s, spine={len(spine)} chars)", flush=True)

    # Stage 0C: Zero-Injection Native First Draft (CodeBuddy Pure)
    print(f"[Stage 0C] Generating Native Low-AI-Smell Draft via CodeBuddy Pure {writer_model} (effort={writer_effort})...", flush=True)
    is_video = fmt == "video_script"
    fmt_name = "口播视频稿" if is_video else "非虚构分析文章"
    guide = kh.POSITIVE_KIMI_GUIDE + ("\n\n" + VIDEO_SCRIPT_EXTRA_GUIDE if is_video else "")
    sys_0c = (
        f"你是一位擅长做硬核实测内容、说话干净利落的真人作者，现在要写一篇{fmt_name}。"
        "你用平实、顺畅、主从清晰的自然汉语表达，直接讲透机制、数据和取舍，"
        "绝不用“不是 A，而是 B”式的反转套路，不写孤立的段首报幕短句，不写学术免责声明，也不用任何网红口播套话。"
    )
    user_0c = (
        f"请严格按下面的【论证主线骨架】，参考【核心证据包】中的准确数值与口径，一次性写出一篇原生自然、读/念起来零心智负担的完整{fmt_name}。\n\n"
        f"{guide}\n\n"
        "【硬性要求】：\n"
        f"- 字数控制在约 {target_chars} 字，信息密度高、不注水；\n"
        "- 所有引用到的数字、刷新率、限帧档位和实验条件必须与证据包严格一致，不得把不同测试轮次的变量混为一谈，也不要把“每档样本数”和“全轮总样本数”说混；\n"
        "- 每段开头第一句直接落进具体现象、问题或数据，绝不写无逗号的短报幕句；\n"
        "- 直接输出完整正文（含标题），不要输出任何前言、后记或修改说明。\n\n"
        f"【论证主线骨架】：\n{spine}\n\n"
        f"【核心证据包】：\n{evidence_pack}"
    )
    r0c = hp.codebuddy_pure_call(writer_model, sys_0c, user_0c, effort=writer_effort)
    draft = r0c["content"]
    (out_dir / "00d_native_draft.txt").write_text(draft, encoding="utf-8")
    lint = kh.enhanced_lint(draft, evidence_pack)
    print(
        f"  -> Draft ({r0c['elapsed_s']}s): chars={lint['chars']} slop={lint['slop_total_hits']} "
        f"openers={lint['announcer_openers_cnt']} extra_fillers={lint['extra_filler_cnt']} "
        f"burst={lint['sent_std_burstiness']}",
        flush=True,
    )
    if lint["announcer_openers"]:
        print(f"     Openers caught: {lint['announcer_openers']}", flush=True)
    if lint["extra_fillers"]:
        print(f"     Extra fillers caught: {lint['extra_fillers']}", flush=True)

    # Stage 0D: Cross-Experiment Fact & Boundary Audit
    print(f"[Stage 0D] Auditing Draft against Evidence Pack ({helper_model})...", flush=True)
    s0d = helper_call(
        helper_model,
        "你是严格的实测数据核查员。只核对数字、单位、档位对应关系、以及是否错误混用了不同测试轮次的变量（不要因为口语化或省略次要细节而判错）。",
        "对照【核心证据包】核查【原生初稿】：\n"
        "1. 第一行只输出：PASS（所有引用的数字、口径和因果准确无误） / WARN（有轻微表述不清但不算硬伤） / FAIL（有数字错误、档位张冠李戴或把不同变量轮次混为一谈）；\n"
        "2. 逐条列出发现的问题（若无则写“所有引用的实测数值、实验条件与口径边界均准确无误”）。\n\n"
        f"【核心证据包】：\n{evidence_pack}\n\n【原生初稿】：\n{draft}",
    )
    audit_txt = s0d["content"]
    (out_dir / "00e_fact_audit.md").write_text(audit_txt, encoding="utf-8")
    verdict = audit_txt.splitlines()[0].strip() if audit_txt else "UNKNOWN"
    print(f"  -> Fact Audit: {verdict}", flush=True)

    summary = {
        "thesis": thesis,
        "format": fmt,
        "structure": structure,
        "helper_model": helper_model,
        "writer_model": writer_model,
        "writer_effort": writer_effort,
        "draft_elapsed_s": r0c["elapsed_s"],
        "lint": lint,
        "fact_verdict": verdict,
        "audit": audit_txt,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDone! Native draft: {out_dir / '00d_native_draft.txt'}", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Stage 0: Native Low-AI-Smell First Draft Workflow")
    ap.add_argument("--sources", nargs="+", required=True, help="Source files or directories")
    ap.add_argument("--thesis", required=True, help="Author's core thesis in one sentence")
    ap.add_argument("--format", choices=["video_script", "article"], default="video_script")
    ap.add_argument("--structure", choices=["linear", "hub"], default="linear")
    ap.add_argument("--target-chars", default="2200~3000")
    ap.add_argument("--helper-model", default="deepseek-v4.1-flash", help="Model for Stage 0A/0B/0D (CodeBuddy model or 'ds-official')")
    ap.add_argument("--writer-model", default="kimi-k3.1-pro", help="CodeBuddy model for Stage 0C writing")
    ap.add_argument("--writer-effort", default="low", help="CodeBuddy effort for Stage 0C writing")
    ap.add_argument("--reuse-dir", default="")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    bundle = load_source_bundle(args.sources)
    out_dir = (
        pathlib.Path(args.out)
        if args.out
        else pathlib.Path(__file__).resolve().parent / "runs" / ("stage0_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    )
    run_stage0(
        source_bundle=bundle,
        thesis=args.thesis,
        out_dir=out_dir,
        fmt=args.format,
        structure=args.structure,
        target_chars=args.target_chars,
        reuse_dir=args.reuse_dir,
        helper_model=args.helper_model,
        writer_model=args.writer_model,
        writer_effort=args.writer_effort,
    )


if __name__ == "__main__":
    main()
