#encoding:gbk
# probe_etf_daily_v2.py  --  READ ONLY daily-bar depth probe. No order calls, no trading.
#
# v2 fixes vs v1:
#   1. create OUT_DIR before writing CSVs (v1 failed: pandas does not mkdir parents)
#   2. record full exception text on save failure
#   3. jump threshold by board: 588/589 -> 21%, others -> 11%  (STAR ETF daily limit is 20%)
#   4. dump the actual jump dates with prev close (to tell ex-dividend days apart)
#   5. report back-vs-none first/last close ratio (cumulative dividend factor)
#   6. BUILD auto generated
#
# Output: D:\qmt_export\run_YYYYmmdd_HHMMSS\  (new dir every run, never overwrite)
# Paste whole file into QMT built-in strategy editor, save as GBK/ANSI, then press
# "backtest" on a sub chart (NOT "run"). after_init runs outside the backtest clock.

import os
import time
import traceback

BUILD = time.strftime("%Y%m%d-%H%M%S")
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
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return True
    except Exception:
        return False


def _short_tb():
    tb = traceback.format_exc().replace("\n", " | ").replace("\r", " ")
    if len(tb) > 300:
        tb = tb[:300] + " ..."
    return tb


def _close_col(df):
    for c in ["close", "Close", "CLOSE"]:
        try:
            if c in df.columns:
                return c
        except Exception:
            pass
    return None


def _jump_thr(code):
    # STAR-market ETFs (588xxx / 589xxx) have a 20% daily price limit.
    up = code.upper()
    if up.startswith("588") or up.startswith("589"):
        return 0.21
    return 0.11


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


def _quality(df, col, thr):
    idx = list(df.index)
    vals = list(df[col].values)
    nnull = 0
    nbig = 0
    jumps = []
    prev = None
    for i in range(len(vals)):
        try:
            v = float(vals[i])
        except Exception:
            nnull += 1
            prev = None
            continue
        if v != v or v <= 0.0:
            nnull += 1
            prev = None
            continue
        if prev is not None and prev > 0.0:
            r = v / prev - 1.0
            if abs(r) > thr:
                nbig += 1
                if len(jumps) < 12:
                    jumps.append("%s %.4f->%.4f %+.2f%%" % (str(idx[i])[:10], prev, v, r * 100.0))
        prev = v
    return nnull, nbig, jumps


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


def _ratio(frames, cols, key, which):
    try:
        c0 = cols["none"]
        cn = list(frames["none"][c0].values)
        ck = list(frames[key][c0].values)
        if which == "first":
            a = float(cn[0])
            b = float(ck[0])
        else:
            a = float(cn[-1])
            b = float(ck[-1])
        r = (b / a) if a else 0.0
        return a, b, r
    except Exception:
        return None, None, None


def _export(C):
    for code in CODES:
        _log("FETCH " + code)
        frames = {}
        cols = {}
        thr = _jump_thr(code)
        for dt in DTYPES:
            try:
                data = C.get_market_data_ex(
                    [], [code], period="1d",
                    start_time=START, end_time=END,
                    count=-1, dividend_type=dt,
                    fill_data=False)
            except Exception:
                _log("ERR fetch %s %s" % (code, dt))
                _rep.append("[%s] %s FETCH_EXCEPTION %s" % (code, dt, _short_tb()))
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
            nnull, nbig, jumps = _quality(df, col, thr)
            _log("OK %s %s rows=%d first=%s last=%s null=%d big=%d"
                 % (code, dt, rows, first, last, nnull, nbig))
            _rep.append("[%s] %s rows=%d first=%s last=%s null=%d jump_gt_%dpct=%d"
                        % (code, dt, rows, first, last, nnull, int(thr * 100), nbig))
            yl = sorted(years.keys())
            _rep.append("    years: " + ", ".join("%s:%d" % (y, years[y]) for y in yl))
            if jumps:
                _rep.append("    jumps: " + " ; ".join(jumps))
            path = os.path.join(OUT_DIR, "%s_1d_%s_%s.csv" % (code.replace(".", "_"), dt, BUILD))
            try:
                df.to_csv(path, encoding="utf-8-sig")
                _log("SAVED %s" % path)
            except Exception:
                _log("SAVE_FAIL %s" % path)
                _rep.append("    SAVE_FAIL %s :: %s" % (path, _short_tb()))

        if "none" in frames and "front" in frames:
            c0 = cols["none"]
            n = _diff_rows(frames["none"], frames["front"], c0)
            _rep.append("    adj none_vs_front diff_rows=%d" % n)
        if "none" in frames and "back" in frames:
            c0 = cols["none"]
            n = _diff_rows(frames["none"], frames["back"], c0)
            _rep.append("    adj none_vs_back  diff_rows=%d" % n)

        if "none" in frames and "front" in frames:
            a, b, r = _ratio(frames, cols, "front", "first")
            if a is not None:
                _rep.append("    first_close none=%.4f front=%.4f front_over_none=%.6f" % (a, b, r))
            a, b, r = _ratio(frames, cols, "front", "last")
            if a is not None:
                _rep.append("    last_close  none=%.4f front=%.4f front_over_none=%.6f" % (a, b, r))

        if "none" in frames and "back" in frames:
            a, b, r = _ratio(frames, cols, "back", "first")
            if a is not None:
                _rep.append("    BACK first_close none=%.4f back=%.4f back_over_none=%.6f" % (a, b, r))
            a, b, r = _ratio(frames, cols, "back", "last")
            if a is not None:
                _rep.append("    BACK last_close  none=%.4f back=%.4f back_over_none=%.6f" % (a, b, r))
            # cumulative dividend factor over the whole span
            a1, b1, r1 = _ratio(frames, cols, "back", "last")
            a0, b0, r0 = _ratio(frames, cols, "back", "first")
            if None not in (a0, b0, a1, b1) and a0 and a1:
                none_gain = a1 / a0 - 1.0
                back_gain = b1 / b0 - 1.0
                _rep.append("    cumulative: none_gain=%.2f%%  back_gain=%.2f%%  diff=%.2f pp"
                            % (none_gain * 100, back_gain * 100, (back_gain - none_gain) * 100))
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
    try:
        if not os.path.isdir(OUT_DIR):
            os.makedirs(OUT_DIR)
        _log("DIR_OK " + OUT_DIR)
    except Exception:
        _log("DIR_FAIL " + _short_tb())
    wt = _write_once(os.path.join(OUT_DIR, "_wtest_%s.txt" % BUILD), "ok\n")
    _log("WTEST=%s" % wt)
    _rep.append("BUILD=" + BUILD)
    _rep.append("OUT_DIR=" + OUT_DIR)
    _rep.append("CODES=" + ",".join(CODES))
    _rep.append("RANGE=" + START + " .. " + END)
    _rep.append("WTEST=" + str(wt))
    _rep.append("")
    try:
        _export(ContextInfo)
    except Exception:
        _log("FATAL " + _short_tb())
        _rep.append("FATAL " + _short_tb())
    _rep.append("PROBE END")
    _log("PROBE END")
    _flush()


def init(ContextInfo):
    pass


def handlebar(ContextInfo):
    pass
