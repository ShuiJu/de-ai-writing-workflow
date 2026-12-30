import json, os, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import humanize_pipeline as hp
import kimi_humanizer as kh

reuse = ROOT / "runs" / "kimi_sigma2_v3"
orig = (reuse / "00_original.txt").read_text(encoding="utf-8-sig").strip()
fact_ledger = (reuse / "01_fact_ledger.md").read_text(encoding="utf-8")
skeleton = (reuse / "02_signal_skeleton.md").read_text(encoding="utf-8")
out_dir = ROOT / "runs" / "or_hydrogen_medium_v4"
out_dir.mkdir(parents=True, exist_ok=True)

target_min = max(400, int(len(orig) * 0.72))
target_max = max(600, int(len(orig) * 0.95))
user_prompt = (
    "请根据下面的【纯干货要点大纲】，一次性写出一篇逻辑顺畅、读起来毫无心智负担的完整非虚构分析文章。\n\n"
    + kh.POSITIVE_KIMI_GUIDE + "\n\n"
    + "【硬性要求】：\n"
    + "- 完整保留大纲里的关键数据、专有名词、因果与文末完整参考链接，绝不篡改或捏造数字；\n"
    + f"- 全文控制在约 {target_min}~{target_max} 字，紧凑有力，绝不注水；\n"
    + "- 直接输出完整正文（含标题与文末参考来源），不要输出前言或说明。\n\n"
    + "【纯干货要点大纲】：\n" + skeleton
)

print("Calling OpenRouter google/gemini-4-hydrogen (medium, NO system prompt)...", flush=True)
res = hp.http_chat(
    "https://openrouter.ai/api/v1/chat/completions",
    os.environ["OPENROUTER_API_KEY"],
    "google/gemini-4-hydrogen",
    [{"role": "user", "content": user_prompt}],
    temperature=0.9,
    top_p=0.95,
    max_tokens=16384,
    proxy_url=os.environ.get("OPENROUTER_PROXY") or os.environ.get("HTTPS_PROXY") or None,
    extra_body={"reasoning": {"effort": "medium"}},
)
draft = res["content"]
(out_dir / "04_hydrogen_final.txt").write_text(draft, encoding="utf-8")
lint = kh.enhanced_lint(draft, orig)
print(
    f"Done ({res['elapsed_s']}s): chars={lint['chars']} slop={lint['slop_total_hits']} "
    f"openers={lint['announcer_openers_cnt']} extra_fillers={lint['extra_filler_cnt']} "
    f"burst={lint['sent_std_burstiness']} 5gram={lint['ngram5_overlap_pct']}%",
    flush=True,
)
if lint["announcer_openers"]:
    print("Openers:", lint["announcer_openers"], flush=True)
if lint["slop_matched"] or lint["extra_fillers"]:
    print("Slop/Extra:", lint["slop_matched"], lint["extra_fillers"], flush=True)
print("Usage:", json.dumps(res["usage"], ensure_ascii=False), flush=True)

audit = hp.ds_official_low(
    "你是严格的硬事实核查员。只核对数字、型号、价格、性能数据、因果方向和来源链接是否准确无篡改（不要因为改了标题、删了废话或省略了栏目名而判错）。",
    "对照【硬事实账本】核查【最终定稿】：\n"
    "1. 第一行只输出：PASS / WARN / FAIL；\n"
    "2. 列出任何数值篡改、来源归属错误或关键数据遗漏（若无则写“全部核心数据、型号、成本测算与出处准确无误”）。\n\n"
    + "【硬事实账本】：\n" + fact_ledger + "\n\n【最终定稿】：\n" + draft,
)
(out_dir / "05_fact_audit.md").write_text(audit["content"], encoding="utf-8")
verdict = audit["content"].splitlines()[0].strip() if audit["content"] else "UNKNOWN"
print("Fact Audit:", verdict, flush=True)
(out_dir / "summary.json").write_text(
    json.dumps({"elapsed_s": res["elapsed_s"], "usage": res["usage"], "lint": lint, "fact_verdict": verdict, "audit": audit["content"]}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
