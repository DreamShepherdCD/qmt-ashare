#coding:gbk
# =====================================================================
# QMT 导出 v7_1 · 标的参数化（只读，不下单）
#
# 与 v7 的唯一区别：把「导哪几个标的」抽成顶部参数区，换标的只改
# UNDL_TARGETS（+ 必要时改区间/到期窗），其余代码一行不动。
#   · 单标的：UNDL_TARGETS = ["159915.SZ"]                -> run_..._p159915sz
#   · 多标的：UNDL_TARGETS = ["510050.SH", "588000.SH"]   -> run_..._p2multi
#   输出目录后缀与报告标题都按标的自动生成，不会再出现
#   「明明只导 159915，目录却叫 p915v7」这种对不上的情况。
#
# 标的写法 = "6位代码.交易所"
#   SH 沪市：510050 / 510300 / 510500 / 588000 / 588080 ...
#   SZ 深市：159915 / 159919 / 159922 / 159901 / 159500 ...
#
# 沿用 v7 的能力（未改）：
#   1) 板块并集（候选名 + get_sector_list 扫含"期权"）+ get_option_list 兜底
#   2) 期权与 ETF 1m 同批导出，ETF 命名 <代码>_<市场>_1m.csv
#   3) contracts_all.csv 列序与 v6.5(1127 批) 一致，可直接拼接
#   4) 时间戳统一 14 位 YYYYMMDDHHMMSS
#   5) 开工先写 WTEST.txt 自检；LIMIT_TEST 可小样试跑
#
# 用法：粘贴 -> 保存(GBK) -> [回测] 运行 -> 等 [EXPORT END] -> 贴 REPORT
# 安全：只有查询接口，无 passorder
# 沙箱约束：只能新建文件，覆盖/追加已存在文件会被 FileIO 拦截
#           => 输出目录带时间戳，分片文件一律 mode="w" 新建
# =====================================================================
import os
import time
import traceback

BUILD = "20261204-2155"
VERSION_LABEL = "v7_1"

# ========================= 参数区（换标的只改这里）=========================
# 要导出的标的（1 个或多个）。改这一行即可换标的，其余代码不用动。
UNDL_TARGETS = ["159915.SZ"]

# 1m 取数区间（期权与 ETF 共用）。END 必须等于本地数据末日，
# 否则末尾若干天会静默缺失。
START, END = "20260101", "20261204"
# 期权到期日筛选窗（只作用于期权合约，不影响 ETF）
EXP_MIN, EXP_MAX = "20260101", "20271231"

SIDES = ["P", "C"]      # 只要认购就去掉 "P"；只要认沽就留 ["P"]（体积减半）
SKIP_MONTHS = []        # 想跳过的到期月，如 ["202706"]
CHUNK = 12              # 每次向行情接口要多少个合约
PART_CONTRACTS = 30     # 每个分片文件最多塞多少个合约
BARS_OK = (240, 241)    # 一个完整交易日应有的 1m 根数
LIMIT_TEST = 0          # >0 时每个标的只导前 N 个合约（小样试跑用）
DO_EXPORT = True        # 期权导出
DO_ETF = True           # ETF 1m 导出
# ==========================================================================

# ------------------------- 以下一般不用改动 -------------------------
# 板块名候选（不同客户端版本叫法不一；取并集后再按 OptUndlCode 归一过滤）
SECTOR_GUESS = ["上证期权", "深证期权", "深市期权", "深圳期权",
                "深交所期权", "沪深期权", "创业板期权", "沪市期权"]

# 输出目录后缀随标的走：单标的 p159915sz / 多标的 p3multi
_RUN_TAG = "p" + (str(UNDL_TARGETS[0]).replace(".", "").lower()
                  if len(UNDL_TARGETS) == 1 else "%dmulti" % len(UNDL_TARGETS))
RUN_DIR = time.strftime("run_%Y%m%d_%H%M%S") + "_" + _RUN_TAG
OUT_DIR = os.path.join(r"D:\qmt_export", RUN_DIR)
LOG_PATH = os.path.join(OUT_DIR, "_export.log")
REPORT_PATH = os.path.join(OUT_DIR, "EXPORT_REPORT.txt")
WTEST_PATH = os.path.join(OUT_DIR, "WTEST.txt")

