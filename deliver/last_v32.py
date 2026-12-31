# -*- coding: gbk -*-
"""LAST V3.2 跨周期买方期权策略（A 股 ETF 期权 · QMT 内置 Python）

规则来源：Grok Chat 交接的 LAST V3.2 文字规格；对接口径 = 云端本地复现脚本
  scripts/v32_159915_backtest_end1223.py
  （2026-05-01→12-23、pct 档位、159915 ROI 197.27% / 588000 63.03%）

规则（逐条）:
  P1  标的：159915.SZ（要加 588000.SH 只改顶部 SYMBOLS）
  P2  周期：近仓 near = 1/2/3/5 分钟；远仓 far = 8/13/21/34 分钟
      （1m 合成：按交易日内 1m 行的先后顺序每 k 根一桶，尾桶不满也用）
  P3  信号（每个周期独立算；Setup 计数跨交易日延续，交接包口径）:
        B（买 Call）= Low9（Buy Setup 首次到 9）且 close < EMA144 × 0.990
        S（买 Put） = High9（Sell Setup 首次到 9）或 Sell Countdown 13
                      且 close > EMA144 × 1.005
  P4  选档（百分比虚值，取「更远」的那一档）:
        近仓 3%：Call 取 strike ≥ spot×1.03 的第一个；Put 取 ≤ spot×0.97 的最后一个
        远仓 10%：同法；链条到头就夹到端点
  P5  止盈：近仓 +20% / 远仓 +400%（1m 收盘价判定，命中即平 1 张）
  P6  额度：四个桶各自独立 100 张（near_call / near_put / far_call / far_put）
  P7  到期：到期日 15:00 按 ETF 收盘价内在价值结清（202703 → 2027-03-24，本区间不到期）
  P8  资金：初始 50 万；买开手续费 0、卖出 2 元/张；乘数 10000；不设止损
  P9  到期月：MONTH_MODE='fixed' → FIXED_MONTH = '202703'（在售月，1m 自 2026-07-23 起）
      * 202612 已到期：get_option_list / get_option_detail_data 均返回空（2026-12-31 实测），
        且 passorder 被 QMT 撮合层跳过 -> 改用仍在售的 202703
      * 回测请用 fixed：MONTH_MODE='auto' 跟回测时钟走（_ymd_now），会按日切月、
        且候选多为已到期月份（202609 / 202612），拿不到固定的 202703
      * fixed 模式不做 DTE 窗口过滤（MIN/MAX_ENTRY_DTE 只在 auto 选月时生效）；
        202703 在 2026-07-23~12-23 的 DTE 为 244 -> 91，本区间内不会到期结清
  P9b 已到期月份兜底：STATIC_CHAINS 静态合约表（code/strike/expire，仅 159915 202612），
      仅 get_option_list 为空时回落；K 线直传带后缀 code 仍可读（passorder 仍不可用）

时间范围口径（与 deliver/ashare_buy_cp_v1_4.py 对齐的两处，纯时间范围细节）:
  * 区间外（< BT_START 或 > BT_END）提前 return：只推进 TD/EMA 状态，不计 bars、
    不出日终、不开不平、不终局（v1_4 的「区间外只推进 EMA/信号」同款）
  * BT_EOD_HM = 1459（v1_4 口径）：终局在 14:59 bar 触发，不等 15:00 收盘 bar

QMT 跑法:
  * 「模型研究」新建 Python 策略 → 粘贴 deliver/last_v32.py（GBK）→ 主图
    159915.SZ、周期 1m → 右侧「回测参数」时间范围 = 2026-07-23 ~ 2026-12-31 00:00
    （代码里 BT_START / BT_END 也要一致；BT_END 不许超过本地 1m 数据末日）

面板结束时间 00:00 的语义（2027-01-01 实测确认，务必照此对齐）:
  * 面板的时间选择器是「日期 00:00」：结束日 00:00 = 回测时钟停在当天零点
    -> 结束日当天不产生任何 bar，最后一根 bar 是「结束日之前的最后一个交易日」
  * 所以 BT_END 必须写「最后一个真正有 bar 的交易日」，对照表：
        面板结束 2026-12-31 00:00  -> 末根 bar 2026-12-30  -> BT_END = 20261230
        面板结束 2026-12-25 00:00  -> 末根 bar 2026-12-24  -> BT_END = 20261224
        面板结束 2027-01-01 00:00  -> 末根 bar 2026-12-31  -> BT_END = 20261231
  * 写错（把 BT_END 写成面板结束日）的后果：ymd>=BT_END 且 hm>=1459 永不成立、
    is_last_bar() 也不触发 -> 日志跑完停在最后一根 bar、没有终局 [SUM]
  * 每次运行写一个日志 last_v32_<BUILD>_<时间>.log（目录可用 LOG_DIR 改）
  * 本脚本只做回测验证；实盘受 LIVE_CONFIRM 二道锁（默认 0 = 不下单）

撮合（SELF_MATCH，2026-12-31 拍板方案 B = 脚本内自撮合；默认 1）：
  * 202612 已到期时 QMT 取不到「合约乘数和最小变动价位」-> passorder 被撮合层跳过
    （日志 `SZO900074xx获取合约乘数和最小变动价位失败,跳过`），券商撮合不可用；
    改用在售月 202703 后 passorder 恢复可用，可把 SELF_MATCH 置 0 做两口径对照。
  * 只在回测（_BT['on']）生效；实盘路径不变（仍走 passorder + LIVE_CONFIRM）。
"""

# ====================== 0. 运行开关 ======================
BUILD = '20270101-0010'
VERSION_LABEL = 'last_v32'
STRAT_TAG = 'LV32'

BT_ONLY = 0          # 1 = 非回测形态直接停（只允许「模型研究」回测）
LIVE_CONFIRM = 0     # 实盘第二道锁：默认 0 -> 实盘只记意图不下单
LOG_DIR = ''         # 日志目录（空 = 默认用户目录/qmt_export 或当前目录）
USE_ACCOUNT_GATE = 0  # 1 = 额外用 get_trade_detail_data 的可用资金做资金门
                      #     （默认 0：只按脚本内现金账本，与云端复现口径一致）
SELF_MATCH = 1       # 1 = 回测不调 passorder、脚本内自撮合（按 px 直接成交记账）
                     # 0 = 调 QMT passorder 走券商撮合（已到期合约会被 QMT 跳过）
LOG_LEVEL = 1        # 1 = 每键每天一行（降噪）；0 = 只看 force

# ====================== 1. 策略参数（LAST V3.2） ======================
SYMBOLS = ('159915.SZ',)

NEAR_PERIODS = (1, 2, 3, 5)
FAR_PERIODS = (8, 13, 21, 34)
ALL_PERIODS = NEAR_PERIODS + FAR_PERIODS

TD_SETUP_PERIOD = 9
TD_CMP_LEN = 4
TD_CD_LEN = 13
SESSION_SPLIT = 0    # 0 = 交接包口径（Setup 计数跨交易日延续）
                     # 1 = 按交易日切分（次日从 0 重数，生产口径）

