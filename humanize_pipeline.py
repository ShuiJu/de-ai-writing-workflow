import argparse
import concurrent.futures
import json
import math
import os
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

# ==================== AI SLOP CUT LIST & LINTER ====================

SLOP_PATTERNS = [
    "值得注意的是", "需要指出的是", "不可否认", "毋庸置疑", "总而言之", "综上所述",
    "归根结底", "换句话说", "由此可见", "不难看出", "显而易见", "毫无疑问",
    "一把双刃剑", "深度赋能", "全面赋能", "赋能", "生态闭环", "闭环", "抓手",
    "里程碑", "划时代", "重塑", "范式转移", "降维打击", "底层逻辑", "顶层设计",
    "痛点", "蓝海", "风口", "赛道", "矩阵", "破局", "升维", "共振", "跃迁",
    "与此同时", "此外", "不仅如此", "更令人振奋的是", "展望未来", "在当今",
    "随着.*的不断发展", "作为.*的重要组成部分", "不仅.*更.*", "既.*又.*更.*",
    "不是[^，。！？\n]{2,18}，而是", "不是[^，。！？\n]{2,18}，也不是", "是两件事", "是两笔账",
]

DEFAULT_STYLE_ANCHOR = """下面是一段真实人类科技记者/行业观察者的自然行文范例（仅学习句长节奏、口语分寸与叙事克制，不要照抄内容）：

去年底去深圳跑了一圈供应链，聊了五六家做传感器的老板，大家嘴上都没提什么大词，聊得最多的反而是良率和交期。有一家厂长指着车间里新换的贴片机跟我说，这玩意儿账面参数只快了不到一成，但胜在夜班不怎么报警，少停两次线，一个月就能多出三万片。很多时候行业里真正推着往前走的，压根不是发布会上那几张大字 PPT，而是产线角落里这些不起眼的抠细节。回到这次的新品上，其实也是同一个路数：先把最烦人的几个老毛病按下去，价格没乱涨，东西就能卖得动。至于厂商自己喊的那些宏大愿景，听听就行，真掏钱的时候大家还是看实物。"""

POSITIVE_WRITING_PRINCIPLES = """【正向写作法则（核心目标：逻辑顺畅、降低读者心智负担）】
1. 叙事主线清晰：文章从一个核心问题出发，顺着一条连贯的线自然推进——要么按“因为→所以→那接下来看什么”的线性因果往下讲，要么每个角度各自讲透、最后自然拼出完整画面，让读者一口气读下来毫不费力。
2. 主从逻辑明确：每一句话先把主干判断或核心事实说清楚，再顺势补充条件、背景或限制；被说明的主体放在前面，解释跟在后面，绝不倒装绕弯子，也不靠莫名其妙的比喻或破折号硬凑节奏。
3. 交代数据前提要轻巧克制：遇到厂商自测、估算值或行业预测时，直接在句子里顺手带一句定语即可（例如“按厂商自测的直流功率算”“按拆解估算”），交代清楚就往下走，不要在每段结尾堆叠“这不是 A，也不是 B，更不能代表 C”式的法务免责声明。
4. 节奏自然有呼吸感：把数据揉进判断里讲，长短句交替，允许干脆的 10~18 字短句收尾或转折，像一位懂硬件的资深记者在给内行朋友讲透这款产品。
5. 精炼小节：全文最多保留 3~4 个自然小节标题（或干脆用顺畅段落衔接），不要切碎成七八个工整的八股板块；末尾保留简明的数据来源链接即可。"""

CUT_LIST_TEXT = """【精简避坑清单（仅作底线检查）】
- 避开高频 AI 套话：值得注意的是、总而言之、毋庸置疑、赋能、抓手、闭环、里程碑、范式转移、底层逻辑、不仅……更……。
- 避开反复使用“不是……而是……”、“不是……也不是……”、“是两件事/两笔账”以及无意义的破折号解释。"""


def split_sentences(text: str):
    cleaned = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"[。！？!?；;\n]+", cleaned)
    return [p.strip() for p in parts if len(p.strip()) >= 2]


