# -*- coding: gbk -*-
"""TD 多周期买方双腿策略（Call + Put 各自独立，双标的）

按外部策略的「文字描述」实现，不参考其源码。规则逐条对应：

  信号   R1  K 线周期 = 1/2/3/5/8 分钟（由 1 分钟合成，按交易日切分）
         R2  TD Setup 9 买入信号 = 连续 9 根 close < close[4]
         R3  TD Setup 9 卖出信号 = 连续 9 根 close > close[4]
         R4  合格 B = R2 且 1m EMA610 负偏 <= -0.5%（close <= EMA*(1-0.5%)）
         R5  合格 S = R3（不做 EMA 过滤）
  开仓   R6  合格 B -> 买 Call，行权价 = 现价上方第 3 档（虚 3 档）
         R7  合格 S -> 买 Put ，行权价 = 现价下方第 6 档（虚 6 档；v1_4 实跑
             取虚 3 档 —— 深虚合约没有买盘，报了 60+192 次「无报价」）
         R8  每个信号 1 张
  止盈   R9  Call 权利金涨 30% 卖出平仓（v1_4 实跑 10%）
         R10 Put  权利金涨 20% 卖出平仓（v1_4 实跑 10%）
  额度   R11 每标的 Call 同时持有 <= 100 张
         R12 每标的 Put  同时持有 <= 100 张
  合约   R13 季度合约（到期日约 3 个月，DTE 最接近 90）
             —— v1_4 实跑：DTE 45 落在 [30,60]、可选月份放开为全 12 个月
  标的   R14 588000.SH（科创50ETF）+ 159915.SZ（创业板ETF）
  乘数   R15 逐合约从 OptUnit 读（A 股 ETF 期权 10000 份/张）

回测口径（必须知道，否则会误读结果）：
  * 期权 1m 只有 OHLC、没有买卖盘 -> 成交价恒为 bar close（QMT 回测的
    passorder 滑点参数对期权无效），价差另按 1 tick/张 计入成本。
  * 止盈判定用 bar close，1m close 噪声很大（|Δ|>=5% 的跳变里约 3/4
    下一分钟就反向回吐），所以「到价」与「能成交」是两件事。
  * 已到期合约在 QMT 本地取不到 1m -> 到期前必须平掉；本脚本在
    DTE<=0 时按内在价值结清（含归零），避免义务悬空与账本失真。
  * 到期结清时点由 EXPIRE_SETTLE_MODE 控制：0 = v1_1 现状，
    DTE<=0 的当根 bar 就结清；1 = 到期日尾盘（EXPIRE_SETTLE_HM 之后）
    按 ETF 内在价值结清，更贴近交易所「到期日收盘价」的真实结算。
    v1_3 起默认 = 1（v1_1/v1_2 默认 0）。

v1_3 = 到期结清口径批次（相对 v1_2 只改 EXPIRE_SETTLE_MODE 默认值）：
  * EXPIRE_SETTLE_MODE 0 -> 1：到期日不再在 09:30/09:31 首根 bar 用早盘价
    结清，改为当日尾盘（EXPIRE_SETTLE_HM，默认 1457 之后，即 15:00 那根
    bar）按 ETF 内在价值结清 —— 与交易所「到期日收盘价」结算口径一致。
  * 动因：v1_1/v1_2 在全周期回测里，ITM 合约会按到期日早盘价结算，
    跨 202606 / 202609 两个季月到期点时系统性偏离真实赔付。
  * 其余一切不变（信号、选档、止盈、额度、观测层 O1-O4 全同 v1_2）。

v1_4 = 回测窗口 + 日志字段批次（不改任何决策分支，只改窗口与可见性）：
  * BT_END 对齐本地数据末日 20261204 —— 写成更大日期时 is_last_bar() 不
    触发、终局 [SUM] 摘要可能不打印（曾写 20261231 踩过）。
  * 参数按 2026-12-04 19:30 那版实跑档固化：Call/Put 止盈 10%/10%、
    Put 虚 3 档、到期档 DTE 45 落在 [30,60]、可选月份放开为全 12 个月。
    固化这一项是为了「整份粘贴不退回旧档」：不固化会把参数退回
    30/20、Put 虚 6 档、DTE 90 [45,135]、仅季月，与实跑读数不可比。
  * 日志字段（纯展示，零决策影响）：
      - [MONTH] 换月行「|DTE-90| 更小」改为按 TARGET_DTE 实际值打印
        （参数一改，旧文案就变成假标签）；
      - [INIT]/[SUM] 的到期档口径补齐 DTE 窗口、可选月份、结清模式；
      - [CHAIN]「无可用季度合约（季月/DTE 窗口内无链）」改为打印实际
        DTE 窗口 —— 全月可卖之后「季月」这个说法已不成立。

回测区间（2026-12-04 v1_4 修订）：
  * BT_END = 20261204：必须与本地数据末日对齐（见上）。
  * BT_START = 20260801：= 08-03 起 82 个交易日那版基线的起点，便于与
    build 1930 的读数逐项对照；区间外只推进 EMA / 去重状态、不交易。
  * 覆盖 20260803 ~ 20261204（84 个交易日）。历史约束仍在：已到期月份
    （如 202606/202609/202610）的 1m 在 QMT 取不到，[30,60] 窗口在
    8 月中 ~ 10 月中无合约可评估 —— 这段空窗属数据口径，不是信号缺失。
  * 可回退：把 EXPIRE_SETTLE_MODE 改回 0 即等价于 v1_2 的到期结清口径。

v1_2 = 纯可观测性批次（相对 v1_1 零决策影响，读数必须逐位一致）：
  O1  [DAY] 增加「浮动拆分」行：按「标的 × 腿」列出张数与浮动盈亏
  O2  [SUM] 增加「腿明细」「腿汇总」：按「标的 × 腿」列出已实现 /
      浮动 / 合计 / 开平张数 / 权利金
  O3  [ATTR] 平仓时做 IV 归因拆解：把单笔盈亏拆成
      方向(ΔS) / Vega(ΔIV) / Theta(ΔT) / 残差(报价与 IV 拟合)
      口径：BS、r=0、无股息、T 以到期日 15:00 为界；IV 用二分反解，
      反解失败显式计数，不硬凑（ATTR_ON=0 可整体关闭）
  O4  [SUM] 增加「归因」汇总：按「标的 × 腿」与按腿聚合

运行前提：
  * 主图必须切到 1 分钟周期（多周期由 1m 合成）。
  * 右侧「回测参数」面板控制回测时钟范围；本文件 BT_START/BT_END
    控制的是「评估区间」（区间外只推进 EMA/去重状态，不交易）。
  * 建议先跑最近 1 个月验证机制，再放开全区间（双标的 x 全区间较慢）。
"""

BUILD = '20261204-2020'
VERSION_LABEL = 'buy_cp_v1_4'
STRAT_TAG = 'TDBUY'

# ====================== 0. 运行开关 ======================
BT_ONLY = 0            # 1 = 只在回测形态运行（实盘/模拟信号全部跳过）
LIVE_CONFIRM = 0       # 实盘第二道锁：1 才真下单；0 = 只记意图（回测不受影响）
LOG_DIR = ''           # '' = 自动挑可写目录（USERPROFILE/TEMP/TMP\qmt_export）
LOG_LEVEL = 1          # 2=内容变化就打 / 1=每 key 每天 1 行 / 0=只计数
PASSORDER_QUICK = 2

# ===== 观测层开关（v1_2，纯日志/统计，不参与任何决策） =====
ATTR_ON = 1              # 1 = 平仓时做 IV 归因拆解（方向/Vega/Theta/残差）
ATTR_DETAIL = 1          # 1 = 每次平仓打一行 [ATTR]；0 = 只在 [SUM] 汇总
EXPIRE_SETTLE_MODE = 1   # v1_3 默认 1：到期日尾盘按 ETF 内在价值结清
                         # （贴近交易所「到期日收盘价」结算口径）
                         # 改回 0 = v1_1/v1_2 现状（DTE<=0 当根 bar 结清）
EXPIRE_SETTLE_HM = 1457  # mode=1 的结清时刻（HHMM，到期日 15:00 收盘口径）

# ====================== 1. 策略参数（写死） ======================
# R14 双标的：主图用其中一个即可，两个标的都会被评估（数据各自取）
SYMBOLS = ('588000.SH', '159915.SZ')

SIGNAL_PERIOD = '1m'
PERIODS = (1, 2, 3, 5, 8)   # R1

TD_SETUP_PERIOD = 9        # R2/R3 Setup 阈值（DeMark 标准 9）
TD_CMP_LEN = 4             # close 与 close[4] 比较

EMA_N = 610                # R4 1 分钟 EMA 周期
EMA_OFFSET_PCT = 0.5       # R4 负偏阈值：close <= EMA*(1-0.5%)
EMA_SEED_BARS = 4000       # EMA 播种根数（5*tau=5*611/2≈1528，取 2.6 倍余量）

LOTS_PER_SIGNAL = 1        # R8 每个信号 1 张
CALL_OTM_STEPS = 3         # R6 Call 虚值第 3 档
PUT_OTM_STEPS = 3          # R7 Put  虚值第 3 档（原虚 6 档：深虚合约没有买盘，
                           #     实测「无报价」60+192 次，改虚 3 档后归零）