EMA_N = 144
EMA_B_MULT = 0.990   # B（买 Call）需 close < EMA144 × 0.990
EMA_S_MULT = 1.005   # S（买 Put）需 close > EMA144 × 1.005

OTM_NEAR_PCT = 3.0
OTM_FAR_PCT = 10.0
TP_NEAR_PCT = 20.0
TP_FAR_PCT = 400.0
CAP_PER_BUCKET = 100
LOTS_PER_SIGNAL = 1

INIT_CASH = 500000.0
FEE_OPEN = 0.0
FEE_CLOSE = 2.0
UNIT = 10000

MONTH_MODE = 'fixed'   # 'fixed' | 'auto'
FIXED_MONTH = '202703'  # 在售月（202612 已到期；1m 自 2026-07-23 起）
TARGET_DTE = 90
MIN_ENTRY_DTE = 30
MAX_ENTRY_DTE = 135
QUARTER_MONTHS = (3, 6, 9, 12)

BT_START = 20260723   # = 202703 期权 1m 数据起点
BT_END = 20261230     # = 最后一个有 bar 的交易日；面板结束时间设为次日 00:00（见文件头对照表）
BT_EOD_HM = 1459      # 1459 = v1_4 口径：终局在 14:59 bar 触发（不等 15:00 bar）

WARMUP_BARS = 20000    # 首次 handlebar 回放的历史 1m 根基数（给 TD/EMA 预热）
EXPIRE_SETTLE_MODE = 1
EXPIRE_SETTLE_HM = 1500

ACCOUNT_TYPE = 'STOCK_OPTION'
ACCOUNT_FALLBACK = ''

BUCKETS = ('near_call', 'near_put', 'far_call', 'far_put')


# ====================== 2. 状态 ======================
class _S(object):
    pass


S = _S()
_BT = {'on': False, 'ymd': 0, 'hm': 0, 'closed': 0}
_PRN = {}


def _reset_state():
    S.logf = None
    S.logpath = ''
    S.acct = ''
    S.acct_type = ACCOUNT_TYPE
    S.blocked = 0
    S.sm_logged = 0
    S.cash = INIT_CASH
    S.lots = []            # 每一张一笔: dict(bucket,right,code,k,avg,qty,mult,tp,exp,undl,period,...)
    S.td = {}              # (undl, period) -> 增量 TD 状态
    S.warm = {}            # undl -> 1
    S.last_t = {}          # undl -> t14（已处理到哪根 1m bar）
    S.chain_cache = {}
    S.strike_cache = {}
    S.month_cache = {}
    S.spot_cache = {}
    S.spot_u = {}
    S.st = {'bars': 0, 'days': 0, 'first_bar': 0, 'last_bar': 0,
            'realized': 0.0, 'fee': 0.0, 'premium': 0.0,
            'sig_b': 0, 'sig_s': 0, 'open': 0,
            'tp_n': 0, 'exp_n': 0, 'fail': 0}
    S.stats = {}
    S.day = 0
    S.day_reported = 0
    S.day_open = 0
    S.day_tp = 0
    S.day_real = 0.0
    S.day_prem = 0.0
    S.fail_streak = 0
    S.fail_logged = 0
    S.live_key = ''
    S.period_warned = 0


def _stat_new():
    return {'sig': 0, 'open': 0, 'tp': 0, 'tp_pnl': 0.0, 'exp': 0, 'exp_pnl': 0.0,
            'cap': 0, 'cash': 0, 'nopick': 0, 'px0': 0, 'fail': 0,
            'premium': 0.0}


def _bstat(bucket):
    d = S.stats.get(bucket)
    if d is None:
        d = _stat_new()
        S.stats[bucket] = d
    return d


# ====================== 3. 基础工具 ======================
def _gv(obj, name, default=None):
    try:
        return getattr(obj, name, default)
    except BaseException:
        return default


def _g(name, default=None):
    v = globals().get(name)
    return default if v is None else v


def _i(v, d=0):
    try:
        return int(v)
    except BaseException:
        return d


def _f(v, d=0.0):
    try:
        if v is None or v == '':
            return d
        return float(v)
    except BaseException:
        return d


def _now():
    import time
    return time.localtime()


def _norm_code(code, exch=''):
    """期权代码补齐市场后缀：10012448 -> 10012448.SHO（沪）/ .SZO（深）"""
    c = str(code or '').strip()
    if not c:
        return ''
    if '.' in c:
        return c
    if not (c.isdigit() and len(c) == 8):
        return c
    if exch:
        return c + ('.SHO' if exch == 'SH' else '.SZO')
    # 无 exch 提示时按 QMT 期权代码前缀：沪市 1001xxxx，深市 9xxxxxxx
    if c.startswith('100'):
        return c + '.SHO'
    return c + '.SZO'


def _undl_exch(undl):
    u = str(undl or '').upper()
    if u.endswith('.SH'):
        return 'SH'
    if u.endswith('.SZ'):
        return 'SZ'
    if u.startswith('5') or u.startswith('6'):
        return 'SH'
    return 'SZ'


def _safe(tag, fn, *a):
    try:
        return fn(*a)
    except BaseException as e:
        _log(tag, '%s: %s' % (type(e).__name__, str(e)[:80]),
             key=tag + 'E', force=True)
        return None


