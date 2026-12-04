#coding:gbk
# =====================================================================
# QMT export v1 -- READ ONLY (no trading api calls, export only)
#   target: 159915.SZ ETF 1m  +  159915 ETF options 1m
# how to run: QMT built-in strategy editor -> paste -> compile on sub chart
#             -> run BACKTEST on main chart (after_init fires, fast)
# output dir: D:\qmt_export\run_YYYYmmdd_HHMMSS_p159915\
#   _export.log  WTEST.txt  159915_SZ_1m.csv  opt1m_XX.csv
#   contracts_all.csv  EXPORT_REPORT.txt
# =====================================================================
import os
import time
import csv
import traceback

BUILD = "20261204-2140"
ETF = "159915.SZ"
UNDL6 = "159915"
START = "20260101"
END = "20261204"
MONTHS = ["202612", "202701", "202702", "202703", "202706"]
KW_OPT = "\u671f\u6743"
SECTOR_GUESS = [
    "\u6df1\u8bc1\u671f\u6743",
    "\u6df1\u5e02\u671f\u6743",
    "\u6df1\u5733\u671f\u6743",
    "\u6df1\u4ea4\u6240\u671f\u6743",
    "\u6caa\u6df1\u671f\u6743",
    "\u521b\u4e1a\u677f\u671f\u6743",
    "\u4e0a\u8bc1\u671f\u6743",
]

RUN = time.strftime("run_%Y%m%d_%H%M%S") + "_p159915"
OUT = os.path.join(r"D:\qmt_export", RUN)
LOG = os.path.join(OUT, "_export.log")
_done = {"v": False}
_pn = {"n": 0}