CALL_TP_PCT = 10.0         # R9  Call 权利金涨 10% 平仓（2026-12-04 实跑档，原 30%）
PUT_TP_PCT = 10.0          # R10 Put  权利金涨 10% 平仓（2026-12-04 实跑档，原 20%）

CALL_MAX_LOTS = 100        # R11 每标的 Call 同时持有上限
PUT_MAX_LOTS = 100         # R12 每标的 Put  同时持有上限
MAX_PER_CONTRACT = 0       # 同一合约累积张数上限（0 = 不限，按文字描述）

TARGET_DTE = 45            # R13 到期档：DTE 最接近 45 的月份（原 90）
MIN_ENTRY_DTE = 30         # 入场 DTE 下限（原 45）
MAX_ENTRY_DTE = 60         # 入场 DTE 上限（原 135）
# 可选到期月：原为季月 (3,6,9,12)；[30,60] 窗口下季月之间有空窗
# （8 月中 ~ 10 月中无合约可评估），故放开为全部 12 个月。
QUARTER_MONTHS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)

CASH_USE_PCT = 50.0        # 可用资金最多动用比例（描述：50% 自由现金）
FEE_OPEN = 0.00            # 元/张（买方开仓；卖方实测口径 0.00，买方未单独实测）
FEE_CLOSE = 1.70           # 元/张（买方平仓；实测 1.70）
SPREAD_TICK_YUAN = 1.0     # 元/张，单边近似（1 个 tick）
UNIT = 10000               # 每张份数（真实值从 OptUnit 读）

BT_START = 20260801        # 评估区间起点（= 08-03 起 82 个交易日基线的起点；区间外只推进 EMA）
BT_END = 20261204          # 评估区间终点（必须 = 本地数据末日，否则 is_last_bar 不触发终局 [SUM]）
BT_EOD_HM = 1459           # 日终时刻（HHMM）

BARS_FETCH = 600           # 每根 bar 拉取的 1m 根数（覆盖 2 个交易日的 8m 桶）
ORDER_MAX_FAIL = 3         # 连续下单失败上限（超了本轮停手）

ACCOUNT_FALLBACK = ''
ACCOUNT_TYPE = 'STOCK_OPTION'


# ====================== 2. 状态 ======================
class _S(object):
    pass


S = _S()


def _reset_state():
    S.blocked = 0
    S.logf = None
    S.logpath = ''
    S.acct = ''
    S.acct_type = ACCOUNT_TYPE
    S.day = 0
    S.day_reported = 0
    S.entries_today = 0
    S.fail_streak = 0
    S.fail_logged = 0
    S.period_warned = 0
    S.live_key = ''
    S.ema_warned = {}
    S.avail_warned = 0
    # 账本：code -> {...}（code 全局唯一，双标的不冲突）
    S.led = {}
    # 已触发过的信号键 (kind, undl, period, bucket_end_t)
    S.fired = {}
    # 当前持仓张数 {(undl, 'C'|'P'): n}
    S.lots = {}
    # 每合约累积买入张数 {code: n}
    S.per_contract = {}
    # 每标的 EMA 实例 {undl: _Ema}
    S.ema = {}
    # 每标的当前选中的合约月 {undl: (month, dte)}
    S.month_cache = {}
    S.chain_cache = {}
    S.strike_cache = {}
    S.spot_cache = {}
    S.st = _st_new()
    S.st_undl = {}
    S.leg = {}
    # 观测层（v1_2）：(标的, 腿) -> 已实现/浮动/张数；以及 IV 归因桶
    S.pnl = {}
    S.attr = {}
    for u in SYMBOLS:
        S.st_undl[u] = _st_new()
        S.leg[u] = {'C': _leg_new(), 'P': _leg_new()}


def _st_new():
    return {
        'b_sig': 0, 'b_blocked_ema': 0, 's_sig': 0,
        'call_open': 0, 'cum_call_lots': 0, 'call_tp': 0,
        'put_open': 0, 'cum_put_lots': 0, 'put_tp': 0,
        'expire': 0, 'expire_zero': 0,
        'fail': 0, 'cash_block': 0, 'cap_block': 0, 'no_chain': 0,
        'skip_nopick': 0, 'skip_px0': 0, 'skip_contract_cap': 0,
        'realized': 0.0, 'fee': 0.0, 'spread': 0.0, 'premium_paid': 0.0,
        'fee_open': 0.0, 'fee_close': 0.0, 'fee_expire': 0.0,
        'spread_open': 0.0, 'spread_close': 0.0,
        'lots_close': 0, 'lots_expire': 0,
        'max_call_lots': 0, 'max_put_lots': 0,
        'bars': 0, 'days': 0, 'first_bar': 0, 'last_bar': 0,
    }


def _leg_new():
    return {'sig': 0, 'open': 0, 'cap': 0, 'no_chain': 0,
            'nopick': 0, 'px0': 0, 'cash': 0, 'fail': 0}


# ---- 观测层（v1_2）：按「标的 × 腿」的盈亏桶与归因桶（纯统计） ----
def _pnl_new():
    return {'realized': 0.0, 'premium': 0.0,
            'open_n': 0, 'open_lots': 0, 'close_n': 0, 'close_lots': 0,
            'tp_n': 0, 'expire_n': 0, 'expire_zero': 0}


def _pnl_of(undl, right):
    k = (undl, right)
    d = S.pnl.get(k)
    if d is None:
        d = _pnl_new()
        S.pnl[k] = d
    return d


def _attr_new():
    return {'n': 0, 'na': 0, 'd_dir': 0.0, 'd_vega': 0.0, 'd_theta': 0.0,
            'resid': 0.0, 'iv0': 0.0, 'iv1': 0.0, 'iv1_n': 0}


def _attr_of(undl, right):
    k = (undl, right)
    d = S.attr.get(k)
    if d is None:
        d = _attr_new()
        S.attr[k] = d
    return d


_reset_state()

_BT = {'on': False, 'ymd': 0, 'hm': 0, 'closed': 0}
_PRN = {}
_PICK_LAST = {}


# ====================== 3. 基础工具 ======================
def _gv(obj, name, default=None):
    try:
        return getattr(obj, name, default)
    except BaseException:
        return default


def _g(name, default=None):
    v = globals().get(name)
    return default if v is None else v


def _f(x, d=0.0):
    try:
        return float(x)
    except BaseException:
        return d


def _i(x, d=0):
    try:
        return int(float(x))
    except BaseException:
        return d


def _undl_exch(undl):
    """标的所属市场 -> 期权代码后缀（SHO/SZO）

    不能用代码首位猜：深/沪期权的认购、认沽编号段不同，猜错会让
    get_option_detail_data 拿不到合约 -> 链为空 -> 永不开仓。
    """
    u = str(undl or '').upper()
    if u.endswith('.SZ') or u.endswith('.SZO'):
        return 'SZO'
    return 'SHO'


def _norm_code(code, exch=''):
    """期权代码补齐市场后缀：10012448 -> 10012448.SHO（沪）/ .SZO（深）"""
    c = str(code or '').strip()
    if not c:
        return ''
    if '.' in c:
        return c
    if not (c.isdigit() and len(c) == 8):
        return c
    e = str(exch or '').strip().upper()
    if not e:
        e = 'SZO' if c[:1] == '9' else 'SHO'
    return c + '.' + e


def _now():
    import time
    return time.localtime()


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