def _days_from_civil(y, m, d):
    y -= 1 if m <= 2 else 0
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _dte(exp_ymd, today_ymd=0):
    """到期日(YYYYMMDD) 距今日的自然日数；解析失败返回 -1"""
    try:
        ey = int(exp_ymd) // 10000
        em = (int(exp_ymd) // 100) % 100
        ed = int(exp_ymd) % 100
        t = today_ymd or _ymd_now()
        ty, tm, td = t // 10000, (t // 100) % 100, t % 100
        return _days_from_civil(ey, em, ed) - _days_from_civil(ty, tm, td)
    except BaseException:
        return -1


def _ymd_now():
    if _BT['on'] and _BT['ymd'] > 0:
        return _BT['ymd']
    t = _now()
    return t.tm_year * 10000 + t.tm_mon * 100 + t.tm_mday


def _hhmm_now():
    if _BT['on']:
        return _BT['hm']
    t = _now()
    return t.tm_hour * 100 + t.tm_min


def _in_session():
    hm = _hhmm_now()
    return (930 <= hm <= 1130) or (1300 <= hm <= 1500)


def _bar_str(t14):
    v = str(t14 or '')
    if len(v) < 12 or not v[:12].isdigit():
        return v
    return '%s-%s-%s %s:%s' % (v[:4], v[4:6], v[6:8], v[8:10], v[10:12])


# ====================== 4. 日志 ======================
def _open_log():
    import os
    cands = []
    if LOG_DIR:
        cands.append(LOG_DIR)
    for k in ('USERPROFILE', 'TEMP', 'TMP'):
        v = os.environ.get(k)
        if v:
            cands.append(os.path.join(v, 'qmt_export'))
    cands.append(os.getcwd())
    for d in cands:
        try:
            if not os.path.isdir(d):
                os.makedirs(d)
            t = _now()
            fn = os.path.join(d, 'last_v32_%s_%04d%02d%02d_%02d%02d%02d.log' % (
                BUILD.replace('-', ''), t.tm_year, t.tm_mon, t.tm_mday,
                t.tm_hour, t.tm_min, t.tm_sec))
            f = open(fn, 'w')
            S.logpath = fn
            return f
        except BaseException:
            continue
    return None


def _log(tag, msg, key='', force=False):
    """降噪：同 key 每天 1 行（LOG_LEVEL=1）；force 一律打"""
    line = '[%s][%s] %s' % (STRAT_TAG, tag, msg)
    if not force:
        if LOG_LEVEL <= 0:
            return
        k = (key or (tag + '|' + msg[:40]), _ymd_now())
        if k in _PRN:
            return
        _PRN[k] = 1
    try:
        print(line)
    except BaseException:
        pass
    if S.logf is not None:
        try:
            S.logf.write(line + '\r\n')
            S.logf.flush()
        except BaseException:
            pass


# ====================== 5. 取数层 ======================
def _bars_multi(C, codes, period, count):
    """批量取 K 线 -> {code: [{'t','o','h','l','c','v'}]}，升序

    回测必须限定 end_time，否则 QMT 返回「到最新为止」的最近 count 根 = 未来数据。
    """
    out = {}
    codes = [_norm_code(c) for c in (codes or [])]
    if not codes:
        return out
    end_t = ''
    cur12 = ''
    if _BT['on'] and _BT['ymd'] > 0:
        cur12 = '%08d%04d' % (_BT['ymd'], _BT['hm'])
        end_t = cur12 + '00'
    d = _safe('BARS', C.get_market_data_ex,
              ['open', 'high', 'low', 'close', 'volume'], codes, period,
              '', end_t, count, 'none', True, True)
    if not isinstance(d, dict):
        return out
    for code in codes:
        df = d.get(code)
        if df is None:
            out[code] = []
            continue
        try:
            idx = list(df.index)
            cols = list(df.columns)
            ci = cols.index('close') if 'close' in cols else 0
            oi = cols.index('open') if 'open' in cols else ci
            hi = cols.index('high') if 'high' in cols else ci
            li = cols.index('low') if 'low' in cols else ci
            vi = cols.index('volume') if 'volume' in cols else -1
            vals = list(df.values)
            rows = []
            for k in range(len(idx)):
                row = vals[k]
                cc = _f(row[ci])
                if cc != cc:            # NaN 行直接丢（不参与 TD / EMA）
                    continue
                rows.append({
                    't': str(idx[k]),
                    'o': _f(row[oi], cc), 'h': _f(row[hi], cc),
                    'l': _f(row[li], cc), 'c': cc,
                    'v': _f(row[vi]) if vi >= 0 else 0.0,
                })
            if cur12:
                keep = []
                for b in rows:
                    t = str(b.get('t') or '')
                    if len(t) >= 12 and t[:12].isdigit() and t[:12] > cur12:
                        continue
                    keep.append(b)
                rows = keep
            out[code] = rows
        except BaseException as e:
            _log('BARS', 'parse fail %s %s' % (code, type(e).__name__),
                 key='BX' + code, force=True)
            out[code] = []
    return out


def _bars(C, code, period, count):
    return _bars_multi(C, [code], period, count).get(_norm_code(code), [])


def _last_px_map(C, codes):
    """批量最新价：回测取该 bar 收盘；实盘优先 tick last"""
    out = {}
    codes = [_norm_code(c) for c in (codes or [])]
    if not codes:
        return out
    if not _BT['on']:
        fn = globals().get('get_full_tick')
        t = _safe('TICK', fn, list(codes)) if fn else None
        if isinstance(t, dict):
            for code, v in t.items():
                if isinstance(v, dict):
                    px = _f(v.get('lastPrice'))
                    if px > 0:
                        out[_norm_code(code)] = px
    rest = [c for c in codes if c not in out]
    if rest:
        bs = _bars_multi(C, rest, '1m', 2)
        for code, rows in bs.items():
            if rows:
                out[code] = _f(rows[-1]['c'])
    return out


def _spot_now(C, undl):
    v = _f(S.spot_u.get(undl, 0.0))
    if v > 0:
        return v
    rows = _bars(C, undl, '1m', 2)
    if not rows:
        return 0.0
    return _f(rows[-1]['c'])


def _cur_bar(C, u):
    """当前可用的最后一根已收盘 1m bar（回测 = rows[-1]；实盘丢掉进行中的那根）"""
    rows = _bars(C, u, '1m', 2)
    if not rows:
        return None
    if not _BT['on']:
        rows = rows[:-1]
        if not rows:
            return None
    return rows[-1]


def _t14(bar):
    return str(bar.get('t') or '')[:14]


# 已到期月份静态合约表（fallback）
#   来源 = QMT 导出 contracts_all.csv（run_20261223_203035_p2multi）的 159915.SZ 202612 全部 78 个合约
#   实测（2026-12-31 探针 probes/probe_expired_v1.py）：合约下架后
#     get_option_list(202612) -> 空；get_option_detail_data(code) -> 空
#     但 get_market_data_ex(['1m'], [完整带后缀 code]) 仍可读（90008459.SZO：9158 根，
#     末尾 20261223 15:00，到期日 241 根）—— 无后缀代码取不到（必须 .SZO/.SHO）
#   => 下架月份由本表提供 code/right/strike/expire，K 线仍由 get_market_data_ex 直取。
STATIC_CHAINS = {
    ('159915.SZ', '202612'): {
        'expire': 20261223,
        'C': [
        ('90008643.SZO', 2), ('90008549.SZO', 2.05), ('90008533.SZO', 2.1),
        ('90008517.SZO', 2.15), ('90008497.SZO', 2.2), ('90008459.SZO', 2.25),
        ('90008460.SZO', 2.3), ('90008347.SZO', 2.35), ('90008319.SZO', 2.4),
        ('90008320.SZO', 2.45), ('90008291.SZO', 2.5), ('90008283.SZO', 2.55),
        ('90008239.SZO', 2.6), ('90008240.SZO', 2.65), ('90008219.SZO', 2.7),
        ('90008195.SZO', 2.75), ('90008179.SZO', 2.8), ('90008167.SZO', 2.85),
        ('90008139.SZO', 2.9), ('90007933.SZO', 2.95), ('90007917.SZO', 3),
        ('90007815.SZO', 3.1), ('90007485.SZO', 3.2), ('90007481.SZO', 3.3),
        ('90007411.SZO', 3.4), ('90007412.SZO', 3.5), ('90007413.SZO', 3.6),
        ('90007414.SZO', 3.7), ('90007415.SZO', 3.8), ('90007416.SZO', 3.9),
        ('90007417.SZO', 4), ('90007418.SZO', 4.1), ('90007419.SZO', 4.2),
        ('90007505.SZO', 4.3), ('90007529.SZO', 4.4), ('90007545.SZO', 4.5),
        ('90007649.SZO', 4.6), ('90007659.SZO', 4.7), ('90007675.SZO', 4.8),
        ],
        'P': [
        ('90008644.SZO', 2), ('90008550.SZO', 2.05), ('90008534.SZO', 2.1),
        ('90008518.SZO', 2.15), ('90008498.SZO', 2.2), ('90008461.SZO', 2.25),
        ('90008462.SZO', 2.3), ('90008348.SZO', 2.35), ('90008321.SZO', 2.4),
        ('90008322.SZO', 2.45), ('90008292.SZO', 2.5), ('90008284.SZO', 2.55),
        ('90008241.SZO', 2.6), ('90008242.SZO', 2.65), ('90008220.SZO', 2.7),
        ('90008196.SZO', 2.75), ('90008180.SZO', 2.8), ('90008168.SZO', 2.85),
        ('90008140.SZO', 2.9), ('90007934.SZO', 2.95), ('90007918.SZO', 3),
        ('90007816.SZO', 3.1), ('90007486.SZO', 3.2), ('90007482.SZO', 3.3),
        ('90007420.SZO', 3.4), ('90007421.SZO', 3.5), ('90007422.SZO', 3.6),
        ('90007423.SZO', 3.7), ('90007424.SZO', 3.8), ('90007425.SZO', 3.9),
        ('90007426.SZO', 4), ('90007427.SZO', 4.1), ('90007428.SZO', 4.2),
        ('90007506.SZO', 4.3), ('90007530.SZO', 4.4), ('90007546.SZO', 4.5),
        ('90007650.SZO', 4.6), ('90007660.SZO', 4.7), ('90007676.SZO', 4.8),
        ],
    },
}


# ====================== 6. 合约 / 选档 ======================
def _opt_right(d):
    t = str(d.get('OptType') or '').strip().upper()
    if t.startswith('C'):
        return 'C'
    if t.startswith('P'):
        return 'P'
    code = str(d.get('InstrumentID') or '').upper()
    if code.endswith('C') or '-C' in code:
        return 'C'
    if code.endswith('P') or '-P' in code:
        return 'P'
    return ''


def _static_chain(undl, month):
    """已到期月份 fallback：get_option_list / get_option_detail_data 对下架合约都返回空，
    但 get_market_data_ex 直传完整 code 仍可读 1m（2026-12-31 探针实证）。
    静态表提供 code/right/strike/expire，K 线照常由 _bars_multi 取。"""
    e = STATIC_CHAINS.get((undl, month))
    if not e:
        return None
    out = {'C': [], 'P': []}
    exp = int(e['expire'])
    for side in ('C', 'P'):
        for code, k in e[side]:
            d = {'InstrumentID': code, 'OptType': side,
                 'OptExercisePrice': k, 'ExpireDate': exp}
            out[side].append((code, d))
    return out


def _chain(C, undl, month):
    key = (undl, month)
    c = S.chain_cache.get(key)
    if c is not None:
        return c
    def _olist(right):
        lst = _safe('CHAIN', C.get_option_list, undl, month, right, True) or []
        if not lst:
            # 已到期月份 isavailable=True 可能返回空 -> 退回 False 再试
            lst = _safe('CHAIN', C.get_option_list, undl, month, right, False) or []
        return list(lst)

    lp = _olist('P')
    lc = _olist('C')
    sp = set([str(x) for x in lp])
    sc = set([str(x) for x in lc])
    empty = {'C': [], 'P': []}
    if not sp and not sc:
        st = _static_chain(undl, month)
        if st is not None:
            _log('CHAIN', 'STATIC %s %s n=%d/%d（get_option_list 空 -> 静态合约表 fallback）' % (
                undl, month, len(st['C']), len(st['P'])),
                key='CS' + undl + month, force=True)
            S.chain_cache[key] = st
            return st
        _log('CHAIN', 'FAIL 空链 %s %s（get_option_list 无返回：换月错 / 本地无数据 / 当月已下架，'
                      '且静态合约表无此月份）' % (undl, month), key='CE' + undl + month, force=True)
        S.chain_cache[key] = empty
        return empty
    if sp == sc:
        _log('CHAIN', 'FAIL-CLOSED %s %s opttype 过滤无效（P==C 共 %d）' % (
            undl, month, len(sp)), key='CF' + undl + month, force=True)
        S.chain_cache[key] = empty
        return empty
    out = {'C': [], 'P': []}
    exch = _undl_exch(undl)
    for side, lst in (('P', sp), ('C', sc)):
        for code in list(lst):
            code = _norm_code(str(code), exch)
            d = _safe('DETAIL', C.get_option_detail_data, code)
            if not isinstance(d, dict):
                continue
            r = _opt_right(d)
            if r and r != side:
                continue
            out[side].append((code, d))
    S.chain_cache[key] = out
    return out


def _strikes(C, undl, month, right):
    key = (undl, month, right)
    c = S.strike_cache.get(key)
    if c is not None:
        return c
    ch = _chain(C, undl, month)
    rows = []
    for code, d in ch[right]:
        k = _f(d.get('OptExercisePrice', 0))
        if k > 0:
            rows.append({'code': code, 'k': k, 'd': d})
    rows.sort(key=lambda x: x['k'])
    S.strike_cache[key] = rows
    return rows


def _month_now(C, undl):
    """到期月：fixed -> FIXED_MONTH；auto -> 季月里 DTE 最接近 TARGET_DTE"""
    if MONTH_MODE != 'auto':
        return FIXED_MONTH
    k = (undl, _ymd_now())
    hit = S.month_cache.get(k)
    if hit is not None:
        return hit[0]
    today = _ymd_now()
    best = None
    for i in range(8):
        y, m = today // 10000, (today // 100) % 100
        mm = m + i
        yy = y + (mm - 1) // 12
        mm = (mm - 1) % 12 + 1
        ym = '%04d%02d' % (yy, mm)
        if int(ym[4:6]) not in QUARTER_MONTHS:
            continue
        ch = _chain(C, undl, ym)
        if not ch['C']:
            continue
        exp = _f(ch['C'][0][1].get('ExpireDate'))
        dte = _dte(exp, today)
        if dte < MIN_ENTRY_DTE or dte > MAX_ENTRY_DTE:
            continue
        sc = abs(dte - TARGET_DTE)
        if best is None or sc < best[0]:
            best = (sc, ym, dte)
    if best is None:
        S.month_cache[k] = (None, 0)
        return None
    prev = S.month_cache.get((undl, 'cur'))
    if prev and prev[0] != best[1]:
        _log('MONTH', '%s 换月 %s -> %s (DTE %d)' % (undl, prev[0], best[1], best[2]),
             force=True)
    S.month_cache[(undl, 'cur')] = (best[1], best[2])
    S.month_cache[k] = (best[1], best[2])
    return best[1]


def _pick_pct(rows, right, spot, otm_pct):
    """百分比虚值（取更远那一档）：Call 取 strike>=spot*(1+p) 的第一个；
    Put 取 strike<=spot*(1-p) 的最后一个；越界夹到端点（返回 clamped 标记）"""
    if not rows or spot <= 0:
        return None
    n = len(rows)
    if right == 'C':
        tgt = spot * (1.0 + otm_pct / 100.0)
        lo, hi = 0, n
        while lo < hi:
            mid = (lo + hi) // 2
            if rows[mid]['k'] < tgt:
                lo = mid + 1
            else:
                hi = mid
        j = lo
        clamped = 0
        if j >= n:
            j = n - 1
            clamped = 1
    else:
        tgt = spot * (1.0 - otm_pct / 100.0)
        lo, hi = 0, n
        while lo < hi:
            mid = (lo + hi) // 2
            if rows[mid]['k'] <= tgt:
                lo = mid + 1
            else:
                hi = mid
        j = lo - 1
        clamped = 0
        if j < 0:
            j = 0
            clamped = -1
    r = dict(rows[j])
    r['clamped'] = clamped
    return r


# ====================== 7. TD 增量状态机（LAST V3.2） ======================
def _tdst(undl, p):
    st = S.td.get((undl, p))
    if st is None:
        st = {
            'day': 0, 'pos': -1,
            'bo': 0.0, 'bh': 0.0, 'bl': 0.0, 'bc': 0.0,
            'cl': [], 'hs': [], 'ls': [],
            'b': 0, 's': 0, 'b_act': False, 's_act': False,
            'bcnt': 0, 'scnt': 0,
            'ema': 0.0, 'ema_n': 0, 'bt': '',
        }
        S.td[(undl, p)] = st
    return st


def _ema_step(st, c):
    a = 2.0 / (EMA_N + 1.0)
    if st['ema_n'] == 0:
        st['ema'] = c
    else:
        st['ema'] = st['ema'] * (1.0 - a) + c * a
    st['ema_n'] += 1
    return st['ema']


def _td_step(st, c, h, l):
    """把一个「桶」喂给 TD 状态机（与云端 td_engine_counts 同语义）"""
    res = {'low9': False, 'high9': False, 'cd13': False}
    cl = st['cl']
    hs = st['hs']
    ls = st['ls']
    if len(cl) >= TD_CMP_LEN:
        c4 = cl[-TD_CMP_LEN]
        if c < c4:
            st['b'] += 1
        else:
            st['b'] = 0
        if c > c4:
            st['s'] += 1
        else:
            st['s'] = 0
        if st['b'] == TD_SETUP_PERIOD:
            st['b_act'] = True
            st['bcnt'] = 0
            res['low9'] = True
        if st['s'] == TD_SETUP_PERIOD:
            st['s_act'] = True
            st['scnt'] = 0
            res['high9'] = True
        if st['b_act']:
            if len(ls) >= 2 and c <= ls[-2]:
                st['bcnt'] += 1
            if st['bcnt'] >= TD_CD_LEN:
                st['b_act'] = False
        if st['s_act']:
            if len(hs) >= 2 and c >= hs[-2]:
                st['scnt'] += 1
            if st['scnt'] >= TD_CD_LEN:
                st['s_act'] = False
                res['cd13'] = True
    cl.append(c)
    if len(cl) > TD_CMP_LEN:
        del cl[0]
    hs.append(h)
    if len(hs) > 2:
        del hs[0]
    ls.append(l)
    if len(ls) > 2:
        del ls[0]
    res['ema'] = _ema_step(st, c)
    res['c'] = c
    return res


def _feed_bar(undl, t14, o, h, l, c, emit=True):
    """一根 1m bar 进来：更新该标的 8 个周期桶，桶满则跑 TD 并返回信号

    返回 [(period, 'B'|'S'), ...]（emit=False 时只推进状态、返回空）
    """
    if len(t14) < 12 or not t14[:12].isdigit():
        return []
    day = int(t14[:8])
    hm = int(t14[8:12])
    is_last = hm >= 1500
    sigs = []
    for p in ALL_PERIODS:
        st = _tdst(undl, p)
        if day != st['day']:
            st['day'] = day
            st['pos'] = 0
            if SESSION_SPLIT:
                st['b'] = 0
                st['s'] = 0
                st['b_act'] = False
                st['s_act'] = False
                st['bcnt'] = 0
                st['scnt'] = 0
                st['cl'] = []
                st['hs'] = []
                st['ls'] = []
        else:
            st['pos'] += 1
        pos = st['pos']
        if pos % p == 0:
            st['bo'] = o
            st['bh'] = h
            st['bl'] = l
            st['bc'] = c
        else:
            if h > st['bh']:
                st['bh'] = h
            if l < st['bl']:
                st['bl'] = l
            st['bc'] = c
        complete = (pos % p == p - 1) or is_last
        if not complete:
            continue
        r = _td_step(st, st['bc'], st['bh'], st['bl'])
        st['bt'] = t14
        if not emit:
            continue
        if r['low9'] and r['c'] < r['ema'] * EMA_B_MULT:
            sigs.append((p, 'B'))
        if (r['high9'] or r['cd13']) and r['c'] > r['ema'] * EMA_S_MULT:
            sigs.append((p, 'S'))
    return sigs


# ====================== 8. 桶 / 账本 ======================
def _bucket_of(period, kind):
    near = period in NEAR_PERIODS
    if kind == 'B':
        return 'near_call' if near else 'far_call'
    return 'near_put' if near else 'far_put'


def _tier_of(bucket):
    return 'near' if bucket.startswith('near') else 'far'


def _otm_of(bucket):
    return OTM_NEAR_PCT if _tier_of(bucket) == 'near' else OTM_FAR_PCT


def _tp_of(bucket):
    return TP_NEAR_PCT if _tier_of(bucket) == 'near' else TP_FAR_PCT


def _open_lots_of(bucket):
    n = 0
    for l in S.lots:
        if l['bucket'] == bucket:
            n += 1
    return n


def _unreal(C, pxmap=None):
    if not S.lots:
        return 0.0
    if pxmap is None:
        pxmap = _last_px_map(C, sorted(set([l['code'] for l in S.lots])))
    u = 0.0
    for l in S.lots:
        p = _f(pxmap.get(l['code'], 0.0))
        if p <= 0:
            p = l['avg']
        u += (p - l['avg']) * l['mult'] * l['qty']
    return u


def _close_lot(lot, px, reason, fee=True):
    qty = lot['qty']
    mult = lot['mult']
    fee_amt = (FEE_CLOSE * qty) if fee else 0.0
    pnl = (px - lot['avg']) * mult * qty - fee_amt
    S.cash += px * mult * qty - fee_amt
    S.st['realized'] += pnl
    S.st['fee'] += fee_amt
    bs = _bstat(lot['bucket'])
    if reason == 'tp':
        bs['tp'] += 1
        bs['tp_pnl'] += pnl
        S.st['tp_n'] += 1
        S.day_tp += 1
    else:
        bs['exp'] += 1
        bs['exp_pnl'] += pnl
        S.st['exp_n'] += 1
    S.day_real += pnl
    return pnl


# ====================== 9. 交易层 ======================
def _passorder(C, op, code, lots, px, remark):
    """统一 passorder 出口（8 参数简版：opType, orderType, accountID, orderCode,
    prType, price, volume, C）；实盘受 LIVE_CONFIRM 二道锁

    SELF_MATCH=1 且回测 -> 脚本内自撮合：不调 passorder，直接按 px 成交（返回 1）"""
    if _BT['on'] and _i(_g('SELF_MATCH', SELF_MATCH)):
        if not S.sm_logged:
            S.sm_logged = 1
            _log('FILL', '脚本内自撮合（回测不调 passorder）：按当前 1m 收盘价 px 直接成交'
                        '并脚本内记账', force=True)
        return 1
    if not _BT['on'] and not _i(_g('LIVE_CONFIRM', LIVE_CONFIRM)):
        _log('ORDER', '实盘未确认（LIVE_CONFIRM=0）-> 只记意图 %s %s x%d @%.4f' % (
            op, code, lots, px), key='LC' + code, force=True)
        return 0
    fn = globals().get('passorder')
    if fn is None:
        _log('ORDER', 'passorder 不可用', force=True)
        return 0
    try:
        fn(op, 1101, S.acct, code, 11, float(px), int(lots), C)
        return 1
    except BaseException as e:
        _log('ORDER', 'passorder 异常 %s: %s' % (type(e).__name__, str(e)[:120]),
             force=True)
        return 0


def _avail(C):
    """账号可用资金（查询失败返回 -1 = 不参与资金门）"""
    fn = globals().get('get_trade_detail_data')
    if fn is None:
        return -1.0
    for tp in (S.acct_type or 'STOCK_OPTION', 'STOCK'):
        d = _safe('CASH', fn, S.acct, tp, 'account')
        if not isinstance(d, list) or not d:
            continue
        for a in d:
            v = _f(_gv(a, 'm_dAvailable', None), None)
            if v is not None:
                return v
    return -1.0


def _can_trade(C):
    if not _BT['on']:
        return _in_session()
    return True


# ====================== 10. 开仓 / 出场 ======================
def _try_open(C, undl, period, kind, bar_t14):
    bucket = _bucket_of(period, kind)
    bs = _bstat(bucket)
    bs['sig'] += 1
    if kind == 'B':
        S.st['sig_b'] += 1
    else:
        S.st['sig_s'] += 1
    right = 'C' if kind == 'B' else 'P'
    if _open_lots_of(bucket) >= CAP_PER_BUCKET:
        bs['cap'] += 1
        _log('SKIP', '%s %s 桶已满 %d/%d -> 跳过 %s 信号' % (
            undl, bucket, _open_lots_of(bucket), CAP_PER_BUCKET, period),
            key='CAP' + bucket + str(S.day), force=False)
        return 0
    spot = _spot_now(C, undl)
    if spot <= 0:
        bs['nopick'] += 1
        return 0
    month = _month_now(C, undl)
    if not month:
        bs['nopick'] += 1
        return 0
    rows = _strikes(C, undl, month, right)
    pick = _pick_pct(rows, right, spot, _otm_of(bucket))
    if pick is None:
        bs['nopick'] += 1
        _log('SKIP', '%s %s %s 无合约可选（month=%s spot=%.4f）' % (
            undl, bucket, right, month, spot), key='NP' + bucket + str(S.day),
            force=False)
        return 0
    code = pick['code']
    k = pick['k']
    px = _f(_last_px_map(C, [code]).get(_norm_code(code), 0.0))
    if px <= 0:
        bs['px0'] += 1
        _log('SKIP', '%s %s %s 无报价（%s K=%.4f）' % (
            undl, bucket, code, month, k), key='PX0' + code + str(S.day),
            force=False)
        return 0
    mult = UNIT
    qty = LOTS_PER_SIGNAL
    cost = px * mult * qty + FEE_OPEN * qty
    if S.cash < cost:
        bs['cash'] += 1
        _log('SKIP', '%s %s 现金不足 需 %.2f 余 %.2f' % (
            undl, bucket, cost, S.cash), key='CASH' + bucket + str(S.day),
            force=False)
        return 0
    if USE_ACCOUNT_GATE:
        av = _avail(C)
        if av >= 0 and av < cost:
            bs['cash'] += 1
            _log('SKIP', '%s %s 账户可用 %.2f < %.2f' % (undl, bucket, av, cost),
                 key='CASH2' + bucket + str(S.day), force=False)
            return 0
    okp = _passorder(C, 50, code, qty, px, 'v32open')
    if not okp:
        bs['fail'] += 1
        S.st['fail'] += 1
        S.fail_streak += 1
        return 0
    exp = _f(pick['d'].get('ExpireDate'))
    lot = {'bucket': bucket, 'tier': _tier_of(bucket), 'right': right,
           'code': _norm_code(code), 'k': k, 'avg': px, 'qty': qty, 'mult': mult,
           'tp': _tp_of(bucket), 'exp': exp, 'undl': undl,
           'period': period, 'open_t': bar_t14, 'open_ymd': _ymd_now(),
           'open_hm': _hhmm_now(), 'open_spot': spot, 'clamped': pick['clamped']}
    S.lots.append(lot)
    S.cash -= cost
    S.st['premium'] += cost
    S.st['open'] += 1
    S.day_open += 1
    S.day_prem += cost
    bs['open'] += 1
    bs['premium'] += cost
    _log('OPEN', '%s %s %s %s K=%.4f px=%.4f cost=%.2f spot=%.4f 桶内=%d/%d%s' % (
        undl, bucket, code, right, k, px, cost, spot,
        _open_lots_of(bucket), CAP_PER_BUCKET,
        ('' if pick['clamped'] == 0 else ' [clamped %+d]' % pick['clamped'])),
        force=True)
    return 1


def _do_exits(C):
    if not S.lots:
        return
    codes = sorted(set([l['code'] for l in S.lots]))
    pxmap = _last_px_map(C, codes)
    keep = []
    ymd = _ymd_now()
    hm = _hhmm_now()
    for lot in S.lots:
        code = lot['code']
        px = _f(pxmap.get(code, 0.0))
        dte = _dte(lot['exp'], ymd)
        # --- 到期结清（到期日 15:00 用 ETF 收盘价内在价值）---
        if dte <= 0 and (EXPIRE_SETTLE_MODE <= 0 or dte < 0
                         or hm >= EXPIRE_SETTLE_HM):
            sp = _spot_now(C, lot['undl'])
            if sp > 0:
                settle = max(0.0, sp - lot['k']) if lot['right'] == 'C' \
                    else max(0.0, lot['k'] - sp)
                pnl = _close_lot(lot, settle, 'expire')
                _log('EXPIRE', '%s %s %s K=%.4f 结算价=%.4f 结算=%.4f pnl=%.2f' % (
                    lot['undl'], lot['bucket'], code, lot['k'], sp, settle, pnl),
                    force=True)
                continue
        # --- 止盈 ---
        if px > 0 and lot['avg'] > 0:
            gain = (px - lot['avg']) / lot['avg'] * 100.0
            if gain + 1e-9 >= lot['tp']:
                okp = _passorder(C, 51, code, lot['qty'], px, 'v32tp')
                if okp:
                    pnl = _close_lot(lot, px, 'tp')
                    _log('TP', '%s %s %s K=%.4f 成本=%.4f 平=%.4f 涨%.1f%% >= %.1f%% pnl=%.2f' % (
                        lot['undl'], lot['bucket'], code, lot['k'], lot['avg'],
                        px, gain, lot['tp'], pnl), force=True)
                    continue
                else:
                    S.st['fail'] += 1
        keep.append(lot)
    S.lots = keep


# ====================== 11. 报表 ======================
def _day_summary(C, d):
    if S.day_reported == d:
        return
    S.day_reported = d
    S.st['days'] += 1
    try:
        u = _unreal(C)
    except BaseException:
        u = 0.0
    _log('DAY', '日终 %d | 持仓 %d 张 (nc%d np%d fc%d fp%d) | 已实现 %+.1f 浮动 %+.1f 合计 %+.1f | 当日开 %d 平 %d' % (
        d, len(S.lots),
        _open_lots_of('near_call'), _open_lots_of('near_put'),
        _open_lots_of('far_call'), _open_lots_of('far_put'),
        S.st['realized'], u, S.st['realized'] + u,
        S.day_open, S.day_tp), force=True)
    S.day_open = 0
    S.day_tp = 0
    S.day_real = 0.0
    S.day_prem = 0.0


def _final_summary(C):
    try:
        u = _unreal(C)
    except BaseException:
        u = 0.0
    eq = INIT_CASH + S.st['realized'] + u
    roi = (eq / INIT_CASH - 1.0) * 100.0 if INIT_CASH > 0 else 0.0
    _log('SUM', '=' * 64, force=True)
    _log('SUM', '%s 终局 | 区间 %d ~ %d | bars=%d days=%d' % (
        VERSION_LABEL, S.st['first_bar'], S.st['last_bar'],
        S.st['bars'], S.st['days']), force=True)
    _log('SUM', '开仓 %d 张 权利金 %.1f | 止盈 %d 笔 | 到期结清 %d 笔 | 下单失败 %d' % (
        S.st['open'], S.st['premium'], S.st['tp_n'], S.st['exp_n'], S.st['fail']),
        force=True)
    for b in BUCKETS:
        s = S.stats.get(b) or _stat_new()
        _log('SUM', '  %-10s 信号 %4d 开 %4d 止盈 %4d(%+.1f) 到期 %3d(%+.1f) '
                    '满额拦 %4d 现金拦 %3d 无档 %3d 无价 %3d 失败 %3d 在仓 %3d' % (
            b, s['sig'], s['open'], s['tp'], s['tp_pnl'], s['exp'], s['exp_pnl'],
            s['cap'], s['cash'], s['nopick'], s['px0'], s['fail'],
            _open_lots_of(b)), force=True)
    _log('SUM', '期末持仓 %d 张 成本 %.1f | 已实现 %+.2f 浮动 %+.2f 合计 %+.2f | 权益 %.2f ROI %+.4f%%' % (
        len(S.lots), sum([l['avg'] * l['mult'] * l['qty'] for l in S.lots]),
        S.st['realized'], u, S.st['realized'] + u, eq, roi), force=True)
    _log('SUM', '手续费 %.2f | 现金余额 %.2f | 日志 %s' % (
        S.st['fee'], S.cash, S.logpath or '(未落盘)'), force=True)
    _log('SUM', '=' * 64, force=True)


# ====================== 12. 生命周期 ======================
def _bt_sync(C):
    if not _BT['on']:
        return
    ms = None
    try:
        bp = _gv(C, 'barpos', None)
        if bp is not None:
            ms = C.get_bar_timetag(bp)
    except BaseException:
        ms = None
    ts = _f(ms) / 1000.0
    if ts > 0:
        try:
            import time
            t = time.localtime(ts)
            _BT['ymd'] = t.tm_year * 10000 + t.tm_mon * 100 + t.tm_mday
            _BT['hm'] = t.tm_hour * 100 + t.tm_min
            return
        except BaseException:
            pass
    rows = _bars(C, SYMBOLS[0], '1m', 2)
    if rows:
        t = _t14(rows[-1])
        if len(t) >= 12 and t.isdigit():
            _BT['ymd'] = int(t[:8])
            _BT['hm'] = int(t[8:12])


def _next_ymd(y):
    """YYYYMMDD + 1 天（仅用于把 BT_END 换算成面板结束时间提示）"""
    try:
        import datetime as _dt
        y = int(y)
        d = _dt.date(y // 10000, (y // 100) % 100, y % 100)
        d = d + _dt.timedelta(days=1)
        return d.year * 10000 + d.month * 100 + d.day
    except BaseException:
        return int(y) + 1


def _bt_in_range():
    if not _BT['on']:
        return True
    ymd = _BT['ymd']
    return int(BT_START) <= ymd <= int(BT_END)


def _ensure_warm(C, u):
    """首次 handlebar：取历史 1m 回放一遍，给 TD 计数 / EMA 预热"""
    if S.warm.get(u):
        return
    S.warm[u] = 1
    rows = _bars(C, u, '1m', WARMUP_BARS)
    cur = _cur_bar(C, u)
    ct = _t14(cur) if cur else ''
    n = 0
    last = ''
    for b in rows:
        t = _t14(b)
        if ct and t >= ct:
            break
        if len(t) < 12 or not t[:12].isdigit():
            continue
        _feed_bar(u, t, _f(b['o']), _f(b['h']), _f(b['l']), _f(b['c']), emit=False)
        n += 1
        last = t
    S.last_t[u] = last
    _log('WARM', '%s 预热回放 %d 根 1m（%s ~ %s）' % (
        u, n, _bar_str(_t14(rows[0]) if rows else ''), _bar_str(last)), force=True)


def _check_period(C):
    p = str(_gv(C, 'period', '') or '').lower()
    if p and p != '1m' and not S.period_warned:
        S.period_warned = 1
        _log('INIT', '[WARN] 主图周期=%r 非 1m：本策略按 1 分钟 bar 合成多周期，'
                     '请把主图切到 1 分钟' % (p,), force=True)


def init(C):
    _reset_state()
    _PRN.clear()
    S.acct = str(globals().get('account') or ACCOUNT_FALLBACK or '')
    S.acct_type = str(globals().get('accountType') or ACCOUNT_TYPE)
    _BT['on'] = bool(_gv(C, 'do_back_test', False))
    _BT['ymd'] = 0
    _BT['hm'] = 0
    _BT['closed'] = 0
    if _BT['on']:
        S.logf = _open_log()
    _log('INIT', '=' * 64, force=True)
    _log('INIT', '%s start | build=%s | backtest=%r | live_confirm=%r' % (
        VERSION_LABEL, BUILD, _gv(C, 'do_back_test', False),
        _g('LIVE_CONFIRM', LIVE_CONFIRM)), force=True)
    if BT_ONLY and not _BT['on']:
        S.blocked = 1
        _log('INIT', 'BT_ONLY=1 非回测形态 -> 跳过 handlebar', force=True)
    _log('INIT', '标的=%s | near=%s far=%s | Setup=%d CD=%d cmp=%d split=%d' % (
        ','.join(SYMBOLS), str(NEAR_PERIODS), str(FAR_PERIODS),
        TD_SETUP_PERIOD, TD_CD_LEN, TD_CMP_LEN, SESSION_SPLIT), force=True)
    _log('INIT', 'EMA%d 过滤: B<×%.3f  S>×%.3f | 虚值 near %.1f%% / far %.1f%% | '
                 '止盈 near %.0f%% / far %.0f%%' % (
        EMA_N, EMA_B_MULT, EMA_S_MULT, OTM_NEAR_PCT, OTM_FAR_PCT,
        TP_NEAR_PCT, TP_FAR_PCT), force=True)
    _log('INIT', '额度 每桶 %d 张 | 每信号 %d 张 | 初始资金 %.0f | '
                 '买开 %.2f 卖 %.2f 元/张 | 乘数 %d' % (
        CAP_PER_BUCKET, LOTS_PER_SIGNAL, INIT_CASH, FEE_OPEN, FEE_CLOSE, UNIT),
        force=True)
    _log('INIT', '到期月 %s (%s) | 回测区间 %d ~ %d | 预热 %d 根 | 结清 HHMM>=%d' % (
        FIXED_MONTH if MONTH_MODE != 'auto' else 'auto',
        MONTH_MODE, BT_START, BT_END, WARMUP_BARS, EXPIRE_SETTLE_HM), force=True)
    _log('INIT', '面板「回测参数」结束时间请设为 %08d 00:00（结束日 00:00 不含当日 bar，'
                 '末根 bar = %08d 14:59，终局 [SUM] 在此触发）' % (
        _next_ymd(int(BT_END)), int(BT_END)), force=True)
    _log('INIT', '撮合 = %s' % (
        '脚本内自撮合（SELF_MATCH=1，回测不调 passorder，按 1m 收盘价成交）'
        if (_BT['on'] and _i(_g('SELF_MATCH', SELF_MATCH)))
        else 'QMT passorder（券商撮合，SELF_MATCH=%r）' % (_g('SELF_MATCH', SELF_MATCH),)),
        force=True)
    try:
        av = _avail(C)
        _log('INIT', '账号可用资金 %s（account=%r type=%r）' % (
            ('%.2f' % av) if av >= 0 else 'N/A', S.acct, S.acct_type), force=True)
    except BaseException:
        pass
    chk = _bars_multi(C, list(SYMBOLS), '1m', 5)
    for u in SYMBOLS:
        rows = chk.get(_norm_code(u)) or []
        if rows:
            _log('INIT', '数据检查 %s OK 末根 %s c=%.4f' % (
                u, _bar_str(_t14(rows[-1])), _f(rows[-1]['c'])), force=True)
        else:
            _log('INIT', '[WARN] 数据检查 %s 取不到 1m K 线 -> 该标的本轮不会出信号' % u,
                 force=True)


def _feed_symbols(C, emit):
    """推进每个标的的 TD/EMA 状态（emit=False 只推状态、不出信号）

    返回本轮新产生的 [(undl, period, 'B'|'S', t14), ...]
    """
    newsigs = []
    for u in SYMBOLS:
        try:
            bar = _cur_bar(C, u)
        except BaseException:
            bar = None
        if not bar:
            continue
        t = _t14(bar)
        S.spot_u[u] = _f(bar['c'])
        if t == S.last_t.get(u):
            continue
        S.last_t[u] = t
        q = _feed_bar(u, t, _f(bar['o']), _f(bar['h']), _f(bar['l']),
                      _f(bar['c']), emit=emit)
        if q:
            newsigs.extend([(u, p, kind, t) for (p, kind) in q])
    return newsigs


def handlebar(C):
    _check_period(C)
    is_bt = bool(_gv(C, 'do_back_test', False))
    if BT_ONLY and not is_bt:
        return
    if S.blocked:
        return
    if is_bt:
        _BT['on'] = True
        _bt_sync(C)
    else:
        try:
            if not C.is_last_bar():
                return
            if not _in_session():
                return
        except BaseException:
            pass
        lk = '%08d%04d' % (_ymd_now(), _hhmm_now())
        if lk == S.live_key:
            return
        S.live_key = lk

    # 预热（每个标的第一次 handlebar 做一次）
    for u in SYMBOLS:
        try:
            _ensure_warm(C, u)
        except BaseException as e:
            _log('ERR', '预热异常 %s: %s' % (type(e).__name__, str(e)[:120]),
                 force=True)

    if is_bt:
        if not _bt_in_range():
            # 区间外（< BT_START 或 > BT_END）：只推进 TD/EMA 状态，不交易
            # ——v1_4 同款：不计 bars、不出日终、不开不平、不终局，直接 return
            _feed_symbols(C, emit=False)
            return
        S.st['bars'] += 1
        cur = _ymd_now() * 10000 + _hhmm_now()
        if not S.st['first_bar'] or cur < S.st['first_bar']:
            S.st['first_bar'] = cur
        if cur > S.st['last_bar']:
            S.st['last_bar'] = cur

    # ---- 日切 ----
    d = _ymd_now()
    if S.day == 0:
        S.day = d
    elif d != S.day:
        _day_summary(C, S.day)
        S.day = d

    # 推进 TD 状态并取本轮信号（区间内 / 实盘）
    newsigs = _feed_symbols(C, emit=True)

    # ---- 出场（先平后开）----
    try:
        _do_exits(C)
    except BaseException as e:
        _log('ERR', '出场异常 %s: %s' % (type(e).__name__, str(e)[:120]), force=True)

    # ---- 开仓 ----
    if _can_trade(C):
        for (u, period, kind, t) in newsigs:
            if kind == 'B':
                _log('SIG', '%s B %dm 信号（Low9 + EMA过滤过）' % (u, period),
                     force=True)
            else:
                _log('SIG', '%s S %dm 信号（High9/CD13 + EMA过滤过）' % (u, period),
                     force=True)
            try:
                _try_open(C, u, period, kind, t)
            except BaseException as e:
                _log('ERR', '开仓异常 %s: %s' % (type(e).__name__, str(e)[:120]),
                     force=True)
        if S.day_open > 0:
            S.fail_streak = 0
            S.fail_logged = 0

    # ---- 终局 ----
    if is_bt and not _BT['closed']:
        last = False
        try:
            last = bool(C.is_last_bar())
        except BaseException:
            last = False
        if last or (_BT['ymd'] >= int(BT_END) and _BT['hm'] >= BT_EOD_HM):
            _BT['closed'] = 1
            if S.day and S.day != S.day_reported:
                _day_summary(C, S.day)
            _final_summary(C)