OUT_COLS = ["open", "high", "low", "close", "volume", "amount"]
META_KEYS = ["open_date", "margin_unit", "settle_px", "pre_close",
             "opt_unit", "undl_rf"]

_lines = []
_done = {"v": False}
_T0 = [time.time()]
_pn = {"n": 0}
MAX_PRINT = 90


# ---------------------------------------------------------------- 基础设施
def _ensure_dir(path):
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        try:
            os.makedirs(d)
        except Exception:
            pass


def _log(msg):
    try:
        _ensure_dir(LOG_PATH)
        ms = int(time.time() * 1000) % 1000
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S") + ".%03d " % ms + str(msg) + "\n")
    except Exception:
        pass


def _say(msg):
    line = "[+%.1fs] %s" % (time.time() - _T0[0], msg)
    _lines.append(line)
    _log(line)
    try:
        if _pn["n"] < MAX_PRINT:
            _pn["n"] = _pn["n"] + 1
            print(line)
        elif _pn["n"] == MAX_PRINT:
            _pn["n"] = _pn["n"] + 1
            print("[...] print 已截断，后续行只写 _export.log / 报告")
    except Exception:
        pass


def _guard(fn):
    def wrap(*a, **kw):
        _say(">>> " + fn.__name__)
        try:
            r = fn(*a, **kw)
            _say("<<< " + fn.__name__ + " ok")
            return r
        except Exception:
            _say("ERR %s -> %s" % (fn.__name__,
                  traceback.format_exc().replace("\n", " | ")[:400]))
            return None
    return wrap


def _digits(s, n):
    buf = []
    for ch in str(s or ""):
        if ch.isdigit():
            buf.append(ch)
            if len(buf) >= n:
                break
    return "".join(buf)


def _norm_undl(v):
    """标的归一：只取前 6 位数字（510050.SH / 510050 / SH510050 -> 510050）"""
    return _digits(str(v or "").strip().upper(), 6)


def _undl6(undl):
    return _norm_undl(undl)


def _undl_tag_opt(undl):
    """期权分片前缀：159915.SZ -> 159915SZ（下游按 opt1m_<前缀>_*.csv 扫）"""
    return str(undl or "NA").replace(".", "").replace("-", "").upper()


def _undl_tag_etf(undl):
    """ETF 文件名：159915.SZ -> 159915_SZ（下游正则 ^(\\d{6})_([A-Z]{2})_1m.csv$）"""
    return str(undl or "NA").replace(".", "_").replace("-", "_").upper()


def _norm_ts(v):
    """任意时间写法 -> 14 位 YYYYMMDDHHMMSS"""
    s = str(v).strip()
    d = _digits(s, 14)
    if len(d) >= 14:
        return d[:14]
    if len(d) == 12:
        return d + "00"
    if len(d) == 10:
        return d + "0000"
    if len(d) == 8:
        return d + "000000"
    return s


def _day_key(idx):
    t = _norm_ts(idx)
    return t[:8] if len(t) >= 8 else str(idx)[:10].replace("-", "")


def _month_of(expire):
    s = str(expire or "").replace("-", "").replace("/", "")
    return s[:6] if len(s) >= 6 and s[:6].isdigit() else ""


def _write_text(path, text):
    """只新建文件；返回写入字节数，失败返回 -1"""
    _ensure_dir(path)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return len(text.encode("utf-8"))
    except Exception:
        _log("write fail %s -> %s"
             % (path, traceback.format_exc().replace("\n", " | ")[:300]))
        return -1


# ---------------------------------------------------------------- 合约归集
@_guard
def _sector_names(C):
    """候选板块 + get_sector_list 扫含"期权"的板块，去重保序"""
    names = []
    seen = {}
    for s in SECTOR_GUESS:
        seen[s] = 1
        names.append(s)
    try:
        allsec = C.get_sector_list() or []
        hit = [str(s) for s in allsec
               if "期权" in str(s) and str(s) not in seen]
        for s in hit:
            seen[s] = 1
            names.append(s)
        _say("get_sector_list n=%d 含'期权'新增板块=%d %s"
             % (len(allsec), len(hit),
                (",".join(hit[:8]) if hit else "")))
    except Exception:
        _say("get_sector_list 不可用（只用候选板块）: %s"
             % traceback.format_exc().replace("\n", " | ")[:160])
    return names