def _log(msg, quiet=False):
    try:
        os.makedirs(OUT, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S") + " " + str(msg) + "\n")
    except BaseException:
        pass
    try:
        if quiet and _pn["n"] >= 0:
            return
        if _pn["n"] < 90:
            _pn["n"] = _pn["n"] + 1
            print("[E915] " + str(msg))
    except BaseException:
        pass


def _norm(s):
    return "".join([ch for ch in str(s) if ch.isdigit()])


def _collect(obj, acc):
    if isinstance(obj, str):
        s = obj.strip()
        if "." in s and _norm(s)[:6].isdigit():
            acc.add(s)
        elif len(s) == 8 and s.isdigit():
            acc.add(s)
    elif isinstance(obj, dict):
        for k in list(obj.keys()):
            _collect(k, acc)
            _collect(obj[k], acc)
    elif isinstance(obj, (list, tuple, set)):
        for it in obj:
            _collect(it, acc)


def _detail(C, code):
    try:
        d = C.get_option_detail_data(code)
        if isinstance(d, dict):
            return d
        return {}
    except BaseException:
        return {}


def _full(C, code):
    if "." in code:
        return code
    for suf in (".SZO", ".SHO"):
        if _detail(C, code + suf):
            return code + suf
    return code + ".SZO"


def _rows_of(df):
    cm = {}
    for c in list(df.columns):
        cm[str(c).lower()] = c
    n = len(df)
    col = {}
    for k in ("open", "high", "low", "close", "volume", "amount"):
        c = cm.get(k)
        col[k] = list(df[c]) if c is not None else [""] * n
    tss = []
    for v in list(df.index):
        d = _norm(v)
        tss.append(d[:14] if len(d) >= 14 else d)
    n = len(tss)
    for k in col:
        if len(col[k]) < n:
            n = len(col[k])
    rows = []
    for i in range(n):
        rows.append([tss[i], col["open"][i], col["high"][i], col["low"][i],
                     col["close"][i], col["volume"][i], col["amount"][i]])
    return tss, rows


def _day_stats(tss):
    day = {}
    for t in tss:
        d = t[:8]
        day[d] = day.get(d, 0) + 1
    bad = 0
    for d in day:
        if day[d] not in (240, 241):
            bad = bad + 1
    return len(day), bad


def _fetch(C, codes):
    return C.get_market_data_ex([], codes, period="1m", start_time=START,
                                end_time=END, count=-1, dividend_type="none",
                                fill_data=False)


def _export(C):
    os.makedirs(OUT, exist_ok=True)
    wtest = False
    try:
        with open(os.path.join(OUT, "WTEST.txt"), "w", encoding="utf-8") as f:
            f.write(BUILD + "\n")
        wtest = os.path.exists(os.path.join(OUT, "WTEST.txt"))
    except BaseException:
        wtest = False
    _log("= DIR_OK " + OUT)
    _log("= WTEST=%s" % wtest)
    if not wtest:
        _log("= ABORT dir not writable")
        return

    rep = []
    rep.append("BUILD " + BUILD)
    rep.append("run_at_local " + time.strftime("%Y-%m-%d %H:%M:%S"))
    rep.append("run_at_utc " + time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()))
    rep.append("ETF %s  START=%s  END=%s" % (ETF, START, END))

    cands = set()

    try:
        names = C.get_sector_list()
    except BaseException as e:
        names = []
        _log("sector_list EXC " + str(e)[:80])
    hit = []
    for n in (names or []):
        try:
            if KW_OPT in str(n):
                hit.append(n)
        except BaseException:
            pass
    _log("= sectors total=%d opt_like=%d" % (len(names or []), len(hit)))
    rep.append("sectors_total %d" % len(names or []))
    for n in hit[:25]:
        rep.append("sector_hit " + str(n))

    seen_sector = set()
    for nm in list(hit) + SECTOR_GUESS:
        if nm in seen_sector:
            continue
        seen_sector.add(nm)
        try:
            lst = C.get_stock_list_in_sector(nm)
        except BaseException as e:
            _log("sector %s EXC %s" % (nm, str(e)[:60]), quiet=True)
            continue
        n = len(lst) if lst else 0
        _log("sector %s n=%d" % (nm, n), quiet=(n == 0))
        rep.append("sector %s n=%d" % (nm, n))
        if n:
            _collect(lst, cands)

    try:
        ud = C.get_option_undl_data()
        sz = len(ud) if hasattr(ud, "__len__") else "?"
        _log("= undl_data type=%s len=%s" % (type(ud).__name__, sz))
        rep.append("undl_data %s len=%s" % (type(ud).__name__, sz))
        if isinstance(ud, dict):
            ks = list(ud.keys())[:15]
            _log("= undl_data keys " + str(ks))
            rep.append("undl_data_keys " + str(ks))
        _collect(ud, cands)
    except BaseException as e:
        _log("undl_data EXC " + str(e)[:80])

    for m in MONTHS:
        for right in ("CALL", "PUT"):
            for u in (ETF, UNDL6):
                try:
                    lst = C.get_option_list(u, m, right)
                except BaseException as e:
                    _log("optlist u=%s m=%s %s EXC %s" % (u, m, right, str(e)[:50]), quiet=True)
                    continue
                n = len(lst) if lst else 0
                if n:
                    _log("= optlist u=%s m=%s %s n=%d e.g. %s"
                         % (u, m, right, n, list(lst)[:2]))
                    rep.append("optlist %s %s %s n=%d" % (u, m, right, n))
                    _collect(lst, cands)
    _log("= candidates raw=%d" % len(cands))
    rep.append("candidates_raw %d" % len(cands))

    kept = []
    seen = set()
    diag = 0
    for c in sorted(cands):
        full = _full(C, c)
        if full in seen:
            continue
        seen.add(full)
        d = _detail(C, full)
        u = _norm(d.get("OptUndlCode", ""))[:6] if d else ""
        if u == UNDL6:
            kept.append((full, d))
        elif diag < 8:
            diag = diag + 1
            _log("DIAG skip %s undl=%s" % (full, u), quiet=True)
    _log("= kept contracts=%d" % len(kept))
    rep.append("contracts %d" % len(kept))

    # ---------------- ETF 1m ----------------
    try:
        data = _fetch(C, [ETF])
        df = data.get(ETF) if isinstance(data, dict) else None
        if df is None or len(df) == 0:
            _log("ETF EMPTY rows=0")
            rep.append("ETF rows 0")
        else:
            p = os.path.join(OUT, "159915_SZ_1m.csv")
            tss, rows = _rows_of(df)
            with open(p, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(["ts", "open", "high", "low", "close", "volume", "amount"])
                for r in rows:
                    w.writerow(r)
            days, bad = _day_stats(tss)
            b = os.path.getsize(p)
            _log("= ETF SAVED rows=%d days=%d bad=%d bytes=%d" % (len(rows), days, bad, b))
            rep.append("ETF rows %d days %d bad_days %d bytes %d first %s last %s"
                       % (len(rows), days, bad, b, tss[0], tss[-1]))
    except BaseException:
        _log("ETF EXC " + traceback.format_exc()[-400:])

    # ---------------- options 1m ----------------
    hdr = ["ts", "code", "open", "high", "low", "close", "volume", "amount"]
    total_rows = 0
    total_bad = 0
    shard = 0
    meta = []
    per_month = {}
    for i0 in range(0, len(kept), 20):
        batch = kept[i0:i0 + 20]
        codes = [c for c, d in batch]
        try:
            data = _fetch(C, codes)
        except BaseException:
            _log("OPT batch %d EXC %s" % (i0, traceback.format_exc()[-200:]))
            continue
        shard = shard + 1
        p = os.path.join(OUT, "opt1m_%02d.csv" % shard)
        wrows = 0
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(hdr)
            for code, d in batch:
                df = data.get(code) if isinstance(data, dict) else None
                if df is None or len(df) == 0:
                    _log("OPT EMPTY " + code, quiet=True)
                    meta.append([code, d.get("optType", ""), d.get("OptExercisePrice", ""),
                                 d.get("ExpireDate", ""), d.get("VolumeMultiple", ""),
                                 d.get("OptUnit", ""), d.get("MarginUnit", ""),
                                 d.get("PriceTick", ""), d.get("OptUndlCode", ""),
                                 0, 0, 0, "", ""])
                    continue
                tss, rows = _rows_of(df)
                for r in rows:
                    r[1] = code
                    w.writerow(r)
                days, bad = _day_stats(tss)
                wrows = wrows + len(rows)
                total_rows = total_rows + len(rows)
                total_bad = total_bad + bad
                exp = str(d.get("ExpireDate", ""))
                mk = exp[:6]
                per_month[mk] = per_month.get(mk, 0) + 1
                meta.append([code, d.get("optType", ""), d.get("OptExercisePrice", ""),
                             exp, d.get("VolumeMultiple", ""), d.get("OptUnit", ""),
                             d.get("MarginUnit", ""), d.get("PriceTick", ""),
                             d.get("OptUndlCode", ""), len(rows), days, bad,
                             tss[0], tss[-1]])
        b = os.path.getsize(p)
        _log("= OPT shard %02d codes=%d rows=%d bytes=%d" % (shard, len(batch), wrows, b))

    cp = os.path.join(OUT, "contracts_all.csv")
    with open(cp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["code", "optType", "strike", "expire", "mult", "optunit",
                    "marginunit", "tick", "undl", "rows", "days", "bad_days",
                    "first_ts", "last_ts"])
        for r in meta:
            w.writerow(r)

    rep.append("OPT total_rows %d shards %d bad_days %d" % (total_rows, shard, total_bad))
    rep.append("OPT contracts_by_expire " + str(sorted(per_month.items())))
    zero = [r[0] for r in meta if r[9] == 0]
    rep.append("OPT zero_row_contracts %d %s" % (len(zero), zero[:10]))
    rep.append("files " + str(sorted(os.listdir(OUT))))

    rp = os.path.join(OUT, "EXPORT_REPORT.txt")
    with open(rp, "w", encoding="utf-8") as f:
        f.write("\n".join([str(x) for x in rep]) + "\n")
    _log("= REPORT SAVED " + rp)
    _log("= EXPORT END")


def init(ContextInfo):
    _log("INIT HIT")


def after_init(ContextInfo):
    if _done["v"]:
        return
    _done["v"] = True
    try:
        _export(ContextInfo)
    except BaseException:
        _log("FATAL " + traceback.format_exc()[-600:])
    _log("DONE")


def handlebar(ContextInfo):
    pass