def _bar_str(v):
    """YYYYMMDDHHMM / YYYYMMDDHHMMSS -> 'YYYY-MM-DD HH:MM'（0 显示为 '-'）"""
    v = _i(v)
    if v <= 0:
        return '-'
    if v >= 1000000000000:      # 14 位（QMT timetag 带秒）→ 裁成 12 位
        v = v // 100
    return '%04d-%02d-%02d %02d:%02d' % (
        v // 100000000, (v // 1000000) % 100, (v // 10000) % 100,
        (v // 100) % 100, v % 100)


def _in_session():
    hm = _hhmm_now()
    return (930 <= hm <= 1130) or (1300 <= hm <= 1500)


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


def _attr_on():
    return _i(_g('ATTR_ON', ATTR_ON)) > 0


def _settle_mode():
    return _i(_g('EXPIRE_SETTLE_MODE', EXPIRE_SETTLE_MODE))


def _expire_due(dte):
    """到期结清时点：mode=0 -> DTE<=0 立即（v1_1 现状）；mode=1 -> 到期日尾盘"""
    if _settle_mode() <= 0:
        return True
    if dte < 0:
        return True
    return _hhmm_now() >= _i(_g('EXPIRE_SETTLE_HM', EXPIRE_SETTLE_HM))


def _tau_years(exp_ymd, ymd=0, hm=0):
    """到期剩余时间（年）：以到期日 15:00 收盘为界；已到期返回 0"""
    d = _dte(exp_ymd, ymd)
    if d is None or d < 0:
        return 0.0
    now = hm or _hhmm_now()
    mins = d * 1440 + (900 - ((int(now) // 100) * 60 + int(now) % 100))
    if mins < 1:
        mins = 1
    return mins / 525600.0


def _ym_add(ym, n):
    y, m = ym // 100, ym % 100
    mm = m + n
    yy = y + (mm - 1) // 12
    mm = (mm - 1) % 12 + 1
    return yy * 100 + mm


def _safe(tag, fn, *a):
    try:
        return fn(*a)
    except BaseException as e:
        _log(tag, '%s: %s' % (type(e).__name__, str(e)[:80]), key=tag + 'E', force=True)
        return None


# ====================== 4. 日志（降噪 + 落盘） ======================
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
            fn = os.path.join(d, 'buycp_%s_%04d%02d%02d_%02d%02d%02d.log' % (
                BUILD.replace('-', ''), t.tm_year, t.tm_mon, t.tm_mday,
                t.tm_hour, t.tm_min, t.tm_sec))
            f = open(fn, 'a')
            S.logpath = fn
            return f
        except BaseException:
            continue
    return None


def _log(tag, msg, key='', force=False):
    """降噪：同 key 每天 1 行（LOG_LEVEL=1）；force 一律打；ERROR 级一律打"""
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
                rows.append({
                    't': str(idx[k]),
                    'o': _f(row[oi]), 'h': _f(row[hi]), 'l': _f(row[li]),
                    'c': _f(row[ci]),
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


def _spot(C, undl):
    """标的现价（当天缓存；缓存为空才再取）"""
    d = _ymd_now()
    k = (undl, d)
    c = S.spot_cache.get(k)
    if c is not None and c > 0:
        return c
    rows = _bars(C, undl, '1m', 2)
    if not rows:
        return 0.0
    px = _f(rows[-1]['c'])
    if px > 0:
        S.spot_cache[k] = px
    return px


def _spot_now(C, undl):
    """标的「此刻」收盘价（不吃 _spot 的当日缓存；仅归因/结清用）"""
    rows = _bars(C, undl, '1m', 2)
    if not rows:
        return 0.0
    return _f(rows[-1]['c'])


# ---- 观测层定价（v1_2）：BS + 二分反解 IV，只用于归因，不参与决策 ----
def _ncdf(x):
    import math
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _bs_price(spot, strike, tau, vol, right):
    """BS 价格（r=0、无股息，与项目既有归因口径一致）；tau<=0 退化为内在价值"""
    import math
    if spot <= 0 or strike <= 0:
        return 0.0
    if tau <= 0 or vol <= 0:
        return max(0.0, spot - strike) if right == 'C' else max(0.0, strike - spot)
    sq = vol * math.sqrt(tau)
    d1 = (math.log(spot / strike) + 0.5 * vol * vol * tau) / sq
    d2 = d1 - sq
    if right == 'C':
        return spot * _ncdf(d1) - strike * _ncdf(d2)
    return strike * _ncdf(-d2) - spot * _ncdf(-d1)


def _bs_iv(px, spot, strike, tau, right, lo=0.005, hi=5.0):
    """二分反解 IV；低于内在价值 / 超出报价范围 -> None（不硬凑一个数）"""
    import math
    if px <= 0 or spot <= 0 or strike <= 0 or tau is None or tau <= 0:
        return None
    intr = max(0.0, spot - strike) if right == 'C' else max(0.0, strike - spot)
    if px < intr * 0.995:
        return None
    if _bs_price(spot, strike, tau, hi, right) < px:
        return None
    a, b = lo, hi
    for _ in range(60):
        mid = 0.5 * (a + b)
        if _bs_price(spot, strike, tau, mid, right) < px:
            a = mid
        else:
            b = mid
    return 0.5 * (a + b)


def _attr_one(rec, px, spot_now, bucket):
    """单笔平仓的 IV 归因：方向 / Vega / Theta / 残差（元/份 -> 元 由调用方乘）

    顺序：先只改标的价（IV 与 T 固定）-> 再改 IV -> 再改时间
    -> 残差 = 实际平仓价 - 重定价，包含报价噪声、价差与 IV 拟合误差
    """
    right = rec.get('right') or 'C'
    k = _f(rec.get('strike'))
    p0 = _f(rec.get('avg'))
    s0 = _f(rec.get('open_spot'))
    s1 = _f(spot_now)
    if k <= 0 or p0 <= 0 or s0 <= 0 or s1 <= 0:
        return None
    t0 = _tau_years(rec.get('exp'), rec.get('open_ymd') or 0, rec.get('open_hm') or 0)
    t1 = _tau_years(rec.get('exp'), _ymd_now(), _hhmm_now())
    if t0 <= 0:
        return None
    iv0 = _bs_iv(p0, s0, k, t0, right)
    if iv0 is None:
        return None
    iv1 = _bs_iv(px, s1, k, t1, right) if (t1 > 0 and px > 0) else None
    use = iv1 if iv1 is not None else iv0
    a = _bs_price(s1, k, t0, iv0, right)          # 只变标的价
    b = _bs_price(s1, k, t0, use, right)          # 再变 IV
    c = _bs_price(s1, k, t1, use, right)          # 再变时间
    return {'d_dir': a - p0, 'd_vega': b - a, 'd_theta': c - b,
            'resid': px - c, 'iv0': iv0, 'iv1': iv1,
            'bucket': bucket}


def _months_ahead(n=7):
    if _BT['on'] and _BT['ymd'] > 0:
        y, m = _BT['ymd'] // 10000, (_BT['ymd'] // 100) % 100
    else:
        t = _now()
        y, m = t.tm_year, t.tm_mon
    out = []
    for k in range(n):
        mm = m + k
        yy = y + (mm - 1) // 12
        mm = (mm - 1) % 12 + 1
        out.append('%04d%02d' % (yy, mm))
    return out


def _opt_right(d):
    for k in ('OptType', 'optType', 'CallOrPut', 'callOrPut'):
        v = d.get(k)
        if isinstance(v, str) and v:
            s = v.upper()
            if s.startswith('P') or s.startswith('PUT'):
                return 'P'
            if s.startswith('C') or s.startswith('CALL'):
                return 'C'
    return ''


def _chain(C, undl, month):
    """该标的该月的 call/put 合约 -> {'C': [(code, detail)], 'P': [...]}

    认沽/认购识别用 P 列表 vs C 列表差集做校验：两列表完全相同说明客户端不支持
    按方向过滤 -> fail-closed 返回空（宁可不开仓，绝不把 put 当 call 买）。
    """
    key = (undl, month)
    c = S.chain_cache.get(key)
    if c is not None:
        return c
    lp = _safe('CHAIN', C.get_option_list, undl, month, 'P', True) or []
    lc = _safe('CHAIN', C.get_option_list, undl, month, 'C', True) or []
    sp = set([str(x) for x in lp])
    sc = set([str(x) for x in lc])
    empty = {'C': [], 'P': []}
    if not sp and not sc:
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


def _months_label():
    """可选到期月的可读标签（全 12 个月 -> 「全月」）"""
    ms = sorted(set(int(x) for x in QUARTER_MONTHS))
    if len(ms) == 12:
        return '全月'
    return ','.join('%d' % x for x in ms)


def _pick_month(C, undl):
    """到期档：可选月份里 DTE 最接近 TARGET_DTE 且落在窗口内的月份

    换月必须可见（静默换月会让「DTE≈目标」的口径无声失真）。
    """
    k = (undl, _ymd_now())
    hit = S.month_cache.get(k)
    if hit is not None:
        return hit
    today = _ymd_now()
    best = None
    for ym in _months_ahead(7):
        if int(ym[4:6]) not in QUARTER_MONTHS:
            continue
        ch = _chain(C, undl, ym)
        if not ch['C']:
            continue
        d0 = ch['C'][0][1]
        dte = _dte(d0.get('ExpireDate'), today)
        if dte < MIN_ENTRY_DTE or dte > MAX_ENTRY_DTE:
            continue
        score = abs(dte - TARGET_DTE)
        if best is None or score < best[0]:
            best = (score, ym, dte)
    if best is None:
        S.month_cache[k] = (None, 0)
        return None, 0
    prev = S.month_cache.get((undl, 'cur'))
    if prev and prev[0] != best[1]:
        _log('MONTH', '%s 换月 %s(DTE %d) -> %s(DTE %d)（|DTE-%d| 更小）' % (
            undl, prev[0], prev[1], best[1], best[2], TARGET_DTE), force=True)
    S.month_cache[(undl, 'cur')] = (best[1], best[2])
    S.month_cache[k] = (best[1], best[2])
    return best[1], best[2]


def _strikes(C, undl, month, right):
    """该月该方向的行权价表：[{'code','k','d'}]，按 k 升序"""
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


def _atm_idx(rows, spot):
    if not rows:
        return -1
    best = 0
    bd = abs(rows[0]['k'] - spot)
    for i in range(1, len(rows)):
        dd = abs(rows[i]['k'] - spot)
        if dd < bd:
            bd = dd
            best = i
    return best


def _pick_otm(rows, spot, steps, right):
    """严格虚值档：Call 取 k>spot 的第 steps 档；Put 取 k<spot 的第 steps 档

    与「相对 ATM 的偏移」不同：现价落在两档之间时，ATM-relative 会少一档，
    严格虚值才是描述里「虚 3 档 / 虚 6 档」的字面语义。
    链条不够长时夹到端点，并在日志里标 clamped（不静默）。
    """
    _PICK_LAST['n'] = len(rows)
    _PICK_LAST['atm'] = _atm_idx(rows, spot)
    _PICK_LAST['want'] = int(steps)
    _PICK_LAST['got'] = 0
    _PICK_LAST['clamped'] = 0
    if not rows:
        return None
    if right == 'C':
        cand = [r for r in rows if r['k'] > spot + 1e-9]
        cand.sort(key=lambda x: x['k'])
    else:
        cand = [r for r in rows if r['k'] < spot - 1e-9]
        cand.sort(key=lambda x: -x['k'])
    if not cand:
        return None
    j = int(steps) - 1
    if j < 0:
        j = 0
        _PICK_LAST['clamped'] = -1
    if j >= len(cand):
        j = len(cand) - 1
        _PICK_LAST['clamped'] = 1
    _PICK_LAST['got'] = j + 1
    return cand[j]


# ====================== 6. 计算层 ======================
def _t14(bar):
    return str(bar.get('t') or '')[:14]


def _sess_off(hm):
    """交易时段内分钟偏移：早盘 1..120、午盘 1..120；非交易时段返回 (0,0)"""
    h, m = hm // 100, hm % 100
    mins = h * 60 + m
    if 9 * 60 + 30 < mins <= 11 * 60 + 30:
        return 1, mins - (9 * 60 + 30)
    if 13 * 60 < mins <= 15 * 60:
        return 2, mins - (13 * 60)
    return 0, 0


def _buckets(bars, k):
    """把 1m bars 合成 k 分钟桶（交易时段时钟对齐，整桶才算收盘）

    返回 [{'key','day','t','hm','c','off'}] 升序；同桶只保留最后一根的收盘。
    """
    out = []
    for b in bars:
        t = _t14(b)
        if len(t) < 12 or not t.isdigit():
            continue
        hm = int(t[8:12])
        sess, off = _sess_off(hm)
        if sess == 0:
            continue
        key = (t[:8], sess, (off - 1) // k)
        if out and out[-1]['key'] == key:
            out[-1]['c'] = _f(b['c'])
            out[-1]['t'] = t
            out[-1]['hm'] = hm
            out[-1]['off'] = off
        else:
            out.append({'key': key, 'day': t[:8], 't': t, 'hm': hm,
                        'c': _f(b['c']), 'off': off})
    return out


def _run_len(closes, days, cmp_len, sell, i):
    """第 i 根的 Setup 计数（= 连续命中长度，按交易日切分）

    Setup 计数就是「连续命中的长度」：正向累计到 9 以后继续加，一旦不命中归零。
    因此只需从 i 往回数命中，不必算完整序列（长回测省 2 个量级）。
    """
    if i < 0 or i >= len(closes):
        return 0
    d = days[i]
    j = i
    while j >= 0 and days[j] == d:
        j -= 1
    ds = j + 1
    n = 0
    k = i
    while k - cmp_len >= ds:
        c = closes[k]
        p = closes[k - cmp_len]
        hit = (c > p) if sell else (c < p)
        if not hit:
            break
        n += 1
        k -= 1
    return n


class _Ema(object):
    """增量 EMA（α = 2/(n+1)，adjust=False 语义，与云端口径一致）"""

    def __init__(self, n):
        self.a = 2.0 / (n + 1.0)
        self.v = None
        self.t = ''

    def seed(self, closes):
        self.v = None
        for c in closes:
            if c <= 0:
                continue
            self.v = c if self.v is None else self.v * (1 - self.a) + c * self.a
        return self.v

    def update(self, t, c):
        if c <= 0:
            return self.v
        if t == self.t:
            return self.v
        if self.v is None:
            self.v = c
        else:
            self.v = self.v * (1 - self.a) + c * self.a
        self.t = t
        return self.v


def _ema_feed(C, undl, bars):
    """增量 EMA（每根 1m 收盘只推进一次；首调用用历史窗口播种）"""
    n = _i(_g('EMA_N', EMA_N))
    ema = S.ema.get(undl)
    if ema is None:
        ema = _Ema(n)
        S.ema[undl] = ema
        hist = _bars(C, undl, '1m', _i(_g('EMA_SEED_BARS', EMA_SEED_BARS)))
        need = int(5.0 * (n + 1) / 2.0)
        if len(hist) >= 2:
            ema.seed([_f(x['c']) for x in hist[:-1]])
            ema.t = _t14(hist[-2])
        if not S.ema_warned.get(undl):
            S.ema_warned[undl] = 1
            got = len(hist or [])
            _log('EMA', '%s EMA%d 播种 %d 根（收敛建议 %d 根）%s' % (
                undl, n, got, need,
                '' if got >= need else ' ※预热不足，前几日读数会偏'), force=True)
    for b in bars:
        t = _t14(b)
        if ema.t and t <= ema.t:
            continue
        ema.update(t, _f(b['c']))
    return ema.v


def _signals(C):
    """对每个标的算多周期 TD Setup 9（B/S）

    返回 {undl: {'sigs': [(period, kind, bucket_end_t)], 'close': 最后一根已收盘 1m,
                 'ema': EMA}}

    只认「本桶是当前 bar 最后一根」的桶（整桶收盘语义）：桶结束判据 =
    时段内偏移 % k == 0（早午盘各 120 分钟，2/3/5/8 都能整除，无残桶）。
    未收盘的桶不提前算（partial bar 会把 8m 信号提前/漏报）。
    """
    out = {}
    for u in SYMBOLS:
        out[u] = {'sigs': [], 'close': 0.0, 'ema': None}
    bm = _bars_multi(C, list(SYMBOLS), '1m', _i(_g('BARS_FETCH', BARS_FETCH)))
    cmp_len = _i(_g('TD_CMP_LEN', TD_CMP_LEN))
    thr = _i(_g('TD_SETUP_PERIOD', TD_SETUP_PERIOD))
    for undl in SYMBOLS:
        bars = bm.get(_norm_code(undl)) or []
        if len(bars) < 60:
            continue
        if not _BT['on']:
            bars = bars[:-1]          # 实盘：最后一根进行中，丢掉
        if not bars:
            continue
        res = out[undl]
        res['ema'] = _ema_feed(C, undl, bars)
        last1 = bars[-1]
        res['close'] = _f(last1['c'])
        t_last = _t14(last1)
        hm_last = int(t_last[8:12]) if len(t_last) >= 12 else 0
        sess, off = _sess_off(hm_last)
        if sess == 0:
            continue
        for k in PERIODS:
            # 本桶未收盘就整档跳过（省掉 7/8 的无效搜桶）
            if off % k != 0 and off != 120:
                continue
            bk = _buckets(bars, k)
            if len(bk) < cmp_len + 3:
                continue
            closes = [x['c'] for x in bk]
            days = [x['day'] for x in bk]
            i = len(bk) - 1
            key_b = ('B', undl, k, bk[i]['t'])
            key_s = ('S', undl, k, bk[i]['t'])
            cb = _run_len(closes, days, cmp_len, False, i)
            pb = _run_len(closes, days, cmp_len, False, i - 1)
            cs = _run_len(closes, days, cmp_len, True, i)
            ps = _run_len(closes, days, cmp_len, True, i - 1)
            if cb >= thr and pb < thr and key_b not in S.fired:
                S.fired[key_b] = 1
                res['sigs'].append((k, 'B', bk[i]['t']))
            if cs >= thr and ps < thr and key_s not in S.fired:
                S.fired[key_s] = 1
                res['sigs'].append((k, 'S', bk[i]['t']))
    return out


def _ema_pass(close, ema):
    """R4 B 信号过滤：close <= EMA*(1-offset%)（EMA 缺失 fail-open，但计数）"""
    if ema is None or ema <= 0:
        return True
    off = _f(_g('EMA_OFFSET_PCT', EMA_OFFSET_PCT))
    return close <= ema * (1.0 - off / 100.0)


# ====================== 7. 账本 ======================
def _mult_of(d):
    u = _i(d.get('OptUnit', 0))
    return u if u > 0 else UNIT


def _st_of(undl):
    s = S.st_undl.get(undl)
    if s is None:
        s = _st_new()
        S.st_undl[undl] = s
    return s


def _led_open(C, undl, code, right, lots, px, d):
    """建仓记账（不含下单；下单成功后才调）"""
    mult = _mult_of(d)
    rec = S.led.get(code)
    cost = px * mult * lots
    sp = _spot_now(C, undl) if _i(_g('ATTR_ON', ATTR_ON)) > 0 else 0.0
    if rec:
        # 同合约加仓：成本加权
        tot = rec['qty'] + lots
        rec['avg'] = (rec['avg'] * rec['qty'] + px * lots) / float(tot) if tot else px
        if sp > 0:
            rec['open_spot'] = (rec.get('open_spot') or 0.0) * rec['qty'] + sp * lots
            rec['open_spot'] = rec['open_spot'] / float(tot)
        rec['qty'] = tot
    else:
        S.led[code] = {
            'undl': undl, 'right': right, 'qty': lots, 'avg': px, 'mult': mult,
            'strike': _f(d.get('OptExercisePrice', 0)),
            'exp': d.get('ExpireDate'),
            'open_ymd': _ymd_now(), 'open_hm': _hhmm_now(),
            'open_px': px, 'open_spot': sp,
        }
    pn = _pnl_of(undl, right)
    pn['premium'] += cost
    pn['open_n'] += 1
    pn['open_lots'] += lots
    S.lots[(undl, right)] = S.lots.get((undl, right), 0) + lots
    S.per_contract[code] = S.per_contract.get(code, 0) + lots
    fee = FEE_OPEN * lots
    spread = SPREAD_TICK_YUAN * lots
    st = S.st
    su = _st_of(undl)
    for t in (st, su):
        t['premium_paid'] += cost
        t['fee'] += fee
        t['fee_open'] += fee
        t['spread'] += spread
        t['spread_open'] += spread
        if right == 'C':
            t['call_open'] += 1
            t['cum_call_lots'] += lots
            k = 'max_call_lots'
            cur = S.lots.get((undl, 'C'), 0)
        else:
            t['put_open'] += 1
            t['cum_put_lots'] += lots
            k = 'max_put_lots'
            cur = S.lots.get((undl, 'P'), 0)
        if cur > t[k]:
            t[k] = cur
    _log('OPEN', '%s %s %s x%d @%.4f 权利金 %.0f 元 成本 %.4f' % (
        undl, right, code, lots, px, cost, rec['avg'] if rec else px), force=True)


def _led_close(code, px, note, fee_per_lot=None, spread=None, bucket='close',
               spot_now=None):
    """平仓记账（出场原因写进 note）；spot_now 仅用于 IV 归因，不参与结算"""
    rec = S.led.get(code)
    if not rec:
        return 0.0
    qty = rec['qty']
    mult = rec['mult']
    gross = (px - rec['avg']) * mult * qty
    fpl = FEE_CLOSE if fee_per_lot is None else fee_per_lot
    fee = fpl * qty
    sp = (SPREAD_TICK_YUAN * qty) if spread is None else spread
    net = gross - fee - sp
    undl = rec.get('undl') or SYMBOLS[0]
    st = S.st
    su = _st_of(undl)
    for t in (st, su):
        t['realized'] += net
        t['fee'] += fee
        t['spread'] += sp
        if bucket == 'expire':
            t['fee_expire'] += fee
            t['lots_expire'] += qty
            t['expire'] += 1
            if px <= 0.0001:
                t['expire_zero'] += 1
        else:
            t['fee_close'] += fee
            t['spread_close'] += sp
            t['lots_close'] += qty
    S.lots[(undl, rec['right'])] = max(0, S.lots.get((undl, rec['right']), 0) - qty)
    # 观测层（v1_2）：按「标的 × 腿」累计 + 单笔 IV 归因（纯统计）
    pn = _pnl_of(undl, rec['right'])
    pn['realized'] += net
    pn['close_n'] += 1
    pn['close_lots'] += qty
    if bucket == 'expire':
        pn['expire_n'] += 1
        if px <= 0.0001:
            pn['expire_zero'] += 1
    else:
        pn['tp_n'] += 1
    _attr_book(rec, px, qty, mult, bucket, spot_now)
    del S.led[code]
    _log('CLOSE', '%s %s x%d 均%.4f -> %.4f 净%+.1f 元 | %s' % (
        undl, code, qty, rec['avg'], px, net, note), force=True)
    return net


def _attr_book(rec, px, qty, mult, bucket, spot_now):
    """记一笔平仓的 IV 归因（失败只计数，不影响任何决策与账本）"""
    if _i(_g('ATTR_ON', ATTR_ON)) <= 0:
        return
    undl = rec.get('undl') or SYMBOLS[0]
    right = rec.get('right') or 'C'
    a = _attr_of(undl, right)
    r = _attr_one(rec, px, spot_now if spot_now else 0.0, bucket)
    if r is None:
        a['na'] += 1
        _log('ATTR', '%s %s x%d 归因跳过（IV 不可反解/缺入场现价）' % (
            undl, right, qty), key='AN' + str(undl), force=False)
        return
    k = mult * qty
    a['n'] += 1
    a['d_dir'] += r['d_dir'] * k
    a['d_vega'] += r['d_vega'] * k
    a['d_theta'] += r['d_theta'] * k
    a['resid'] += r['resid'] * k
    a['iv0'] += r['iv0']
    if r['iv1'] is not None:
        a['iv1'] += r['iv1']
        a['iv1_n'] += 1
    if _i(_g('ATTR_DETAIL', ATTR_DETAIL)) > 0:
        _log('ATTR', '%s %s x%d 均%.4f->%.4f | 入场IV %.1f%% T=%.0fd -> 出场IV %s | '
                    '方向%+.1f Vega%+.1f Theta%+.1f 残差%+.1f = %+.1f 元' % (
            undl, right, qty, _f(rec.get('avg')), px,
            r['iv0'] * 100.0,
            _tau_years(rec.get('exp'), rec.get('open_ymd') or 0,
                       rec.get('open_hm') or 0) * 365.0,
            ('%.1f%%' % (r['iv1'] * 100.0)) if r['iv1'] is not None else 'n/a',
            r['d_dir'] * k, r['d_vega'] * k, r['d_theta'] * k, r['resid'] * k,
            (r['d_dir'] + r['d_vega'] + r['d_theta'] + r['resid']) * k),
            force=True)


def _unreal_split(C):
    """浮动盈亏按 (标的, 腿) 拆分 -> {(undl,right): {'qty', 'unreal'}}

    _unrealized 是它的合计（单一实现，不得另写一套）
    """
    out = {}
    if not S.led:
        return out
    px = _last_px_map(C, list(S.led.keys()))
    for code, r in S.led.items():
        p = _f(px.get(code))
        if p <= 0:
            p = r['avg']
        k = (r.get('undl') or SYMBOLS[0], r['right'])
        d = out.get(k)
        if d is None:
            d = {'qty': 0, 'unreal': 0.0}
            out[k] = d
        d['qty'] += r['qty']
        d['unreal'] += (p - r['avg']) * r['mult'] * r['qty']
    return out


def _unrealized(C):
    if not S.led:
        return 0.0
    return sum([v['unreal'] for v in _unreal_split(C).values()])


# ====================== 8. 交易层 ======================
def _can_trade(C):
    """交易时段 + 账号类型闸门（回测也走，保证与实盘同一条路径）"""
    if not _BT['on'] and not _in_session():
        return False
    if S.acct_type and S.acct_type.upper() != 'STOCK_OPTION':
        _log('TRADE', '账号类型=%r 非 STOCK_OPTION，跳过下单' % S.acct_type,
             key='AT', force=True)
        return False
    return True


def _tdetail(C, code):
    return _safe('DETAIL', C.get_option_detail_data, _norm_code(code)) or {}


def _passorder(C, op, code, lots, px, remark):
    """统一 passorder 出口（回测/实盘同一路径；实盘受 LIVE_CONFIRM 二次确认）

    签名用 QMT 的 8 参数简版（与 v5_x 卖方线已实盘验证的写法一致）：
        passorder(opType, orderType, accountID, orderCode, prType, price, volume, C)
    orderType=1101（股数/张数单）、prType=11（指定价）。
    2026-12-04 修：v1 误写成 10 参数（多 quickTrade、缺 orderType/accountID），
    触发 ArgumentError: Python argument types in __main__.passorder(...)。
    """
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
        _log('ORDER', 'passorder 异常 %s: %s' % (type(e).__name__, str(e)[:120]), force=True)
        return 0


def buy_open(C, code, lots, px, remark):
    """买开（op=50，QMT 期权买开；v1_4 已实盘验证可用）"""
    return _passorder(C, 50, code, lots, px, remark)


def sell_close(C, code, lots, px, remark):
    """卖平（op=51，QMT 期权卖平/平仓；v1_4 已实盘验证可用）"""
    return _passorder(C, 51, code, lots, px, remark)


def _price_of(C, code):
    px = _last_px_map(C, [code])
    return _f(px.get(_norm_code(code), 0.0))


def _avail(C):
    """账号可用资金（查询失败返回 0 = 资金门 fail-open，但会告警一次）"""
    t = globals().get('accountType')
    if t and S.acct_type and str(t).upper() != S.acct_type.upper():
        pass
    fn = globals().get('get_trade_detail_data')
    if fn is None:
        return 0.0
    for tp in ('STOCK', 'STOCK_OPTION'):
        d = _safe('CASH', fn, S.acct, S.acct_type or tp, 'account')
        if not isinstance(d, list) or not d:
            continue
        for a in d:
            v = _f(_gv(a, 'm_dAvailable', 0))
            if v > 0:
                return v
    return 0.0


def _pick_log(undl, right, period, pick, spot, dte, px, note=''):
    _log('PICK', '%s %s B%d 现价%.4f 虚%d档 K=%.3f(%s) DTE=%d %s%s' % (
        undl, right, period, spot, _PICK_LAST.get('got', 0), pick['k'],
        pick['code'], dte, ('px=%.4f' % px) if px > 0 else '',
        (' ' + note) if note else ''), force=True)


# ====================== 9. 开仓 ======================
def _open_call(C, undl, period, spot):
    """R6/R8：买 Call，虚 3 档，1 张"""
    lg = S.leg[undl]['C']
    lg['sig'] += 1
    lots = _i(_g('LOTS_PER_SIGNAL', LOTS_PER_SIGNAL)) or 1
    cur = S.lots.get((undl, 'C'), 0)
    cap = _i(_g('CALL_MAX_LOTS', CALL_MAX_LOTS))
    if cur + lots > cap:
        S.st['cap_block'] += 1
        lg['cap'] += 1
        _log('CAP', '%s call 上限拦截：现有 %d + 本次 %d > %d' % (
            undl, cur, lots, cap), key='CC' + undl, force=False)
        return 0
    month, dte = _pick_month(C, undl)
    if not month:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', '%s 无可用合约（DTE 窗口 %d~%d 内无链）' % (
            undl, MIN_ENTRY_DTE, MAX_ENTRY_DTE),
             key='NM' + undl + str(_ymd_now()), force=False)
        return 0
    rows = _strikes(C, undl, month, 'C')
    if not rows:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', '%s call 合约清单为空 inst=%s' % (undl, month),
             key='NE' + undl + str(_ymd_now()), force=False)
        return 0
    pick = _pick_otm(rows, spot, _i(_g('CALL_OTM_STEPS', CALL_OTM_STEPS)), 'C')
    if pick is None:
        S.st['skip_nopick'] += 1
        lg['nopick'] += 1
        _log('PICK', '%s C B%d 选档失败（无高于现价的档，n=%d）' % (
            undl, period, len(rows)), key='NP' + undl + month, force=False)
        return 0
    mpc = _i(_g('MAX_PER_CONTRACT', MAX_PER_CONTRACT))
    if mpc > 0 and S.per_contract.get(pick['code'], 0) + lots > mpc:
        S.st['skip_contract_cap'] += 1
        lg['cap'] += 1
        _log('CAP', '%s 同合约上限 %s 已 %d 张' % (
            undl, pick['code'], S.per_contract.get(pick['code'], 0)),
            key='CM' + pick['code'], force=False)
        return 0
    px = _price_of(C, pick['code'])
    if px <= 0:
        S.st['skip_px0'] += 1
        lg['px0'] += 1
        _pick_log(undl, 'C', period, pick, spot, dte, 0.0, note='无报价')
        _log('BUY', '%s 无报价 %s -> 跳过' % (undl, pick['code']),
             key='NQ' + pick['code'], force=False)
        return 0
    _pick_log(undl, 'C', period, pick, spot, dte, px)
    cost = px * _mult_of(pick['d']) * lots
    avail = _avail(C)
    if avail <= 0 and not S.avail_warned:
        S.avail_warned = 1
        _log('CASH', '可用资金查询为 0 -> 本次不拦（资金门 fail-open），请确认账号/类型',
             force=True)
    if avail > 0 and cost > avail * _f(_g('CASH_USE_PCT', CASH_USE_PCT)) / 100.0:
        S.st['cash_block'] += 1
        lg['cash'] += 1
        _log('CASH', '%s 资金不足 %s x%d 需%.0f 可用%.0f' % (
            undl, pick['code'], lots, cost, avail), key='CS' + undl, force=True)
        return 0
    tag = 'B%d C虚%d K=%.3f DTE=%d' % (
        period, _PICK_LAST.get('got', 0), pick['k'], dte)
    r = buy_open(C, pick['code'], lots, px, tag)
    if r:
        _led_open(C, undl, pick['code'], 'C', lots, px, pick['d'])
        S.entries_today += 1
        lg['open'] += 1
        return lots
    S.fail_streak += 1
    lg['fail'] += 1
    S.st['fail'] += 1
    return 0


def _open_put(C, undl, period, spot):
    """R7/R8：买 Put，虚 6 档，1 张"""
    lg = S.leg[undl]['P']
    lg['sig'] += 1
    lots = _i(_g('LOTS_PER_SIGNAL', LOTS_PER_SIGNAL)) or 1
    cur = S.lots.get((undl, 'P'), 0)
    cap = _i(_g('PUT_MAX_LOTS', PUT_MAX_LOTS))
    if cur + lots > cap:
        S.st['cap_block'] += 1
        lg['cap'] += 1
        _log('CAP', '%s put 上限拦截：现有 %d + 本次 %d > %d' % (
            undl, cur, lots, cap), key='CP' + undl, force=False)
        return 0
    month, dte = _pick_month(C, undl)
    if not month:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', '%s 无可用合约（DTE 窗口 %d~%d 内无链）' % (
            undl, MIN_ENTRY_DTE, MAX_ENTRY_DTE),
             key='NM' + undl + str(_ymd_now()), force=False)
        return 0
    rows = _strikes(C, undl, month, 'P')
    if not rows:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', '%s put 合约清单为空 inst=%s' % (undl, month),
             key='NE' + undl + str(_ymd_now()), force=False)
        return 0
    pick = _pick_otm(rows, spot, _i(_g('PUT_OTM_STEPS', PUT_OTM_STEPS)), 'P')
    if pick is None:
        S.st['skip_nopick'] += 1
        lg['nopick'] += 1
        _log('PICK', '%s P B%d 选档失败（无低于现价的档，n=%d）' % (
            undl, period, len(rows)), key='NP' + undl + month, force=False)
        return 0
    mpc = _i(_g('MAX_PER_CONTRACT', MAX_PER_CONTRACT))
    if mpc > 0 and S.per_contract.get(pick['code'], 0) + lots > mpc:
        S.st['skip_contract_cap'] += 1
        lg['cap'] += 1
        _log('CAP', '%s 同合约上限 %s 已 %d 张' % (
            undl, pick['code'], S.per_contract.get(pick['code'], 0)),
            key='CM' + pick['code'], force=False)
        return 0
    px = _price_of(C, pick['code'])
    if px <= 0:
        S.st['skip_px0'] += 1
        lg['px0'] += 1
        _pick_log(undl, 'P', period, pick, spot, dte, 0.0, note='无报价')
        _log('BUY', '%s 无报价 %s -> 跳过' % (undl, pick['code']),
             key='NQ' + pick['code'], force=False)
        return 0
    _pick_log(undl, 'P', period, pick, spot, dte, px)
    cost = px * _mult_of(pick['d']) * lots
    avail = _avail(C)
    if avail <= 0 and not S.avail_warned:
        S.avail_warned = 1
        _log('CASH', '可用资金查询为 0 -> 本次不拦（资金门 fail-open），请确认账号/类型',
             force=True)
    if avail > 0 and cost > avail * _f(_g('CASH_USE_PCT', CASH_USE_PCT)) / 100.0:
        S.st['cash_block'] += 1
        lg['cash'] += 1
        _log('CASH', '%s 资金不足 %s x%d 需%.0f 可用%.0f' % (
            undl, pick['code'], lots, cost, avail), key='CS' + undl, force=True)
        return 0
    tag = 'B%d P虚%d K=%.3f DTE=%d' % (
        period, _PICK_LAST.get('got', 0), pick['k'], dte)
    r = buy_open(C, pick['code'], lots, px, tag)
    if r:
        _led_open(C, undl, pick['code'], 'P', lots, px, pick['d'])
        S.entries_today += 1
        lg['open'] += 1
        return lots
    S.fail_streak += 1
    lg['fail'] += 1
    S.st['fail'] += 1
    return 0


# ====================== 10. 出场 ======================
def _do_exits(C):
    """先出场再开仓；两件事都在同一根 bar 内完成（不用下一根）

    一次批量取所有持仓合约的价：逐合约单查在 400 张持仓时会把回测拖死。
    """
    if not S.led:
        return
    pending = list(S.led.items())
    pxmap = _last_px_map(C, list(S.led.keys()))
    for code, rec in pending:
        if code not in S.led:
            continue
        dte = _dte(rec.get('exp'), _ymd_now())
        px = _f(pxmap.get(code))
        # 1) 到期结清（DTE<=0，回测里已到期合约取不到 1m，必须本地结清）
        if dte <= 0 and _expire_due(dte):
            sp_now = _spot_now(C, rec.get('undl') or SYMBOLS[0]) if _attr_on() else 0.0
            settle = px
            how = '末价'
            if _settle_mode() > 0:
                # mode=1：到期日尾盘按 ETF 内在价值结清（贴近交易所真实结算）
                settle = max(0.0, sp_now - rec['strike']) if rec['right'] == 'C' \
                    else max(0.0, rec['strike'] - sp_now)
                how = '尾盘内在价值'
            elif settle <= 0:
                spot = _spot(C, rec.get('undl') or SYMBOLS[0])
                if rec['right'] == 'C':
                    settle = max(0.0, spot - rec['strike'])
                else:
                    settle = max(0.0, rec['strike'] - spot)
                how = '内在价值'
            if settle > 0.0001:
                sell_close(C, code, rec['qty'], settle, '到期结清')
            _led_close(code, settle, '到期(%s %.4f, DTE=%d)' % (how, settle, dte),
                       fee_per_lot=0.0, spread=0.0, bucket='expire',
                       spot_now=sp_now)
            continue
        # 2) 止盈（Call 30% / Put 20%）
        if px <= 0:
            continue
        tp = _f(_g('CALL_TP_PCT', CALL_TP_PCT)) if rec['right'] == 'C' \
            else _f(_g('PUT_TP_PCT', PUT_TP_PCT))
        if tp > 0 and rec['avg'] > 0:
            # 浮点：0.06-0.05 = 0.009999999999999998，正好卡在 20% 边界会被判
            # 不达标 -> 比较时给 1e-9 个百分点容差（远小于 1 tick 的相对幅度）
            gain = (px - rec['avg']) / rec['avg'] * 100.0
            if gain + 1e-9 >= tp:
                sell_close(C, code, rec['qty'], px, '止盈%+.1f%%' % gain)
                _led_close(code, px, '%s 止盈 %+.1f%% (%.4f->%.4f)' % (
                    rec['right'], gain, rec['avg'], px),
                    spot_now=_spot_now(C, rec.get('undl') or SYMBOLS[0])
                    if _attr_on() else 0.0)
                if rec['right'] == 'C':
                    S.st['call_tp'] += 1
                    _st_of(rec['undl'])['call_tp'] += 1
                else:
                    S.st['put_tp'] += 1
                    _st_of(rec['undl'])['put_tp'] += 1


# ====================== 11. 报表 ======================
def _book_text(C):
    un = _unrealized(C)
    parts = []
    for u in SYMBOLS:
        parts.append('%s C%d/P%d' % (
            u.split('.')[0], S.lots.get((u, 'C'), 0), S.lots.get((u, 'P'), 0)))
    return '%s | 已实现%+.1f 浮动%+.1f 合计%+.1f' % (
        ' '.join(parts), S.st['realized'], un, S.st['realized'] + un)


def _day_summary(C, ymd):
    S.day_reported = ymd
    _log('DAY', '日终 %08d | %s | 今日开仓 %d 次' % (
        int(ymd), _book_text(C), S.entries_today), force=True)
    # 观测层（v1_2）：浮动盈亏按「标的 × 腿」拆分（与上行同一口径）
    uns = _unreal_split(C)
    parts = []
    for u in SYMBOLS:
        c = uns.get((u, 'C')) or {'qty': 0, 'unreal': 0.0}
        p = uns.get((u, 'P')) or {'qty': 0, 'unreal': 0.0}
        parts.append('%s C%d张%+.1f·P%d张%+.1f=小计%+.1f' % (
            u.split('.')[0], c['qty'], c['unreal'], p['qty'], p['unreal'],
            c['unreal'] + p['unreal']))
    _log('DAY', '  浮动拆分 | %s | 浮动合计 %+.1f' % (
        ' | '.join(parts), _unrealized(C)), force=True)


def _settle_leftover(C):
    """收尾对账（仅 mode=1）：仍挂在已到期合约上的仓位按内在价值结清，不静默悬空"""
    if _settle_mode() <= 0 or not S.led:
        return
    n = 0
    for code in list(S.led.keys()):
        rec = S.led.get(code)
        if not rec:
            continue
        if _dte(rec.get('exp'), _ymd_now()) > 0:
            continue
        sp = _spot_now(C, rec.get('undl') or SYMBOLS[0])
        if rec['right'] == 'C':
            settle = max(0.0, sp - rec['strike'])
        else:
            settle = max(0.0, rec['strike'] - sp)
        _led_close(code, settle, '收尾结清(尾盘内在价值 %.4f)' % settle,
                   fee_per_lot=0.0, spread=0.0, bucket='expire', spot_now=sp)
        n += 1
    if n:
        _log('SUM', '收尾结清：%d 个已到期合约按尾盘内在价值结清' % n, force=True)


def _final_summary(C):
    _settle_leftover(C)
    st = S.st
    total = st['realized'] + _unrealized(C)
    _log('SUM', '=' * 64, force=True)
    _log('SUM', '回测完成 build=%s bars=%d（评估区间 %s ~ %s，交易日 %d）' % (
        BUILD, st['bars'], _bar_str(st['first_bar']), _bar_str(st['last_bar']),
        st['days'] + 1), force=True)
    _log('SUM', '评估窗口 %08d~%08d（BT_START/BT_END，区间外只推进 EMA 不交易）' % (
        BT_START, BT_END), force=True)
    _log('SUM', '参数：周期=%s Setup=%d | EMA%d 偏%.2f%% | Call虚%d档 止盈%.0f%% | '
                'Put虚%d档 止盈%.0f%% | 额度 C%d/P%d | 到期档 DTE≈%d [%d,%d] | '
                '可选月份=%s | 结清模式=%d' % (
        str(PERIODS), TD_SETUP_PERIOD, EMA_N, EMA_OFFSET_PCT,
        CALL_OTM_STEPS, CALL_TP_PCT, PUT_OTM_STEPS, PUT_TP_PCT,
        CALL_MAX_LOTS, PUT_MAX_LOTS, TARGET_DTE, MIN_ENTRY_DTE,
        MAX_ENTRY_DTE, _months_label(), _settle_mode()), force=True)
    _log('SUM', '信号：B=%d（被 EMA%d 拦 %d） S=%d' % (
        st['b_sig'], EMA_N, st['b_blocked_ema'], st['s_sig']), force=True)
    for u in SYMBOLS:
        su = _st_of(u)
        lg_c = S.leg[u]['C']
        lg_p = S.leg[u]['P']
        _log('SUM', '-- %s --' % u, force=True)
        _log('SUM', '  信号 B=%d（EMA拦 %d） S=%d' % (
            su['b_sig'], su['b_blocked_ema'], su['s_sig']), force=True)
        for _right, _name, _lg in (('C', 'Call', lg_c), ('P', 'Put ', lg_p)):
            _blk = (_lg['cap'] + _lg['no_chain'] + _lg['nopick'] + _lg['px0'] +
                    _lg['cash'] + _lg['fail'])
            _res = _lg['sig'] - _lg['open'] - _blk
            _log('SUM', '  拦截 %s：上限 %d / 无链 %d / 无档位 %d / 无报价 %d / 资金 %d / 下单失败 %d → 残差 %d' % (
                _name, _lg['cap'], _lg['no_chain'], _lg['nopick'], _lg['px0'],
                _lg['cash'], _lg['fail'], _res), force=True)
        _log('SUM', '  开仓 Call %d 次/%d 手（止盈 %d） | Put %d 次/%d 手（止盈 %d）' % (
            su['call_open'], su['cum_call_lots'], su['call_tp'],
            su['put_open'], su['cum_put_lots'], su['put_tp']), force=True)
        _log('SUM', '  期末持仓 C%d/P%d，峰值 C%d/P%d，到期结清 %d（归零 %d）' % (
            S.lots.get((u, 'C'), 0), S.lots.get((u, 'P'), 0),
            su['max_call_lots'], su['max_put_lots'],
            su['expire'], su['expire_zero']), force=True)
        _log('SUM', '  已实现 %+.1f | 权利金支出 %.1f | 手续费 %.1f | 价差 %.1f' % (
            su['realized'], su['premium_paid'], su['fee'], su['spread']), force=True)
    # ---- 观测层（v1_2）：按「标的 × 腿」拆分（已实现 / 浮动 / 张数 / 归因） ----
    uns = _unreal_split(C)
    for u in SYMBOLS:
        _has = False
        for right, rn in (('C', 'Call'), ('P', 'Put')):
            p = S.pnl.get((u, right)) or {}
            uv = uns.get((u, right)) or {'qty': 0, 'unreal': 0.0}
            if not p and uv['qty'] == 0:
                continue
            if not _has:
                _log('SUM', '-- %s 腿明细 --' % u, force=True)
                _has = True
            rz = p.get('realized', 0.0)
            _log('SUM', '  %s 已实现%+.1f 浮动%+.1f 合计%+.1f | 开 %d 张/%d 次、平 %d 张 '
                        '（止盈 %d/到期 %d/归零 %d）| 权利金 %.1f' % (
                rn, rz, uv['unreal'], rz + uv['unreal'],
                p.get('open_lots', 0), p.get('open_n', 0), p.get('close_lots', 0),
                p.get('tp_n', 0), p.get('expire_n', 0), p.get('expire_zero', 0),
                p.get('premium', 0.0)), force=True)
    # 腿汇总（同腿跨标的相加，不做跨标的平均）
    for right, rn in (('C', 'Call'), ('P', 'Put')):
        rz = 0.0
        un = 0.0
        lots = 0
        for u in SYMBOLS:
            p = S.pnl.get((u, right)) or {}
            rz += p.get('realized', 0.0)
            un += (uns.get((u, right)) or {}).get('unreal', 0.0)
        if rz == 0.0 and un == 0.0:
            continue
        _log('SUM', '腿汇总 %s：已实现%+.1f 浮动%+.1f 合计%+.1f' % (
            rn, rz, un, rz + un), force=True)
    # 归因汇总（方向 / Vega / Theta / 残差）
    for u in SYMBOLS:
        for right, rn in (('C', 'Call'), ('P', 'Put')):
            a = S.attr.get((u, right))
            if not a or not a['n']:
                continue
            tot = a['d_dir'] + a['d_vega'] + a['d_theta'] + a['resid']
            _log('SUM', '归因 %s.%s：方向%+.1f Vega%+.1f Theta%+.1f 残差%+.1f = %+.1f 元 | '
                        'n=%d，IV %.1f%% -> %s，未反解 %d' % (
                u.split('.')[0], rn, a['d_dir'], a['d_vega'], a['d_theta'],
                a['resid'], tot, a['n'], a['iv0'] * 100.0 / a['n'],
                (('%.1f%%' % (a['iv1'] * 100.0 / a['iv1_n'])) if a['iv1_n'] else 'n/a'),
                a['na']), force=True)
    for right, rn in (('C', 'Call'), ('P', 'Put')):
        agg = _attr_new()
        for u in SYMBOLS:
            a = S.attr.get((u, right))
            if not a:
                continue
            for k in ('n', 'na', 'd_dir', 'd_vega', 'd_theta', 'resid', 'iv0',
                      'iv1', 'iv1_n'):
                agg[k] += a[k]
        if not agg['n']:
            continue
        tot = agg['d_dir'] + agg['d_vega'] + agg['d_theta'] + agg['resid']
        _log('SUM', '归因汇总 %s：方向%+.1f（%.0f%%）Vega%+.1f（%.0f%%）Theta%+.1f（%.0f%%）'
                    '残差%+.1f（%.0f%%）= %+.1f 元 | n=%d，符号口径见脚本头 O3' % (
            rn, agg['d_dir'], (agg['d_dir'] * 100.0 / tot) if tot else 0.0,
            agg['d_vega'], (agg['d_vega'] * 100.0 / tot) if tot else 0.0,
            agg['d_theta'], (agg['d_theta'] * 100.0 / tot) if tot else 0.0,
            agg['resid'], (agg['resid'] * 100.0 / tot) if tot else 0.0,
            tot, agg['n']), force=True)
    _log('SUM', '=' * 64, force=True)
    _log('SUM', '合计（两标的）：已实现 %+.1f 元 | 浮动 %+.1f 元 | 合计 %+.1f 元' % (
        st['realized'], _unrealized(C), total), force=True)
    _fric = st['fee'] + st['spread']
    _log('SUM', '成本：权利金支出 %.1f 元 | 手续费 %.1f | 价差 %.1f | 摩擦合计 %.1f 元（占权利金 %.2f%%）' % (
        st['premium_paid'], st['fee'], st['spread'], _fric,
        (_fric * 100.0 / st['premium_paid']) if st['premium_paid'] else 0.0), force=True)
    _log('SUM', '  口径：买开 %.2f/张（推定，未单独实测）+ 卖平 %.2f/张（实测）+ '
                '价差 %.2f/张/边（回测无盘口）' % (
        FEE_OPEN, FEE_CLOSE, SPREAD_TICK_YUAN), force=True)
    if S.logpath:
        _log('SUM', '日志文件 -> %s' % S.logpath, force=True)
    else:
        _log('SUM', '日志未落盘：本轮只有窗口输出', force=True)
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


def _bt_in_range():
    if not _BT['on']:
        return True
    ymd = _BT['ymd']
    return int(BT_START) <= ymd <= int(BT_END)


def init(C):
    _reset_state()
    _PICK_LAST.clear()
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
    _log('INIT', '%s start | build=%s | backtest=%r | acct=%r | type=%s | live_confirm=%r' % (
        VERSION_LABEL, BUILD, _gv(C, 'do_back_test', False), S.acct, S.acct_type,
        _g('LIVE_CONFIRM', LIVE_CONFIRM)), force=True)
    if BT_ONLY and not _BT['on']:
        S.blocked = 1
        _log('INIT', 'BT_ONLY=1：非回测形态 -> handlebar 全部跳过。'
                     '请把文件顶部 BT_ONLY 改成 0，或在「模型研究」下新建策略', force=True)
    _log('INIT', '标的=%s | 周期=%s 多周期=%s | Setup=%d | EMA%d 过滤 %.2f%% | '
                 'Call虚%d档 止盈%.0f%% | Put虚%d档 止盈%.0f%% | 额度 C%d/P%d | '
                 '到期档 DTE≈%d [%d,%d] | 可选月份=%s | 结清模式=%d' % (
        ','.join(SYMBOLS), SIGNAL_PERIOD, str(PERIODS), TD_SETUP_PERIOD,
        EMA_N, EMA_OFFSET_PCT, CALL_OTM_STEPS, CALL_TP_PCT,
        PUT_OTM_STEPS, PUT_TP_PCT, CALL_MAX_LOTS, PUT_MAX_LOTS,
        TARGET_DTE, MIN_ENTRY_DTE, MAX_ENTRY_DTE, _months_label(),
        _settle_mode()), force=True)
    _log('INIT', '每信号 %d 张 | 同合约上限=%s | 资金动用 %.0f%% | '
                 '买开 %.2f/张 卖平 %.2f/张' % (
        LOTS_PER_SIGNAL, ('不限' if MAX_PER_CONTRACT <= 0 else str(MAX_PER_CONTRACT)),
        CASH_USE_PCT, FEE_OPEN, FEE_CLOSE), force=True)
    _log('INIT', '观测层：归因=%s（明细=%s）| 到期结清模式=%d（%s）' % (
        ('开' if _attr_on() else '关'), 
        ('开' if _i(_g('ATTR_DETAIL', ATTR_DETAIL)) > 0 else '关'),
        _settle_mode(),
        '尾盘内在价值 HHMM>=%d' % _i(_g('EXPIRE_SETTLE_HM', EXPIRE_SETTLE_HM))
        if _settle_mode() > 0 else 'v1_1 现状：DTE<=0 当根 bar'), force=True)
    # 标的可用性探针：取不到 1m 的标的必须显式告警（不得静默空跑）
    chk = _bars_multi(C, list(SYMBOLS), '1m', 5)
    for u in SYMBOLS:
        rows = chk.get(_norm_code(u)) or []
        if rows:
            _log('INIT', '数据检查 %s OK 末根 %s c=%.4f' % (
                u, _bar_str(_t14(rows[-1])), _f(rows[-1]['c'])), force=True)
        else:
            _log('INIT', '[WARN] 数据检查 %s 取不到 1m K 线 -> 该标的本轮不会出信号' % u,
                 force=True)


def _check_period(C):
    """主图周期必须是 1 分钟（多周期由 1m 合成）"""
    p = str(_gv(C, 'period', '') or '').lower()
    if p and p != '1m' and not S.period_warned:
        S.period_warned = 1
        _log('INIT', '[WARN] 主图周期=%r 非 1m：本策略按 1 分钟 bar 合成多周期，'
                     '请把主图切到 1 分钟' % (p,), force=True)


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
        if not _bt_in_range():
            # 区间之前只推进状态（EMA/信号去重），不交易：让 EMA610 有预热
            try:
                _signals(C)
            except BaseException:
                pass
            return
        S.st['bars'] += 1
        cur = _ymd_now() * 10000 + _hhmm_now()
        if not S.st['first_bar'] or cur < S.st['first_bar']:
            S.st['first_bar'] = cur
        if cur > S.st['last_bar']:
            S.st['last_bar'] = cur
    else:
        try:
            if not C.is_last_bar():
                return
            if not _in_session():
                return
        except BaseException:
            pass
        # 实盘按分钟去重：同一分钟内 handlebar 会被多次调用
        lk = '%08d%04d' % (_ymd_now(), _hhmm_now())
        if lk == S.live_key:
            return
        S.live_key = lk

    # 日切
    d = _ymd_now()
    if S.day == 0:
        S.day = d
    elif d != S.day:
        _day_summary(C, S.day)
        S.day = d
        S.entries_today = 0
        S.st['days'] += 1
        # 去重键只保留当天（否则长回测会无限增长）
        if len(S.fired) > 8000:
            keep = {}
            for kk in S.fired:
                if len(kk) >= 4 and str(kk[3])[:8] >= str(d):
                    keep[kk] = 1
            S.fired = keep

    # 出场（先平后开）
    try:
        _do_exits(C)
    except BaseException as e:
        _log('ERR', '出场异常 %s: %s' % (type(e).__name__, str(e)[:120]), force=True)

    if _i(_g('ORDER_MAX_FAIL', ORDER_MAX_FAIL)) > 0 and \
            S.fail_streak >= _i(_g('ORDER_MAX_FAIL', ORDER_MAX_FAIL)):
        # 降噪：同一失败状态只打首条，其余按 bar 累计进统计（不静默）
        if not S.fail_logged:
            S.fail_logged = 1
            _log('ERR', '连续下单失败 %d 次，本 bar 停止开仓（同状态后续只累计不刷屏）'
                 % S.fail_streak, force=True)
        else:
            S.st['ord_fail_bars'] = S.st.get('ord_fail_bars', 0) + 1
    elif _can_trade(C):
        try:
            sig = _signals(C)
        except BaseException as e:
            _log('ERR', '信号异常 %s: %s' % (type(e).__name__, str(e)[:120]), force=True)
            sig = {}
        for undl in SYMBOLS:
            s = sig.get(undl) or {}
            sigs = s.get('sigs') or []
            if not sigs:
                continue
            spot = _spot(C, undl)
            if spot <= 0:
                _log('SPOT', '%s 取不到现价 -> 本 bar 跳过开仓' % undl,
                     key='SP' + undl + str(d), force=False)
                continue
            su = _st_of(undl)
            for period, kind, bt in sigs:
                if kind == 'B':
                    su['b_sig'] += 1
                    S.st['b_sig'] += 1
                    if not _ema_pass(s.get('close'), s.get('ema')):
                        su['b_blocked_ema'] += 1
                        S.st['b_blocked_ema'] += 1
                        _log('FILTER', '%s B%d 被 EMA%d 拦：close=%.4f > EMA=%.4f*(1-%.2f%%)' % (
                            undl, period, EMA_N, _f(s.get('close')), _f(s.get('ema')),
                            _f(EMA_OFFSET_PCT)), key='EF' + undl + str(period), force=False)
                        continue
                    _open_call(C, undl, period, spot)
                else:
                    su['s_sig'] += 1
                    S.st['s_sig'] += 1
                    _open_put(C, undl, period, spot)
        if S.entries_today > 0:
            S.fail_streak = 0
            S.fail_logged = 0

    # 终局（回测）：最后一根 bar 或走到 BT_END -> 收尾摘要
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