@_guard
def p_collect_codes(C):
    """把各板块的合约代码取并集"""
    names = _sector_names(C) or list(SECTOR_GUESS)
    codes = []
    seen = {}
    for s in names:
        try:
            part = C.get_stock_list_in_sector(s) or []
        except Exception:
            _log("  板块[%s] 取数异常" % s)
            continue
        if part:
            new = 0
            for c in part:
                if c not in seen:
                    seen[c] = 1
                    codes.append(c)
                    new += 1
            _say("  板块[%s] n=%d 新增=%d" % (s, len(part), new))
    _say("板块并集合约数=%d" % len(codes))
    return codes


@_guard
def _extra_codes(C, missing6):
    """板块扫不到的标的：走 get_option_list 兜底（只对缺失标的尝试）"""
    # 只需要「当前月及之后」的未到期月份（更早的月份已到期、取不到合约）
    months = []
    y0 = int(END[:4])
    m0 = int(END[4:6])
    y1 = int(EXP_MAX[:4])
    m1 = int(EXP_MAX[4:6])
    yy, mm = y0, m0
    while (yy, mm) <= (y1, m1) and len(months) < 18:
        months.append("%04d%02d" % (yy, mm))
        mm += 1
        if mm > 12:
            mm = 1
            yy += 1
    extra = []
    seen = {}
    for u6 in missing6:
        found = 0
        for form in (u6 + ".SZ", u6 + ".SH", u6):
            for mo in months:
                for right in ("CALL", "PUT"):
                    try:
                        lst = C.get_option_list(form, mo, right) or []
                    except Exception:
                        continue
                    for c in lst:
                        sc = str(c).strip()
                        if not sc or sc in seen:
                            continue
                        seen[sc] = 1
                        extra.append(sc)
                        found += 1
        _say("  兜底 get_option_list[%s] 新增代码=%d" % (u6, found))
    return extra


def _filter_codes(C, codes, want, diag_budget=None):
    """逐合约读明细并过滤；返回 (picked, stats, undl_counts)"""
    picked = []
    undl_counts = {}
    stats = {"n": 0, "nodetail": 0, "other": 0, "out": 0,
             "skip": 0, "side": 0}
    diag = 8 if diag_budget is None else diag_budget
    first_done = {"v": False}
    for i in range(len(codes)):
        c = codes[i]
        stats["n"] = stats["n"] + 1
        try:
            d = C.get_option_detail_data(c) or {}
        except Exception:
            stats["nodetail"] = stats["nodetail"] + 1
            continue
        if not d:
            stats["nodetail"] = stats["nodetail"] + 1
            continue
        if not first_done["v"]:
            first_done["v"] = True
            try:
                _say("首条明细字段: %s" % ",".join(sorted(d.keys())))
                _say("首条明细值: undl=%s exp=%s type=%s K=%s mult=%s tick=%s"
                     % (d.get("OptUndlCode"), d.get("ExpireDate"),
                        d.get("optType"), d.get("OptExercisePrice"),
                        d.get("VolumeMultiple"), d.get("PriceTick")))
            except Exception:
                pass
        undl_raw = str(d.get("OptUndlCode") or "")
        u6 = _norm_undl(undl_raw)
        undl_counts[undl_raw] = undl_counts.get(undl_raw, 0) + 1
        if u6 not in want:
            stats["other"] = stats["other"] + 1
            if diag > 0:
                diag = diag - 1
                _say("DIAG skip %s undl=%s" % (c, undl_raw))
            continue
        exp = str(d.get("ExpireDate") or "").replace("-", "")
        if not (EXP_MIN <= exp <= EXP_MAX):
            stats["out"] = stats["out"] + 1
            continue
        mo = _month_of(exp)
        if mo in SKIP_MONTHS:
            stats["skip"] = stats["skip"] + 1
            continue
        side = str(d.get("optType") or "").strip().upper()[:1]
        if side not in SIDES:
            stats["side"] = stats["side"] + 1
            continue
        picked.append({
            "code": c, "undl": want[u6], "month": mo, "type": side,
            "strike": d.get("OptExercisePrice"), "expire": exp,
            "mult": d.get("VolumeMultiple"), "tick": d.get("PriceTick"),
            "open_date": d.get("OpenDate", ""),
            "margin_unit": d.get("MarginUnit", ""),
            "settle_px": d.get("SettlementPrice", ""),
            "pre_close": d.get("PreClose", ""),
            "opt_unit": d.get("OptUnit", ""),
            "undl_rf": d.get("OptUndlHistoryRate", ""),
        })
        if (i + 1) % 200 == 0:
            _say("  扫描 %d/%d 命中 %d" % (i + 1, len(codes), len(picked)))
    return picked, stats, undl_counts


