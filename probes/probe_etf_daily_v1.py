#encoding:gbk
# probe_etf_daily_v1.py  --  READ ONLY daily-bar depth probe. No order calls, no trading.
# Purpose: find out how deep the LOCAL daily history of A-share ETFs goes, and how
#          big the dividend-adjustment (none/front/back) difference is.
# Output : D:\qmt_export\run_YYYYmmdd_HHMMSS\  (new dir every run, never overwrite)
#          + <code>_1d_<dtype>.csv  +  probe_<BUILD>.log  +  PROBE_REPORT_<BUILD>.txt
# Paste this whole file into the QMT built-in strategy editor, then press
# "backtest" on a chart (NOT "run"). after_init runs outside the backtest clock.

import os
import time
import traceback

BUILD = "20261128-1230"
RUN_DIR = time.strftime("run_%Y%m%d_%H%M%S")
OUT_DIR = os.path.join(r"D:\qmt_export", RUN_DIR)

CODES = ["510050.SH", "510300.SH", "510500.SH", "588000.SH", "588080.SH"]
DTYPES = ["none", "front", "back"]
START = "20050101"
END = "20991231"

_logs = []
_rep = []
_done = {"v": False}


def _log(msg):
    _logs.append(time.strftime("%H:%M:%S ") + str(msg))


def _write_once(path, text):
    # FileIO rule: a path that does not exist yet can be created, an existing one cannot.
    # So every file is written exactly once, at the end.
    try:
        if not os.path.isdir(OUT_DIR):
            os.makedirs(OUT_DIR)
        f = open(path, "w", encoding="utf-8")
        try:
            f.write(text)
        finally:
            f.close()
        return True
    except Exception:
        return False


def _close_col(df):
    for c in ["close", "Close", "CLOSE"]:
        try:
            if c in df.columns:
                return c
        except Exception:
            pass
    return None


def _series_info(df):
    idx = list(df.index)
    rows = len(idx)
    first = str(idx[0])
    last = str(idx[-1])
    years = {}
    for i in idx:
        y = str(i)[:4]
        years[y] = years.get(y, 0) + 1
    return rows, first, last, years


def _quality(df, col):
    nnull = 0
    nbig = 0
    prev = None
    for c in list(df[col].values):
        try:
            v = float(c)
        except Exception:
            nnull += 1
            prev = None
            continue
        if v != v or v <= 0.0:
            nnull += 1
            prev = None
            continue
        if prev is not None and prev > 0.0:
            if abs(v / prev - 1.0) > 0.11:
                nbig += 1
        prev = v
    return nnull, nbig


def _diff_rows(a, b, col):
    n = min(len(a), len(b))
    cnt = 0
    av = list(a[col].values)
    bv = list(b[col].values)
    for i in range(n):
        try:
            if abs(float(av[i]) - float(bv[i])) > 1e-9:
                cnt += 1
        except Exception:
            cnt += 1
    return cnt


def _export(C):
    for code in CODES:
        _log("FETCH " + code)
        frames = {}
        cols = {}
        for dt in DTYPES:
            try:
                data = C.get_market_data_ex(
                    [], [code], period="1d",
                    start_time=START, end_time=END,
                    count=-1, dividend_type=dt,
                    fill_data=False)
            except Exception:
                _log("ERR fetch %s %s" % (code, dt))
                _rep.append("[%s] %s FETCH_EXCEPTION %s" % (code, dt, traceback.format_exc().replace("\n", " | ")))
                continue
            df = None
            try:
                if isinstance(data, dict):
                    df = data.get(code)
            except Exception:
                df = None
            if df is None or len(df) == 0:
                _log("EMPTY %s %s" % (code, dt))
                _rep.append("[%s] %s EMPTY" % (code, dt))
                continue
            col = _close_col(df)
            if col is None:
                _log("NO_CLOSE %s %s" % (code, dt))
                _rep.append("[%s] %s NO_CLOSE_COLUMN columns=%s" % (code, dt, list(df.columns)))
                continue
            frames[dt] = df
            cols[dt] = col
            rows, first, last, years = _series_info(df)
            nnull, nbig = _quality(df, col)
            _log("OK %s %s rows=%d first=%s last=%s null=%d big=%d" % (code, dt, rows, first, last, nnull, nbig))
            _rep.append("[%s] %s rows=%d first=%s last=%s null=%d jump_gt_11pct=%d"
                        % (code, dt, rows, first, last, nnull, nbig))
            yl = sorted(years.keys())
            _rep.append("    years: " + ", ".join("%s:%d" % (y, years[y]) for y in yl))
            path = os.path.join(OUT_DIR, "%s_1d_%s_%s.csv" % (code.replace(".", "_"), dt, BUILD))
            try:
                df.to_csv(path, encoding="utf-8-sig")
                _log("SAVED %s" % path)
            except Exception:
                _log("SAVE_FAIL %s" % path)
                _rep.append("    SAVE_FAIL %s" % path)

        if "none" in frames and "front" in frames:
            c0 = cols["none"]
            n = _diff_rows(frames["none"], frames["front"], c0)
            _rep.append("    adj none_vs_front diff_rows=%d" % n)
        if "none" in frames and "back" in frames:
            c0 = cols["none"]
            n = _diff_rows(frames["none"], frames["back"], c0)
            _rep.append("    adj none_vs_back  diff_rows=%d" % n)

        if "none" in frames and "front" in frames:
            try:
                c0 = cols["none"]
                cn = list(frames["none"][c0].values)
                cf = list(frames["front"][c0].values)
                a0 = float(cn[0]); b0 = float(cf[0])
                a1 = float(cn[-1]); b1 = float(cf[-1])
                r0 = (b0 / a0) if a0 else 0.0
                r1 = (b1 / a1) if a1 else 0.0
                _rep.append("    first_close none=%.4f front=%.4f front_over_none=%.6f" % (a0, b0, r0))
                _rep.append("    last_close  none=%.4f front=%.4f front_over_none=%.6f" % (a1, b1, r1))
            except Exception:
                pass
        _rep.append("")


def _flush():
    ok1 = _write_once(os.path.join(OUT_DIR, "probe_%s.log" % BUILD), "\n".join(_logs) + "\n")
    ok2 = _write_once(os.path.join(OUT_DIR, "PROBE_REPORT_%s.txt" % BUILD), "\n".join(_rep) + "\n")
    print("LOG_WRITTEN=%s REPORT_WRITTEN=%s DIR=%s" % (ok1, ok2, OUT_DIR))


def after_init(ContextInfo):
    if _done["v"]:
        return
    _done["v"] = True
    _log("AFTER_INIT BUILD=%s" % BUILD)
    _rep.append("BUILD=" + BUILD)
    _rep.append("OUT_DIR=" + OUT_DIR)
    _rep.append("CODES=" + ",".join(CODES))
    _rep.append("RANGE=" + START + " .. " + END)
    _rep.append("")
    try:
        _export(ContextInfo)
    except Exception:
        _log("FATAL " + traceback.format_exc())
        _rep.append("FATAL " + traceback.format_exc().replace("\n", " | "))
    _rep.append("PROBE END")
    _log("PROBE END")
    _flush()


def init(ContextInfo):
    pass


def handlebar(ContextInfo):
    pass