def zh_chars(text: str) -> str:
    return "".join(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", text))


def ngram5_overlap(src: str, dst: str) -> float:
    s1 = zh_chars(src)
    s2 = zh_chars(dst)
    if len(s1) < 5 or len(s2) < 5:
        return 0.0
    g1 = {s1[i:i + 5] for i in range(len(s1) - 4)}
    g2 = [s2[i:i + 5] for i in range(len(s2) - 4)]
    if not g2:
        return 0.0
    hits = sum(1 for g in g2 if g in g1)
    return round(hits / len(g2) * 100.0, 2)


def lint_text(text: str, original: str = "") -> dict:
    hits = []
    for pat in SLOP_PATTERNS:
        found = re.findall(pat, text)
        if found:
            hits.append((pat, len(found)))
    dash_cnt = text.count("——")
    sents = split_sentences(text)
    lens = [len(s) for s in sents] or [0]
    mean_len = round(statistics.mean(lens), 1)
    std_len = round(statistics.stdev(lens), 1) if len(lens) >= 2 else 0.0
    long_sents = sum(1 for l in lens if l > 35)
    bold_headers = len(re.findall(r"(?m)^\s*(?:#{1,4}\s+|\*\*[^*\n]{2,20}\*\*[：:])", text))
    return {
        "chars": len(text.strip()),
        "sentences": len(sents),
        "sent_mean": mean_len,
        "sent_std_burstiness": std_len,
        "long_sents_gt35": long_sents,
        "slop_total_hits": sum(c for _, c in hits),
        "slop_matched": [f"{p}×{c}" for p, c in hits],
        "em_dash_cnt": dash_cnt,
        "bold_subheaders": bold_headers,
        "ngram5_overlap_pct": ngram5_overlap(original, text) if original else 0.0,
    }


# ==================== API CALLERS ====================

def http_chat(url: str, api_key: str, model: str, messages: list, temperature: float = 0.7,
              top_p: float = 0.95, max_tokens: int = 4096, proxy_url: str = None, extra_body: dict = None) -> dict:
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
    }
    if extra_body:
        payload.update(extra_body)

    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "humanize-pipeline/1.0",
    }
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    if proxy_url:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))
    else:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    t0 = time.time()
    with opener.open(req, timeout=180) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    dt = round(time.time() - t0, 2)
    j = json.loads(raw)
    msg = j["choices"][0]["message"]
    content = (msg.get("content") or "").strip()
    usage = j.get("usage") or {}
    return {"content": content, "elapsed_s": dt, "usage": usage}


def codebuddy_pure_call(model: str, system_prompt: str, user_prompt: str, effort: str = "low") -> dict:
    cb = shutil.which("codebuddy.cmd") or shutil.which("codebuddy")
    if not cb:
        raise RuntimeError("codebuddy CLI not found in PATH")
    env = os.environ.copy()
    for k in ["HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NODE_USE_ENV_PROXY", "http_proxy", "https_proxy", "all_proxy"]:
        env.pop(k, None)
    for k in [
        "CODEBUDDY_SKIP_GIT_BASH_CHECK", "CODEBUDDY_DISABLE_AUTO_MEMORY", "CODEBUDDY_DISABLE_PARENT_MEMORY",
        "CODEBUDDY_DISABLE_SYSTEM_REMINDER_MD", "CODEBUDDY_DISABLE_GIT_PROMPT_CONTEXT", "CODEBUDDY_DISABLE_SYSTEM_INFO_GIT",
        "CODEBUDDY_GIT_REPO_SCAN_DISABLED", "CODEBUDDY_DISABLE_WORKFLOWS", "CODEBUDDY_DISABLE_PLAN_MODE",
        "CODEBUDDY_DISABLE_IDE", "CODEBUDDY_DISABLE_BUILTIN_SUBAGENTS", "CODEBUDDY_DISABLE_CRON",
        "CODEBUDDY_DISABLE_EXTENDED_PLUGIN_HOOKS",
    ]:
        env[k] = "1"

    sys_arg = system_prompt if system_prompt.strip() else " "
    settings_json = json.dumps({"memory": {"enabled": False, "autoMemoryEnabled": False, "teamMemoryEnabled": False}})
    cmd = [
        cb, "-p",
        "--model", model,
        "--effort", effort,
        "--tools", "",
        "--strict-mcp-config",
        "--no-session-persistence",
        "--system-prompt", sys_arg,
        "--settings", settings_json,
        "--output-format", "json",
    ]
    t0 = time.time()
    p = subprocess.run(cmd, input=user_prompt.encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=240)
    dt = round(time.time() - t0, 2)
    if p.returncode != 0:
        raise RuntimeError(f"codebuddy failed rc={p.returncode}: {p.stderr.decode('utf-8', errors='replace')[:400]}")
    arr = json.loads(p.stdout.decode("utf-8", errors="replace"))
    res = arr[-1] if isinstance(arr, list) and arr else arr
    return {
        "content": (res.get("result") or "").strip(),
        "elapsed_s": dt,
        "usage": res.get("usage") or {},
    }