# ---------------------------------------------------------------- 写文件
def _write_part(path, items):
    """items = [(code, df), ...]；只新建文件，不碰已有文件。"""
    if not items:
        return 0
    _ensure_dir(path)
    try:
        import pandas as pd
        frames = []
        for code, df in items:
            cols = list(getattr(df, "columns", []))
            use = [c for c in OUT_COLS if c in cols]
            if not use:
                continue
            d = df[use].copy()
            d.insert(0, "code", [code] * len(d))
            d.index = [_norm_ts(x) for x in list(d.index)]
            frames.append(d)
        if not frames:
            return 0
        out = pd.concat(frames)
        out.index.name = "ts"
        out.to_csv(path, index=True, encoding="utf-8-sig", mode="w")
        try:
            return os.path.getsize(path)
        except Exception:
            return 1
    except Exception:
        _log("pandas write fail %s -> %s"
             % (path, traceback.format_exc().replace("\n", " | ")[:300]))
    # 退路：纯文本逐行写（仍然只新建）
    try:
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write("ts,code," + ",".join(OUT_COLS) + "\n")
            for code, df in items:
                cols = list(getattr(df, "columns", []))
                use = [c for c in OUT_COLS if c in cols]
                for idx, r in df.iterrows():
                    vals = [str(r.get(c)) for c in use]
                    f.write("%s,%s,%s\n" % (_norm_ts(idx), code, ",".join(vals)))
        try:
            return os.path.getsize(path)
        except Exception:
            return 1
    except Exception:
        _log("text write fail %s -> %s"
             % (path, traceback.format_exc().replace("\n", " | ")[:300]))
        return 0


# ---------------------------------------------------------------- 期权导出
@_guard
def p_export(C):
    codes = p_collect_codes(C) or []
    _say("开始逐合约读明细 n=%d" % len(codes))
    want = dict((_undl6(u), u) for u in UNDL_TARGETS)
    picked, stats, undl_counts = _filter_codes(C, codes, want)
    # 兜底：仍有标的 0 合约时走 get_option_list
    missing = []
    for u in UNDL_TARGETS:
        if not [p for p in picked if p["undl"] == u]:
            missing.append(_undl6(u))
    if missing:
        _say("以下标的板块未命中，走 get_option_list 兜底: %s"
             % ",".join(missing))
        extra = _extra_codes(C, missing) or []
        if extra:
            p2, s2, _ = _filter_codes(C, extra, want)
            have = dict((p["code"], 1) for p in picked)
            add = 0
            for p in p2:
                if p["code"] not in have:
                    picked.append(p)
                    have[p["code"]] = 1
                    add += 1
            _say("兜底补充命中=%d（兜底扫描 n=%d）" % (add, s2["n"]))
    _say("扫描完成: 命中=%d 扫描=%d 无详情=%d 他标的=%d 不在到期窗=%d "
         "跳过月=%d 侧向过滤=%d"
         % (len(picked), stats["n"], stats["nodetail"], stats["other"],
            stats["out"], stats["skip"], stats["side"]))
    if not picked:
        items = sorted(undl_counts.items(), key=lambda kv: -kv[1])
        _say("标的分布(前 15): %s"
             % " ".join(["%s=%d" % (k if k else "(空)", v)
                         for k, v in items[:15]]))
        _say("标的种类数=%d" % len(undl_counts))
    for undl in UNDL_TARGETS:
        sub = [p for p in picked if p["undl"] == undl]
        mos = sorted(set(p["month"] for p in sub))
        _say("  %s: 合约=%d 到期月=%s"
             % (undl, len(sub), ",".join(mos) if mos else "-"))
    if not picked:
        return []

    by_code = dict((p["code"], p) for p in picked)
    rows_out = []
    for undl in UNDL_TARGETS:
        sub_all = [p for p in picked if p["undl"] == undl]
        if not sub_all:
            continue
        if LIMIT_TEST and len(sub_all) > LIMIT_TEST:
            sub_all = sub_all[:LIMIT_TEST]
        tag = _undl_tag_opt(undl)
        months = sorted(set(p["month"] for p in sub_all))
        _say("===== 标的 %s 合约=%d 到期月=%s ====="
             % (undl, len(sub_all), ",".join(months)))
        for mo in months:
            sub = [p for p in sub_all if p["month"] == mo]
            cs = [p["code"] for p in sub]
            n_chunk = (len(cs) + CHUNK - 1) // CHUNK
            part_no = 0
            buf = []
            bytes_sum = 0
            t0 = time.time()
            for ci in range(n_chunk):
                part = cs[ci * CHUNK:(ci + 1) * CHUNK]
                try:
                    got = C.get_market_data_ex([], part, period="1m",
                                               start_time=START, end_time=END,
                                               count=-1, dividend_type="none",
                                               fill_data=False)
                except Exception:
                    _say("  %s %s chunk %d 异常 %s"
                         % (tag, mo, ci,
                            traceback.format_exc().replace("\n", " | ")[:160]))
                    continue
                for c in part:
                    df = (got or {}).get(c)
                    if df is None or len(df) == 0:
                        continue
                    p = by_code.get(c) or {}
                    n = len(df)
                    cols = list(getattr(df, "columns", []))
                    per_day = {}
                    uniq_day = {}
                    try:
                        for idx in df.index:
                            dk = _day_key(idx)
                            per_day[dk] = per_day.get(dk, 0) + 1
                        if "close" in cols:
                            keys = [_day_key(i) for i in df.index]
                            g = df["close"].groupby(keys).nunique()
                            for kk, vv in g.items():
                                uniq_day[kk] = int(vv)
                    except Exception:
                        pass
                    ks = sorted(per_day.keys())
                    dayn = sorted(per_day.values()) if per_day else [0]
                    bad = len([1 for v in dayn if v not in BARS_OK])
                    uv = sorted(uniq_day.values())
                    med_uniq = uv[len(uv) // 2] if uv else 0
                    flat_days = len([1 for v in uv if v <= 1]) if uv else 0
                    rec = {
                        "undl": undl, "code": c, "month": mo,
                        "type": p.get("type", ""),
                        "strike": p.get("strike", ""),
                        "expire": p.get("expire", ""),
                        "mult": p.get("mult", ""),
                        "tick": p.get("tick", ""),
                        "rows": n,
                        "first": (ks[0] if ks else ""),
                        "last": (ks[-1] if ks else ""),
                        "days": len(ks), "bad_days": bad,
                        "med_uniq_close": med_uniq, "flat_days": flat_days,
                    }
                    for k in META_KEYS:
                        rec[k] = p.get(k, "")
                    rows_out.append(rec)
                    if DO_EXPORT:
                        buf.append((c, df))
                        if len(buf) >= PART_CONTRACTS:
                            part_no += 1
                            path = os.path.join(
                                OUT_DIR,
                                "opt1m_%s_%s_p%02d.csv" % (tag, mo, part_no))
                            b = _write_part(path, buf)
                            bytes_sum += max(0, b)
                            if b <= 0:
                                _say("  !! 分片写入失败 %s" % path)
                            buf = []
            if DO_EXPORT and buf:
                part_no += 1
                path = os.path.join(
                    OUT_DIR, "opt1m_%s_%s_p%02d.csv" % (tag, mo, part_no))
                b = _write_part(path, buf)
                bytes_sum += max(0, b)
                if b <= 0:
                    _say("  !! 分片写入失败 %s" % path)
                buf = []
            _say("  %s %s 完成: 合约=%d 分片=%d 字节=%d (%.1fs)"
                 % (tag, mo, len(cs), part_no, bytes_sum, time.time() - t0))

    # 合约清单（列顺序与 1127 那批 v6.5 一致，可直接拼接）
    cp = os.path.join(OUT_DIR, "contracts_all.csv")
    cols = ["undl", "code", "month", "type", "strike", "expire", "mult",
            "tick"] + META_KEYS + ["rows", "first", "last", "days", "bad_days",
                                   "med_uniq_close", "flat_days"]
    _ensure_dir(cp)
    try:
        with open(cp, "w", encoding="utf-8-sig") as f:
            f.write(",".join(cols) + "\n")
            for r in rows_out:
                f.write(",".join([str(r.get(k, "")) for k in cols]) + "\n")
        _say("contracts_all.csv 已写: 合约=%d" % len(rows_out))
    except Exception:
        _say("写 contracts_all.csv 失败: %s"
             % traceback.format_exc().replace("\n", " | ")[:200])

    _say("TOTAL 有数据合约=%d 行数=%d"
         % (len(rows_out), sum(r["rows"] for r in rows_out)))
    for undl in UNDL_TARGETS:
        sub = [r for r in rows_out if r["undl"] == undl]
        if not sub:
            _say("[%s] 无数据" % undl)
            continue
        ok = [r for r in sub if r["rows"] > 0]
        bad = sum(1 for r in sub if r["bad_days"] > 0)
        flat = sum(1 for r in sub if r["flat_days"] > 0)
        _say("[%s] 合约=%d 行数=%d 首=%s 末=%s 含异常日=%d 含平价日=%d"
             % (undl, len(sub), sum(r["rows"] for r in sub),
                min([r["first"] for r in ok]) if ok else "-",
                max([r["last"] for r in ok]) if ok else "-", bad, flat))
    return rows_out


# ---------------------------------------------------------------- ETF 导出
@_guard
def p_export_etf(C):
    outs = []
    for undl in UNDL_TARGETS:
        tag = _undl_tag_etf(undl)
        t0 = time.time()
        try:
            got = C.get_market_data_ex([], [undl], period="1m",
                                       start_time=START, end_time=END,
                                       count=-1, dividend_type="none",
                                       fill_data=False)
        except Exception:
            _say("ETF %s 取数异常 %s"
                 % (undl, traceback.format_exc().replace("\n", " | ")[:160]))
            outs.append((undl, 0, 0, 0, "-", "-"))
            continue
        df = (got or {}).get(undl)
        if df is None or len(df) == 0:
            _say("ETF %s 无数据（代码是否正确/本地是否已下载？）" % undl)
            outs.append((undl, 0, 0, 0, "-", "-"))
            continue
        cols = list(getattr(df, "columns", []))
        use = [c for c in OUT_COLS if c in cols]
        per_day = {}
        try:
            for idx in df.index:
                dk = _day_key(idx)
                per_day[dk] = per_day.get(dk, 0) + 1
        except Exception:
            pass
        ks = sorted(per_day.keys())
        dayn = sorted(per_day.values()) if per_day else [0]
        bad = len([1 for v in dayn if v not in BARS_OK])
        path = os.path.join(OUT_DIR, "%s_1m.csv" % tag)
        _ensure_dir(path)
        b = 0
        try:
            with open(path, "w", encoding="utf-8-sig") as f:
                f.write("stime," + ",".join(use) + "\n")
                for idx, r in df.iterrows():
                    vals = [str(r.get(c)) for c in use]
                    f.write("%s,%s\n" % (_norm_ts(idx), ",".join(vals)))
            try:
                b = os.path.getsize(path)
            except Exception:
                b = 1
        except Exception:
            _log("ETF write fail %s -> %s"
                 % (path, traceback.format_exc().replace("\n", " | ")[:300]))
        _say("ETF %s file=%s_1m.csv rows=%d days=%d bad_days=%d 首=%s 末=%s "
             "字节=%d (%.1fs)"
             % (undl, tag, len(df), len(ks), bad,
                ks[0] if ks else "-", ks[-1] if ks else "-", b,
                time.time() - t0))
        outs.append((undl, len(df), len(ks), bad,
                     ks[0] if ks else "-", ks[-1] if ks else "-"))
    return outs


# ---------------------------------------------------------------- 入口
def _probe_all(C, where):
    if _done["v"]:
        return
    _done["v"] = True
    _T0[0] = time.time()
    _say("=== EXPORT7_1 START (%s) build=%s ver=%s run=%s ==="
         % (where, BUILD, VERSION_LABEL, RUN_DIR))
    _say("标的=%s" % ",".join(UNDL_TARGETS))
    _say("1m 区间=%s~%s 到期窗=%s~%s SIDES=%s LIMIT_TEST=%d"
         % (START, END, EXP_MIN, EXP_MAX, "/".join(SIDES), LIMIT_TEST))
    # 可写性自检：拿不到就明确报错，不静默跑完当成功
    nb = _write_text(WTEST_PATH, "ok %s\n" % BUILD)
    if nb < 0:
        _say("!! 输出目录不可写：%s（停止，不静默继续）" % OUT_DIR)
        _write_report()
        return
    _say("WTEST 写入成功 bytes=%d dir=%s" % (nb, OUT_DIR))
    try:
        if DO_EXPORT:
            p_export(C)
        if DO_ETF:
            p_export_etf(C)
    finally:
        _list_outputs()
        _say("=== EXPORT END ===")
        _write_report()


def _list_outputs():
    """落盘清单：文件数 + 逐文件字节数（验收证据，别只看自己的日志）"""
    try:
        names = sorted(os.listdir(OUT_DIR))
    except Exception:
        _say("!! 无法列出输出目录 %s" % OUT_DIR)
        return
    opt = [n for n in names if n.startswith("opt1m_")]
    etf = [n for n in names if n.endswith("_1m.csv")]
    total = 0
    for n in names:
        try:
            total += os.path.getsize(os.path.join(OUT_DIR, n))
        except Exception:
            pass
    _say("文件清单: 共 %d 个（期权分片 %d / ETF %d）总字节=%d"
         % (len(names), len(opt), len(etf), total))
    for n in names:
        try:
            sz = os.path.getsize(os.path.join(OUT_DIR, n))
        except Exception:
            sz = -1
        _say("  SAVED %s bytes=%d" % (n, sz))


def _write_report():
    p = REPORT_PATH
    _ensure_dir(p)
    try:
        with open(p, "w", encoding="utf-8") as f:
            f.write("QMT 导出报告 %s（%d 标的：%s；含 ETF 1m）\n"
                    % (VERSION_LABEL, len(UNDL_TARGETS), ", ".join(UNDL_TARGETS)))
            f.write("build = %s   version = %s\n" % (BUILD, VERSION_LABEL))
            f.write("run_dir = %s\n" % OUT_DIR)
            f.write("标的 = %s\n" % ",".join(UNDL_TARGETS))
            f.write("1m 区间 = %s~%s  到期窗 = %s~%s\n"
                    % (START, END, EXP_MIN, EXP_MAX))
            f.write("SIDES = %s  CHUNK = %d  PART = %d  LIMIT_TEST = %d\n"
                    % ("/".join(SIDES), CHUNK, PART_CONTRACTS, LIMIT_TEST))
            f.write("生成时间 = %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
            f.write("-" * 60 + "\n")
            for l in _lines:
                f.write(l + "\n")
        _log("REPORT SAVED " + p)
        print("REPORT -> " + p)
    except Exception:
        pass


def init(ContextInfo):
    _log("INIT HIT")
    try:
        ContextInfo.set_universe(UNDL_TARGETS)
    except Exception:
        pass


def after_init(ContextInfo):
    _log("AFTER_INIT HIT")
    _probe_all(ContextInfo, "after_init")


def handlebar(ContextInfo):
    if _done["v"]:
        return
    try:
        tt = ContextInfo.get_bar_timetag(ContextInfo.barpos)
        now = time.strftime("%Y%m%d %H%M%S", time.localtime(tt / 1000.0))
    except Exception:
        return
    gate = END + " 160000"
    if now <= gate:
        return
    _probe_all(ContextInfo, "handlebar@" + now)