ROUTES = {
    "or-claude-opus-5.6": {
        "label": "OpenRouter · Claude Opus 5.6",
        "kind": "openrouter",
        "model": "anthropic/claude-opus-5.6",
    },
    "or-claude-sonnet-5.6": {
        "label": "OpenRouter · Claude Sonnet 5.6",
        "kind": "openrouter",
        "model": "anthropic/claude-sonnet-5.6",
    },
    "cb-kimi-k3.1-pro": {
        "label": "CodeBuddy (纯净免费鸡蛋) · Kimi K3.1 Pro",
        "kind": "codebuddy",
        "model": "kimi-k3.1-pro",
    },
    "cb-glm-5.3": {
        "label": "CodeBuddy (纯净免费鸡蛋) · GLM-5.3",
        "kind": "codebuddy",
        "model": "glm-5.3",
    },
    "rf-kimi-k3.1-ablit": {
        "label": "Refuseless (去对齐) · Kimi K3.1 Pro Abliterated",
        "kind": "refuseless",
        "model": "kimi-k3.1-pro-abliterated",
    },
    "rf-glm-5.3-ablit": {
        "label": "Refuseless (去对齐) · GLM-5.3 Abliterated",
        "kind": "refuseless",
        "model": "glm-5.3-abliterated",
    },
}


def call_route(route_key: str, system_prompt: str, user_prompt: str, temperature: float = 0.9) -> dict:
    cfg = ROUTES[route_key]
    kind = cfg["kind"]
    model = cfg["model"]
    if kind == "openrouter":
        return http_chat(
            "https://openrouter.ai/api/v1/chat/completions",
            os.environ["OPENROUTER_API_KEY"],
            model,
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            temperature=temperature,
            top_p=0.95,
            max_tokens=8192,
            proxy_url=os.environ.get("OPENROUTER_PROXY") or os.environ.get("HTTPS_PROXY") or None,
        )
    elif kind == "refuseless":
        return http_chat(
            "https://api.refuseless.com/v1/chat/completions",
            os.environ["REFUSELESS_API_KEY"],
            model,
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            temperature=temperature,
            top_p=0.95,
            max_tokens=8192,
            proxy_url=os.environ.get("REFUSELESS_PROXY") or os.environ.get("HTTPS_PROXY") or None,
        )
    elif kind == "codebuddy":
        return codebuddy_pure_call(model, system_prompt, user_prompt, effort="low")
    raise ValueError(f"Unknown route kind: {kind}")


def ds_official_low(system_prompt: str, user_prompt: str) -> dict:
    return http_chat(
        "https://api.deepseek.com/v1/chat/completions",
        os.environ["DEEPSEEK_API_KEY"],
        "deepseek-flash",
        [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
        temperature=0.1,
        top_p=0.9,
        max_tokens=16384,
        proxy_url=None,
    )


# ==================== 4-STAGE PIPELINE ====================

def run_pipeline(original_text: str, style_anchor: str, selected_routes: list, out_dir: pathlib.Path, genre: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "00_original.txt").write_text(original_text, encoding="utf-8")
    orig_lint = lint_text(original_text)
    print(f"[Original] chars={orig_lint['chars']} slop={orig_lint['slop_total_hits']} burstiness={orig_lint['sent_std_burstiness']} long(>35)={orig_lint['long_sents_gt35']}")

    # Stage 1: Fact Ledger
    print("[Stage 1] Extracting Fact Ledger via DeepSeek official (temp=0.1)...")
    s1 = ds_official_low(
        "你是严谨的事实核查员。只抽取客观事实，不润色不评价。",
        "请把下面文章里的全部硬事实抽成编号清单，必须完整保留：\n"
        "1. 所有数字、百分比、金额、规格参数；\n"
        "2. 所有时间、日期、地点、人名、公司/产品/型号专有名词；\n"
        "3. 核心结论、因果方向与关键限定词（如“据称/预计/仅限”）。\n\n"
        f"原文：\n{original_text}",
    )
    fact_ledger = s1["content"]
    (out_dir / "01_fact_ledger.md").write_text(fact_ledger, encoding="utf-8")
    print(f"  -> Done ({s1['elapsed_s']}s, {len(fact_ledger)} chars)")

    # Stage 2: Skeleton De-shelling
    print("[Stage 2] De-shelling into bare bullet skeleton via DeepSeek official (temp=0.1)...")
    s2 = ds_official_low(
        "你是信息压缩编辑。剥离一切修辞、过渡句、排比、感叹和总分总外壳，只保留干巴巴的事实要点。",
        "请把下面这篇 AI 味很重的文章彻底“脱壳”，压缩成极简的事实要点大纲（每条一句话、平铺直叙、禁止保留原稿的修辞和套话，但不得丢失任何关键事实和数字）：\n\n"
        f"{original_text}",
    )
    skeleton = s2["content"]
    (out_dir / "02_skeleton.md").write_text(skeleton, encoding="utf-8")
    print(f"  -> Done ({s2['elapsed_s']}s, {len(skeleton)} chars)")

    # Stage 3: Multi-route Rewrite from Skeleton + Positive Guidance + Style Anchor
    rewrite_sys = (
        f"你是一位写了十年{genre}的资深真人记者，擅长把枯燥的参数和成本账写成逻辑流畅、主从分明、读起来毫无心智负担的深度好稿。"
    )
    rewrite_user = (
        f"请根据下面的【事实要点大纲】，重新起笔写一篇自然、顺畅、像真人写的{genre}。\n\n"
        f"{POSITIVE_WRITING_PRINCIPLES}\n\n"
        f"【语感参考范文】（只感受句长节奏与叙事分寸，绝不照抄内容）：\n{style_anchor}\n\n"
        f"{CUT_LIST_TEXT}\n\n"
        f"【硬性要求】：\n"
        f"- 必须完整保留大纲里的关键数字、专有名词、核心事实与因果方向，绝不篡改或编造新数据；\n"
        f"- 字数控制在原稿相近量级（约 {len(original_text.strip())} 字上下浮动 25%）；\n"
        f"- 直接输出成稿正文（可含标题与文末简明参考来源），不要输出任何前言、说明或自评。\n\n"
        f"【事实要点大纲】：\n{skeleton}"
    )

    def process_one(rk: str) -> dict:
        label = ROUTES[rk]["label"]
        print(f"[Stage 3] Rewriting via {rk} ({label})...", flush=True)
        try:
            r3 = call_route(rk, rewrite_sys, rewrite_user, temperature=0.9)
            draft = r3["content"]
            (out_dir / f"03_{rk}.txt").write_text(draft, encoding="utf-8")
            linfo = lint_text(draft, original_text)

            print(f"  [Stage 4] Fact-auditing {rk}...", flush=True)
            audit_res = ds_official_low(
                "你是严格的事实一致性审计员。只核对事实是否丢失、篡改或反转因果，不评价文风。",
                "对照【事实锚点账本】检查【改写终稿】：\n"
                "1. 第一行只输出结论标签之一：PASS / WARN / FAIL；\n"
                "2. 随后用简短条目列出：漏掉的关键数字或事实、被篡改的数值/专有名词、或凭空捏造的细节（若无则写“无明显漂移”）。\n\n"
                f"【事实锚点账本】：\n{fact_ledger}\n\n【改写终稿】：\n{draft}",
            )
            audit_txt = audit_res["content"]
            (out_dir / f"04_audit_{rk}.md").write_text(audit_txt, encoding="utf-8")
            verdict = audit_txt.splitlines()[0].strip() if audit_txt else "UNKNOWN"

            entry = {
                "route": rk,
                "label": label,
                "elapsed_s": r3["elapsed_s"],
                "lint": linfo,
                "fact_verdict": verdict,
                "audit_preview": audit_txt[:400],
            }
            print(
                f"  -> {rk}: {r3['elapsed_s']}s | chars={linfo['chars']} | slop={linfo['slop_total_hits']} | "
                f"burst={linfo['sent_std_burstiness']} | 5gram={linfo['ngram5_overlap_pct']}% | fact={verdict}",
                flush=True,
            )
            return entry
        except Exception as e:
            print(f"  !! {rk} FAILED: {e}", flush=True)
            return {"route": rk, "label": label, "error": str(e)}

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(selected_routes)) as ex:
        futs = [ex.submit(process_one, rk) for rk in selected_routes]
        for fut in futs:
            results.append(fut.result())

    summary = {"original_lint": orig_lint, "routes": results}
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nAll done! Summary saved to: {out_dir / 'summary.json'}")


def main():
    ap = argparse.ArgumentParser(description="4-Stage De-AI Humanizer Pipeline")
    ap.add_argument("--input", required=True, help="Path to AI-generated draft text file")
    ap.add_argument("--style", default="", help="Optional path to human style anchor sample")
    ap.add_argument("--genre", default="科技新闻稿", help="Target genre description")
    ap.add_argument("--routes", default="all", help="Comma-separated route keys or 'all'")
    ap.add_argument("--out", default="", help="Output directory")
    args = ap.parse_args()

    orig = pathlib.Path(args.input).read_text(encoding="utf-8-sig").strip()
    style = pathlib.Path(args.style).read_text(encoding="utf-8-sig").strip() if args.style else DEFAULT_STYLE_ANCHOR
    sel = list(ROUTES.keys()) if args.routes == "all" else [r.strip() for r in args.routes.split(",") if r.strip()]
    out_dir = pathlib.Path(args.out) if args.out else pathlib.Path(__file__).resolve().parent / "runs" / datetime.now().strftime("%Y%m%d_%H%M%S")
    run_pipeline(orig, style, sel, out_dir, args.genre)


if __name__ == "__main__":
    main()
