# -*- coding: utf-8 -*-
"""CP588000 复刻版（买方双腿，QMT 内置 Python 策略）

用途
----
把外部报告「CP588000」描述的策略在 QMT 里原样跑一遍，看实际效果。
复刻依据是**策略描述**，不是对方交付的代码（对方代码 signals 恒空、EMA610 未接线、
无到期结算，本身不可能成交，见评审记录）。

策略本体（照描述逐条实现）
--------------------------
1. 标的 588000.SH，主图 1 分钟；用 1m K 线合成 2/3/5/8 分钟周期。
2. 各周期独立判 TD Setup 9：
     Buy  Setup 9（连续 9 根 close < close[4]） = 合格 B
     Sell Setup 9（连续 9 根 close > close[4]） = 合格 S
   计数属「首次穿越」口径：本周期首次到达 9 才算一次信号，累加期不再重复触发。
   计数按交易日切分（隔夜从 0 重数），与云端 A 股 TD 口径一致。
3. B 信号额外要求 1 分钟 EMA610 过滤：close <= EMA610 * (1 - 0.5%)（只过滤 B，不过滤 S）。
4. 合约：季度期权（三个月到期）——在季月（3/6/9/12）里选 DTE 最接近 90 天、
   且落在 [MIN_ENTRY_DTE, MAX_ENTRY_DTE] 内的到期月。
5. Call 档位轮转：每遇一个合格 B，按
     虚3 → 虚2 → 虚1 → 虚3 → 虚2 → 虚1
   循环取档（虚 = 行权价高于现价的虚值 call）。
   v1_1 起 MIN_CALL_OTM=1 ⇒ 只买虚值档，原序列里的 ATM(0) 与实1~实3 被过滤掉。
   动因（v1 回测实测）：50 手里有 10 手买在实1~实3，19,903 元中 12,000 元是内在价值、
   delta≈0.85~0.95，标的从 1.70 跌到 1.25 时这 10 手是主要亏损放大器；
   实值 call 等于用期权价买正股，违背「买 call 赌波动/右尾」的定位。
6. 开仓手数：1/2/3/5/8 分钟周期分别开 1/2/3/5/8 手（同一信号周期各开各的）。
7. 每遇合格 S：卖 put 档位 = 虚10（行权价低于现价 10 个档位），开 1 手（PUT_LOTS）。
8. 出场：Call 权利金较开仓均价上涨 >= CALL_TP_PCT(35%) 即卖出平仓；
   Put 永不平仓（PUT_TP_PCT=0），一直持有到到期。
9. 上限：Call 合计 50 手、Put 合计 100 手。
10. 不设止损（描述里没有）；买方最大亏损 = 已付权利金。
11. 到期：QMT 回测没有到期结算，本脚本自建账本，到期日按最后成交价结清
    （无价则按内在价值），并记一行「到期」。

口径说明（与生产脚本 v5_6 的差别）
----------------------------------
* 本脚本是**买方**：买入开仓 op=50、卖出平仓 op=51（上交所 ETF 期权四枚举）。
  v5_6 是卖方（52/53）。
* 盈亏以**自建账本**为准（平台余额对期权义务仓不可靠，对权利仓也不含权利金口径），
  平台虚拟账号只用于成交复核与资金门。
* 价差成本按 SPREAD_TICK_YUAN 元/张逐笔扣（回测无盘口；买方开仓付 ask、平仓吃 bid，
  各 1 个 tick ⇒ 往返按 1 元/张 记为 1 tick 单边、合计 2 次单边）。
  v1_2 起**开仓即计**：v1_1 只在平仓时累加，0 平仓的轮次成本行恒显示 0.0（误导）。
* 手续费：买方开仓按实测口径 FEE_OPEN=0.00、平仓 FEE_CLOSE=1.70 元/张
  （卖方实测「卖开 0.00 / 买平 1.70」；买方开仓未单独实测，按同一费率结构记为 0，
   如需保守可把 FEE_OPEN 改成 1.70 复跑对比）。
  终局成本行拆「开仓/平仓/到期」三档，并同时打印保守档（买开也收 1.70）参照值。

运行方式
--------
* 回测：「模型研究」类型下新建策略 → 主图 588000.SH、周期 1 分钟 → 排入本代码 →
  面板设回测区间（面板控制时钟范围、代码 START/END 控制取数窗口，二者 AND）。
* 实盘：BT_ONLY=0 且 LIVE_CONFIRM=1 才会真下单；默认 LIVE_CONFIRM=0 = 只记意图。
* 改参数一律改文件顶部常量后停策略 → 重启（QMT 面板不会自动生成同名参数项）。

BUILD 变更历史
--------------
20261203-1800  v1 首版：复刻描述口径（多周期 Setup 9 + EMA610 过滤 + 季度期权 +
                    档位轮转(只买虚值) + 35% 止盈 + Put 永不平 + 自建账本/到期结清）
20261204-0030  v1_2 只改可观测性（零决策影响、零入场/出场/仓位变更）：
                    ① 终局「区间」改读**实际首末评估 bar**（v1_1 打印 BT_START~BT_END
                      常量，会被误读成「回测了 11 个月」）；取数窗口另起一行标注为配置值
                    ② 成本行接上**开仓侧摩擦**——v1_1 只在 _led_close 累加 fee/spread，
                      0 平仓时成本行恒为 0.0；现开仓即计 FEE_OPEN 与单边价差，并按
                      开仓/平仓/到期三档拆开、标口径来源 + 保守档参照
20261204-0052  v1_3 只改可观测性（零决策影响、零入场/出场/仓位变更）：
                    ① BT.DAY 标签错一天 —— 日切时标签取的是**新的一天**（如 08-07 09:30
                      打「日终 20260807」），而统计口径是刚结束的上一交易日（08-06）；
                      现传 S.day（被汇总日），并在终局补打最后一个交易日的 DAY 行
                    ② put 备注「虚10」是硬编码字符串，改 PUT_OTM_STEPS 后日志照旧；
                      现按**实际达成档位**打印（夹到链条端点时显示真实档数），
                      call 侧「档%+d」同改
                    ③ put 的「选档失败 / 无报价」原先**静默 return**（v1_1 实测 220 个
                      S 信号只成交 73 手、147 笔无任何原因行）；现所有跳过路径都落
                      计数与（去重）日志，BT.SUM 按腿输出闭合式
                      「信号 = 开 + 各拦截」，残差恒为 0，杜绝静默
                    ④ 新增选档诊断行（虚值% / 档位 j/n / 是否夹紧），key 去重后每天每
                      合约最多一行
20261204-0120  v1_4 A2 批：只改可观测性（零决策影响、零入场/出场/仓位变更）：
                    ① 「无报价」路径原先只打合约号（BT.BUY 无报价 xxx -> 跳过），
                      看不到当时的虚值% / 档位 / DTE —— 补一行 BT.PICK 诊断，
                      内容与成功选档一致但 px=0 并标 [无报价]
                    ② 该诊断用独立去重 key（PKQ vs PK）：同合约当天先成功选档过，
                      后面没报价那次仍会打出来，不被去重吞掉
"""

BUILD = '20261204-0120'
VERSION_LABEL = 'cp588000_v1_4'
STRAT_TAG = 'CP588'

# ====================== 0. 运行开关 ======================
BT_ONLY = 0            # 1 = 只在回测形态运行（实盘/模拟信号全部跳过）
LIVE_CONFIRM = 0       # 实盘第二道锁：1 才真下单；0 = 只记意图（回测不受影响）
LOG_DIR = ''           # '' = 自动挑可写目录（USERPROFILE/TEMP/TMP\qmt_export）；回测日志落唯一文件名
LOG_LEVEL = 1          # 2=内容变化就打 / 1=每 key 每天 1 行 / 0=只计数
PASSORDER_QUICK = 2

# ====================== 1. 策略参数（写死） ======================
UNDL = '588000.SH'
SIGNAL_PERIOD = '1m'
PERIODS = (1, 2, 3, 5, 8)
LOTS_BY_PERIOD = {1: 1, 2: 2, 3: 3, 5: 5, 8: 8}

TD_SETUP_PERIOD = 9        # Setup 阈值（DeMark 标准 9）
TD_CMP_LEN = 4             # 比较长度（close vs close[4]）

EMA_N = 610                # 1 分钟 EMA 周期
EMA_OFFSET_PCT = 0.5       # B 信号要求 close <= EMA*(1-0.5%)
EMA_SEED_BARS = 3200       # 首根 bar 预取根数（5*tau=5*611/2≈1528，取 2 倍余量）

CALL_TP_PCT = 35.0         # call 权利金上涨 35% 卖出平仓
PUT_TP_PCT = 0.0           # put 永不平（0=关闭）；填 600 实际上也不会触发
MIN_CALL_OTM = 1           # call 最小档位：>=1 只买虚值；0=允许 ATM；负=允许实值
CALL_MAX_LOTS = 50         # call 合计手数上限
PUT_MAX_LOTS = 100         # put 合计手数上限
PUT_LOTS = 1               # 每个 S 信号开 put 的手数
PUT_OTM_STEPS = 10         # put 档位：虚 10

TARGET_DTE = 90            # 季度期权（三个月到期）
MIN_ENTRY_DTE = 40
MAX_ENTRY_DTE = 140
QUARTER_MONTHS = (3, 6, 9, 12)

CASH_USE_PCT = 50.0        # 可用资金最多动用比例（描述：50% 自由现金）
FEE_OPEN = 0.00            # 元/张（买方开仓；卖方实测口径 0.00）
FEE_CLOSE = 1.70           # 元/张（买方平仓；实测 1.70）
SPREAD_TICK_YUAN = 1.0     # 元/张，单边近似（1 个 tick）
UNIT = 10000               # 每张份数（A 股 ETF 期权 10000；真实值从 OptUnit 读）

BT_START = 20260105        # 回测取数窗口起点（YYYYMMDD）
BT_END = 20261127          # 必须等于本地 1m 数据最后一天，否则终局摘要不触发
BT_EOD_HM = 1459           # 日终时刻（HHMM）

BARS_FETCH = 600           # 每根 bar 拉取的 1m 根数（覆盖 2 个交易日的 8m 桶）
ORDER_MAX_FAIL = 3         # 连续下单失败上限（超了本轮停手）

ACCOUNT_FALLBACK = ''
ACCOUNT_TYPE = 'STOCK_OPTION'


# ====================== 2. 状态 ======================
class _S(object):
    pass


S = _S()
S.blocked = 0
S.logf = None
S.logpath = ''
S.acct = ''
S.acct_type = ACCOUNT_TYPE
S.day = 0
S.day_reported = 0
S.entries_today = 0
S.fail_streak = 0
S.period_warned = 0
S.chip_warned = 0
S.live_key = ''
S.ema_warned = 0
S.avail_warned = 0

# 账本：code -> {'right','qty','avg','open_ymd','open_hm','mult','strike','exp','open_px','lots'}
S.led = {}
# 已触发过的信号键 (period, bucket_end_t)
S.fired = {}
S.call_cycle = 0
S.call_lots = 0
S.put_lots = 0
S.ema = None
S.month_cache = {}
S.chain_cache = {}
S.strike_cache = {}
S.spot_cache = {}

# 统计
S.st = {
    'b_sig': 0, 'b_blocked_ema': 0, 's_sig': 0,
    'call_open': 0, 'call_lots': 0, 'call_tp': 0,
    'put_open': 0, 'put_lots': 0,
    'expire': 0, 'expire_zero': 0,
    'fail': 0, 'cash_block': 0, 'cap_block': 0, 'no_chain': 0,
    'skip_nopick': 0, 'skip_px0': 0,
    'realized': 0.0, 'fee': 0.0, 'spread': 0.0, 'premium_paid': 0.0,
    'fee_open': 0.0, 'fee_close': 0.0, 'fee_expire': 0.0,
    'spread_open': 0.0, 'spread_close': 0.0,
    'lots_close': 0, 'lots_expire': 0,
    'max_call_lots': 0, 'max_put_lots': 0,
    'bars': 0, 'days': 0, 'first_bar': 0, 'last_bar': 0,
}

# 分腿拦截台账（唯一来源）：信号 = 开仓 + 各拦截，残差必须为 0
_LEG_NEW = lambda: {'sig': 0, 'open': 0, 'cap': 0, 'no_chain': 0,
                    'nopick': 0, 'px0': 0, 'cash': 0, 'fail': 0}
S.leg = {'C': _LEG_NEW(), 'P': _LEG_NEW()}

_BT = {'on': False, 'ymd': 0, 'hm': 0, 'closed': 0, 'eod_done': 0}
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


def _undl_exch():
    """标的所属市场 -> 期权代码后缀（SHO/SZO）

    不能用代码首位猜：深/沪期权的认购、认沽编号段不同，猜错会让
    get_option_detail_data 拿不到合约 -> 链为空 -> 永不开仓。
    """
    u = str(UNDL or '').upper()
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
        e = _undl_exch() if c[:1] != '9' else 'SZO'
    return c + '.' + e


def _now():
    import time
    return time.localtime()


def _ts():
    import time
    return time.time()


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
    """YYYYMMDDHHMM -> 'YYYY-MM-DD HH:MM'（0 显示为 '-'）"""
    v = _i(v)
    if v <= 0:
        return '-'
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
        ey, em, ed = int(exp_ymd) // 10000, (int(exp_ymd) // 100) % 100, int(exp_ymd) % 100
        t = today_ymd or _ymd_now()
        ty, tm, td = t // 10000, (t // 100) % 100, t % 100
        return _days_from_civil(ey, em, ed) - _days_from_civil(ty, tm, td)
    except BaseException:
        return -1


def _safe(tag, fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except BaseException as e:
        _log(tag, 'EXC %s: %s' % (type(e).__name__, str(e)[:120]), key=tag + 'X', force=True)
        return None


def _ym_add(ym, k):
    y, m = int(ym) // 100, int(ym) % 100
    mm = m + k
    yy = y + (mm - 1) // 12
    mm = (mm - 1) % 12 + 1
    return '%04d%02d' % (yy, mm)


# ====================== 4. 日志 ======================
def _open_log():
    """回测日志落唯一文件名（QMT 沙箱只放行新建，覆盖已存在文件会被拒）

    LOG_DIR 非空 -> 优先用它；为空 -> 自动挑可写目录
    （USERPROFILE / TEMP / TMP 下的 qmt_export，最后兜底 C:\\Windows\\Temp\\qmt_export）
    注：早期版本 LOG_DIR='' 被当成“关闭落盘”，导致全程只有窗口输出、找不到文件。
    """
    import os
    import time
    stamp = time.strftime('%Y%m%d_%H%M%S')
    tag = BUILD.replace('-', '')
    bases = []
    if LOG_DIR:
        bases.append(LOG_DIR)
    for k in ('USERPROFILE', 'TEMP', 'TMP'):
        v = os.environ.get(k, '')
        if v:
            d = os.path.join(v, 'qmt_export')
            if d not in bases:
                bases.append(d)
    tail = 'C:\\Windows\\Temp\\qmt_export'
    if tail not in bases:
        bases.append(tail)
    bad = []
    for d in bases:
        try:
            os.makedirs(d, exist_ok=True)
        except BaseException as e:
            bad.append('%s (mkdir %s)' % (d, type(e).__name__))
        for i in range(1, 30):
            name = 'qmt_cp588_%s_%s%s.log' % (tag, stamp, '' if i == 1 else '_%d' % i)
            p = os.path.join(d, name)
            try:
                if os.path.exists(p):
                    continue
            except BaseException:
                pass
            for enc in ('utf-8-sig', 'gbk', None):
                try:
                    f = open(p, 'w', encoding=enc) if enc else open(p, 'w')
                except BaseException as e:
                    bad.append('%s (%s)' % (p, type(e).__name__))
                    continue
                try:
                    f.write('===== CP588000 复刻回测日志 %s BUILD=%s =====\n' % (_ymd_now(), BUILD))
                    f.flush()
                except BaseException as e:
                    bad.append('%s (write %s)' % (p, type(e).__name__))
                    continue
                S.logpath = p
                print('[%s][LOG] 日志落盘 -> %s' % (STRAT_TAG, p))
                for b in bad[:6]:
                    print('[%s][LOG]   跳过 %s' % (STRAT_TAG, b))
                return f
    print('[%s][LOG] 所有候选目录都写不了 -> 本轮回测只有窗口输出' % STRAT_TAG)
    for b in bad[:12]:
        print('[%s][LOG]   %s' % (STRAT_TAG, b))
    return None


def _log(tag, msg, key=None, force=False):
    if _BT['on'] and not tag.startswith('BT'):
        tag = 'BT.' + tag
    if key is not None and not force:
        lv = _i(_g('LOG_LEVEL', LOG_LEVEL))
        d = _ymd_now()
        rec = _PRN.get(key)
        if lv >= 2:
            if rec is not None and rec[0] == d and rec[1] == msg:
                return
            _PRN[key] = [d, msg, 0]
        else:
            if rec is not None and rec[0] == d:
                rec[2] += 1
                return
            _PRN[key] = [d, '' if lv == 0 else msg, 0]
            if lv == 0:
                _PRN[key][2] = 1
                return
    try:
        print('[%s][%s] %s' % (STRAT_TAG, tag, msg))
    except BaseException:
        pass
    if S.logf is not None:
        try:
            S.logf.write('[%08d%04d][%s] %s\n' % (_BT['ymd'], _BT['hm'], tag, msg))
            S.logf.flush()
        except BaseException as e:
            # 写盘失败不能静默：置空并喊一次，之后只走窗口
            S.logf = None
            try:
                print('[%s][LOG] 写盘失败(%s) -> 之后只输出到窗口' % (
                    STRAT_TAG, type(e).__name__))
            except BaseException:
                pass


# ====================== 5. 数据层 ======================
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


def _spot(C):
    d = _ymd_now()
    c = S.spot_cache.get(d)
    if c is not None and c > 0:
        return c
    rows = _bars(C, UNDL, '1m', 2)
    if not rows:
        return 0.0
    px = _f(rows[-1]['c'])
    if px > 0:
        S.spot_cache[d] = px
    return px


def _months_ahead(n=7):
    t = _now()
    if _BT['on'] and _BT['ymd'] > 0:
        y, m = _BT['ymd'] // 10000, (_BT['ymd'] // 100) % 100
    else:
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


def _chain(C, month):
    """该月 call/put 合约 -> ({'C': [(code,detail)], 'P': [...]})

    认沽/认购识别用 P 列表 vs C 列表差集做校验：两列表完全相同说明客户端不支持
    按方向过滤 -> fail-closed 返回空（宁可不开仓，绝不把 put 当 call 买）。
    """
    key = month
    c = S.chain_cache.get(key)
    if c is not None:
        return c
    lp = _safe('CHAIN', C.get_option_list, UNDL, month, 'P', True) or []
    lc = _safe('CHAIN', C.get_option_list, UNDL, month, 'C', True) or []
    sp = set([str(x) for x in lp])
    sc = set([str(x) for x in lc])
    empty = {'C': [], 'P': []}
    if not sp and not sc:
        S.chain_cache[key] = empty
        return empty
    if sp == sc:
        _log('CHAIN', 'FAIL-CLOSED %s opttype 过滤无效（P==C 共 %d）' % (month, len(sp)),
             key='CF' + month, force=True)
        S.chain_cache[key] = empty
        return empty
    out = {'C': [], 'P': []}
    exch = _undl_exch()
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


def _pick_month(C):
    """季度期权（三个月到期）：季月里 DTE 最接近 TARGET_DTE 且落在窗口内的月份"""
    today = _ymd_now()
    best = None
    for ym in _months_ahead(7):
        if int(ym[4:6]) not in QUARTER_MONTHS:
            continue
        ch = _chain(C, ym)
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
        return None, 0
    return best[1], best[2]


def _strikes(C, month, right):
    """该月该方向的行权价表：[{'code','k','d'}]，按 k 升序"""
    key = (month, right)
    c = S.strike_cache.get(key)
    if c is not None:
        return c
    ch = _chain(C, month)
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


def _pick_strike(rows, spot, offset):
    """offset = 相对 ATM 的档位偏移（正 = 更高行权价）。超出链条则夹到端点"""
    i = _atm_idx(rows, spot)
    if i < 0:
        return None
    j = i + int(offset)
    _PICK_LAST['i'] = i
    _PICK_LAST['want'] = int(offset)
    _PICK_LAST['n'] = len(rows)
    _PICK_LAST['clamped'] = 0
    if j < 0:
        j = 0
        _PICK_LAST['clamped'] = -1
    if j >= len(rows):
        j = len(rows) - 1
        _PICK_LAST['clamped'] = 1
    _PICK_LAST['got'] = j - i
    return rows[j]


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
    因此只需从 i 往回数命中，不必算完整序列（回测 3.5 万根时省 2 个量级）。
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


def _setup_counts(closes, days, cmp_len, sell=False):
    """TD Setup 计数（按交易日切分，隔夜从 0 重数）

    Buy : close < close[cmp_len] 连续累计；Sell: close > close[cmp_len]。
    计数单调累加到 9 以上，条件不满足（含相等）即归零。
    """
    out = []
    cnt = 0
    cur_day = None
    di = 0
    for i in range(len(closes)):
        d = days[i]
        if d != cur_day:
            cur_day = d
            cnt = 0
            di = 0
        if di >= cmp_len:
            c = closes[i]
            p = closes[i - cmp_len]
            hit = (c > p) if sell else (c < p)
            cnt = cnt + 1 if hit else 0
        else:
            cnt = 0
        out.append(cnt)
        di += 1
    return out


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


# ====================== 7. 账本 ======================
def _mult_of(d):
    u = _i(d.get('OptUnit', 0))
    return u if u > 0 else UNIT


def _led_open(C, code, right, lots, px, d):
    rec = S.led.get(code)
    mult = _mult_of(d)
    if rec is None:
        rec = {'code': code, 'right': right, 'qty': 0, 'avg': 0.0, 'mult': mult,
               'strike': _f(d.get('OptExercisePrice', 0)),
               'exp': d.get('ExpireDate'), 'open_ymd': _ymd_now(), 'open_hm': _hhmm_now()}
        S.led[code] = rec
    tot = rec['qty'] + lots
    if tot > 0:
        rec['avg'] = (rec['avg'] * rec['qty'] + px * lots) / float(tot)
    rec['qty'] = tot
    if right == 'C':
        S.call_lots += lots
        S.st['call_open'] += 1
        S.st['call_lots'] += lots
        if S.call_lots > S.st['max_call_lots']:
            S.st['max_call_lots'] = S.call_lots
    else:
        S.put_lots += lots
        S.st['put_open'] += 1
        S.st['put_lots'] += lots
        if S.put_lots > S.st['max_put_lots']:
            S.st['max_put_lots'] = S.put_lots
    S.st['premium_paid'] += px * mult * lots
    # v1_2：开仓侧摩擦即刻入账（v1_1 只在平仓时累加，0 平仓轮次成本行恒 0.0）
    fo = FEE_OPEN * lots
    so = SPREAD_TICK_YUAN * lots
    S.st['fee'] += fo
    S.st['spread'] += so
    S.st['fee_open'] += fo
    S.st['spread_open'] += so


def _led_close(code, px, reason, fee_per_lot=None, spread=None, bucket='close'):
    """按当前价全部平掉该合约持仓，返回已实现盈亏

    fee_per_lot=None 用 FEE_CLOSE；到期结清传 0（行权费实测 0.00）
    bucket='close'|'expire' 只影响成本分项统计，不改盈亏
    """
    rec = S.led.get(code)
    if rec is None or rec['qty'] <= 0:
        return 0.0
    qty = rec['qty']
    mult = rec['mult'] or UNIT
    gross = (px - rec['avg']) * mult * qty
    fp = FEE_CLOSE if fee_per_lot is None else fee_per_lot
    fee = fp * qty
    spr = (SPREAD_TICK_YUAN if spread is None else spread) * qty
    pnl = gross - fee - spr
    S.st['realized'] += pnl
    S.st['fee'] += fee
    S.st['spread'] += spr
    if bucket == 'expire':
        S.st['fee_expire'] += fee
        S.st['lots_expire'] += qty
    else:
        S.st['fee_close'] += fee
        S.st['spread_close'] += spr
        S.st['lots_close'] += qty
    if rec['right'] == 'C':
        S.call_lots = max(0, S.call_lots - qty)
    else:
        S.put_lots = max(0, S.put_lots - qty)
    rec['qty'] = 0
    del S.led[code]
    _log('EXIT', '%s %s x%d 均价%.4f 平@%.4f 净%+.1f元 | %s' % (
        rec['right'], code, qty, rec['avg'], px, pnl, reason), force=True)
    return pnl


def _unrealized(C):
    if not S.led:
        return 0.0
    pxs = _last_px_map(C, list(S.led.keys()))
    tot = 0.0
    for code, rec in S.led.items():
        px = pxs.get(code, 0.0)
        if px <= 0:
            continue
        tot += (px - rec['avg']) * (rec['mult'] or UNIT) * rec['qty']
    return tot


# ====================== 8. 执行层 ======================
def _can_trade():
    if _BT['on']:
        return True
    return _i(_g('LIVE_CONFIRM', LIVE_CONFIRM)) == 1


def _tdetail(C, kind, acct_type=None):
    fn = globals().get('get_trade_detail_data')
    if fn is None:
        return []
    try:
        return fn(S.acct, acct_type or S.acct_type, kind) or []
    except BaseException:
        return []


def _pos_qty(C, code):
    """该合约的平台持仓手数（不分方向，仅用于成交复核/诊断）"""
    code = _norm_code(code)
    tot = 0
    for p in _tdetail(C, 'position'):
        c = _norm_code(_gv(p, 'm_strInstrumentID', ''), _gv(p, 'm_strExchangeID', ''))
        if c == code:
            tot += _i(_gv(p, 'm_nVolume', 0))
    return tot


def _avail(C):
    """可用资金：不同券商资金在不同账号类型下，两种都试，取较大者"""
    best = 0.0
    for t in (S.acct_type, 'STOCK'):
        lst = _tdetail(C, 'account', t)
        if not lst:
            continue
        try:
            v = _f(_gv(list(lst)[0], 'm_dAvailable', 0))
        except BaseException:
            v = 0.0
        if v > best:
            best = v
    return best


def _passorder(op, code, qty, px, remark, C):
    fn = globals().get('passorder')
    if fn is None:
        _log('ORDER', 'passorder 不存在（模型研究/模拟模式？）', key='NP', force=True)
        return None
    code = _norm_code(code)
    px = round(px, 4)
    r = _safe('ORDER', fn, op, 1101, S.acct, code, 11, px, int(qty),
              STRAT_TAG, _i(_g('PASSORDER_QUICK', PASSORDER_QUICK)), remark, C)
    if r is None and _BT['on']:
        r = _safe('ORDER', fn, op, 1101, S.acct, code, 11, px, int(qty), C)
    return r


def buy_open(C, code, lots, px, remark):
    """买入开仓（op=50，上交所 ETF 期权）"""
    if lots <= 0 or px <= 0:
        return None
    if not _can_trade():
        _log('DRY', '本应 买开 %s x%d @%.4f | %s' % (code, lots, px, remark), force=True)
        return None
    before = _pos_qty(C, code)
    _passorder(50, code, lots, px, remark, C)
    ok = True
    if _BT['on']:
        after = _pos_qty(C, code)
        ok = (after - before) >= int(lots)
        if not ok:
            S.st['fail'] += 1
            S.fail_streak += 1
    if ok:
        S.fail_streak = 0
    _log('BUY', '买开 %s x%d @%.4f [%s] | %s' % (
        code, lots, px, '成交' if ok else '未见持仓', remark), force=True)
    if not ok:
        return None
    return 'ok'


def sell_close(C, code, lots, px, remark):
    """卖出平仓（op=51）"""
    if lots <= 0:
        return None
    if not _can_trade():
        _log('DRY', '本应 卖平 %s x%d @%.4f | %s' % (code, lots, px, remark), force=True)
        return None
    before = _pos_qty(C, code)
    _passorder(51, code, lots, px, remark, C)
    ok = True
    if _BT['on']:
        after = _pos_qty(C, code)
        ok = (before - after) >= int(lots)
    return 'ok' if ok else None


# ====================== 9. 开仓判定 ======================
def _ema_feed(C, bars):
    """增量 EMA（每根 1m 收盘只推进一次；首调用用历史窗口播种）"""
    n = _i(_g('EMA_N', EMA_N))
    if S.ema is None:
        S.ema = _Ema(n)
        hist = _bars(C, UNDL, '1m', _i(_g('EMA_SEED_BARS', EMA_SEED_BARS)))
        need = int(5.0 * (n + 1) / 2.0)
        if hist:
            S.ema.seed([_f(x['c']) for x in hist[:-1]])
            S.ema.t = _t14(hist[-2]) if len(hist) >= 2 else ''
        if not S.ema_warned:
            S.ema_warned = 1
            got = len(hist or [])
            _log('EMA', 'EMA%d 播种 %d 根（收敛建议 %d 根）%s' % (
                n, got, need, '' if got >= need else ' ※预热不足，前几日读数会偏'),
                force=True)
    if S.ema is not None:
        for b in bars:
            t = _t14(b)
            if S.ema.t and t <= S.ema.t:
                continue
            S.ema.update(t, _f(b['c']))
    return S.ema.v if S.ema is not None else None


def _ema_now(C, live_shift=0):
    """当前 EMA 值（已由 _ema_feed 每根推进，这里只读）"""
    return S.ema.v if S.ema is not None else None


def _signals(C):
    """返回 {'sigs': [(period, kind, bucket_end_t)], 'close': 最后一根已收盘 1m, 'ema': EMA}

    只认「本桶是当前 bar 最后一根」的桶（整桶收盘语义）：桶结束判据 =
    时段内偏移 % k == 0（早午盘各 120 分钟，2/3/5/8 都能整除，无残桶）。
    未收盘的桶不提前算（partial bar 会把 8m 信号提前/漏报，与云端口径一致）。
    """
    res = {'sigs': [], 'close': 0.0, 'ema': None}
    bars = _bars(C, UNDL, '1m', _i(_g('BARS_FETCH', BARS_FETCH)))
    if len(bars) < 60:
        return res
    if not _BT['on']:
        bars = bars[:-1]          # 实盘：最后一根进行中，丢掉
    if not bars:
        return res
    ema = _ema_feed(C, bars)
    res['ema'] = ema
    last1 = bars[-1]
    res['close'] = _f(last1['c'])

    cmp_len = _i(_g('TD_CMP_LEN', TD_CMP_LEN))
    thr = _i(_g('TD_SETUP_PERIOD', TD_SETUP_PERIOD))
    t_last = _t14(last1)
    hm_last = int(t_last[8:12]) if len(t_last) >= 12 else 0
    sess, off = _sess_off(hm_last)
    if sess == 0:
        return res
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
        key_b = ('B', k, bk[i]['t'])
        key_s = ('S', k, bk[i]['t'])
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
    return res


def _ema_pass(close, ema):
    """B 信号过滤：close <= EMA*(1-offset%)（EMA 缺失 fail-open，但计数）"""
    if ema is None or ema <= 0:
        return True
    off = _f(_g('EMA_OFFSET_PCT', EMA_OFFSET_PCT))
    return close <= ema * (1.0 - off / 100.0)


_CALL_CYCLE_ALL = (3, 2, 1, 0, -1, -2, -3, 3, 2, 1)
# 按 MIN_CALL_OTM 过滤：offset >= MIN_CALL_OTM 才保留（虚值档 offset 为正）
CALL_CYCLE = tuple(o for o in _CALL_CYCLE_ALL if o >= _i(_g('MIN_CALL_OTM', MIN_CALL_OTM)))
if not CALL_CYCLE:            # 兜底：过滤空了就退回最小虚值档，避免除零
    CALL_CYCLE = (_i(_g('MIN_CALL_OTM', MIN_CALL_OTM)),)


def _open_call(C, period, spot):
    """按轮转档位买 call；手数 = LOTS_BY_PERIOD[period]"""
    lg = S.leg['C']
    lg['sig'] += 1
    lots = _i(LOTS_BY_PERIOD.get(period, 1))
    if S.call_lots + lots > _i(_g('CALL_MAX_LOTS', CALL_MAX_LOTS)):
        S.st['cap_block'] += 1
        lg['cap'] += 1
        _log('CAP', 'call 上限拦截：现有 %d + 本次 %d > %d' % (
            S.call_lots, lots, CALL_MAX_LOTS), key='CC', force=False)
        return 0
    month, dte = _pick_month(C)
    if not month:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', '无可用季度合约（季月/DTE 窗口内无链）', key='NM' + str(_ymd_now()), force=True)
        return 0
    rows = _strikes(C, month, 'C')
    if not rows:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', 'call 合约清单为空 inst=%s' % month, key='NE' + str(_ymd_now()), force=False)
        return 0
    off = CALL_CYCLE[S.call_cycle % len(CALL_CYCLE)]
    pick = _pick_strike(rows, spot, off)
    if pick is None:
        S.st['skip_nopick'] += 1
        lg['nopick'] += 1
        _log('PICK', 'C B%d 选档失败（ATM 定位不到，n=%d）' % (period, len(rows)),
             key='NP' + str(month), force=False)
        return 0
    px = _price_of(C, pick['code'])
    if px <= 0:
        S.st['skip_px0'] += 1
        lg['px0'] += 1
        _pick_log('C', period, pick, spot, dte, 0.0, note='无报价')
        _log('BUY', '无报价 %s -> 跳过' % pick['code'], key='NQ' + pick['code'], force=False)
        return 0
    _pick_log('C', period, pick, spot, dte, px)
    cost = px * _mult_of(pick['d']) * lots
    avail = _avail(C)
    if avail <= 0 and not S.avail_warned:
        S.avail_warned = 1
        _log('CASH', '可用资金查询为 0 -> 本次不拦（资金门 fail-open），请确认账号/类型', force=True)
    if avail > 0 and cost > avail * _f(_g('CASH_USE_PCT', CASH_USE_PCT)) / 100.0:
        S.st['cash_block'] += 1
        lg['cash'] += 1
        _log('CASH', '资金不足 %s x%d 需%.0f 可用%.0f' % (
            pick['code'], lots, cost, avail), key='CS', force=True)
        return 0
    tag = 'B%d 档%+d K=%.3f DTE=%d' % (period, _PICK_LAST.get('got', off), pick['k'], dte)
    r = buy_open(C, pick['code'], lots, px, tag)
    if r:
        S.call_cycle = (S.call_cycle + 1) % len(CALL_CYCLE)
        _led_open(C, pick['code'], 'C', lots, px, pick['d'])
        S.entries_today += 1
        lg['open'] += 1
        return lots
    lg['fail'] += 1
    return 0


def _open_put(C, period, spot):
    lg = S.leg['P']
    lg['sig'] += 1
    lots = _i(_g('PUT_LOTS', PUT_LOTS))
    steps = _i(_g('PUT_OTM_STEPS', PUT_OTM_STEPS))
    if S.put_lots + lots > _i(_g('PUT_MAX_LOTS', PUT_MAX_LOTS)):
        S.st['cap_block'] += 1
        lg['cap'] += 1
        _log('CAP', 'put 上限拦截：现有 %d + 本次 %d > %d' % (
            S.put_lots, lots, PUT_MAX_LOTS), key='PC', force=False)
        return 0
    month, dte = _pick_month(C)
    if not month:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', '无可用季度合约（季月/DTE 窗口内无链）', key='NM' + str(_ymd_now()), force=True)
        return 0
    rows = _strikes(C, month, 'P')
    if not rows:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', 'put 合约清单为空 inst=%s' % month, key='NE' + str(_ymd_now()), force=False)
        return 0
    pick = _pick_strike(rows, spot, -steps)
    if pick is None:
        S.st['skip_nopick'] += 1
        lg['nopick'] += 1
        _log('PICK', 'P S%d 选档失败（ATM 定位不到，n=%d）' % (period, len(rows)),
             key='NP' + str(month), force=False)
        return 0
    px = _price_of(C, pick['code'])
    if px <= 0:
        S.st['skip_px0'] += 1
        lg['px0'] += 1
        _pick_log('P', period, pick, spot, dte, 0.0, note='无报价')
        _log('BUY', '无报价 %s -> 跳过（put 腿）' % pick['code'], key='NQ' + pick['code'], force=False)
        return 0
    _pick_log('P', period, pick, spot, dte, px)
    cost = px * _mult_of(pick['d']) * lots
    avail = _avail(C)
    if avail > 0 and cost > avail * _f(_g('CASH_USE_PCT', CASH_USE_PCT)) / 100.0:
        S.st['cash_block'] += 1
        lg['cash'] += 1
        _log('CASH', '资金不足 %s x%d 需%.0f 可用%.0f' % (
            pick['code'], lots, cost, avail), key='CS', force=True)
        return 0
    tag = 'S%d 虚%d K=%.3f DTE=%d' % (period, steps - _PICK_LAST.get('got', -steps), pick['k'], dte)
    r = buy_open(C, pick['code'], lots, px, tag)
    if r:
        _led_open(C, pick['code'], 'P', lots, px, pick['d'])
        S.entries_today += 1
        lg['open'] += 1
        return lots
    lg['fail'] += 1
    return 0


def _pick_log(right, period, pick, spot, dte, px, note=''):
    """选档诊断（去重后每合约每天 1 行）：虚值幅度 + 档位是否被夹紧

    note 非空 = 该档位**未成交**（如无报价），用独立去重 key（PKQ），
    避免同合约当天先成功选档后把失败诊断行吞掉。
    """
    pct = ((spot - pick['k']) / spot * 100.0) if spot > 0 else 0.0
    if right == 'C':
        pct = -pct
    got = _PICK_LAST.get('got', 0)
    want = _PICK_LAST.get('want', 0)
    i = _PICK_LAST.get('i', 0)
    n = _PICK_LAST.get('n', 0)
    clamp = _PICK_LAST.get('clamped', 0)
    mark = ''
    if clamp:
        mark = ' [夹到链条%s：请求档位 %+d，实际 %+d]' % ('底' if clamp < 0 else '顶', want, got)
    tail = (' [%s]' % note) if note else ''
    _log('PICK', '%s %s%d K=%.3f 虚值%+.1f%% 档位 %d/%d(n=%d) DTE=%d px=%.4f%s%s' % (
        right, 'B' if right == 'C' else 'S', period, pick['k'], pct,
        i + got, i, n, dte, px, mark, tail),
        key=('PKQ' if note else 'PK') + str(pick['code']), force=False)


def _price_of(C, code):
    m = _last_px_map(C, [code])
    return _f(m.get(_norm_code(code), 0.0))


# ====================== 10. 出场 ======================
def _do_exits(C):
    if not S.led:
        return
    pxs = _last_px_map(C, list(S.led.keys()))
    today = _ymd_now()
    for code in list(S.led.keys()):
        rec = S.led.get(code)
        if rec is None:
            continue
        px = _f(pxs.get(code, 0.0))
        dte = _dte(rec['exp'], today)
        # 1) 到期结清（QMT 回测无到期结算，自建账本按最后价/内在价值结清）
        if dte is not None and dte <= 0:
            settle = px
            how = '最后成交价'
            if settle <= 0:
                spot = _spot(C)
                if rec['right'] == 'C':
                    settle = max(0.0, spot - rec['strike'])
                else:
                    settle = max(0.0, rec['strike'] - spot)
                how = '内在价值'
            if settle > 0.0001:
                sell_close(C, code, rec['qty'], settle, '到期结清')
            _led_close(code, settle, '到期(%s %.4f, DTE=%d)' % (how, settle, dte),
                       fee_per_lot=0.0, spread=0.0, bucket='expire')
            S.st['expire'] += 1
            if settle <= 0.0001:
                S.st['expire_zero'] += 1
            continue
        # 2) 止盈（call 35%；put 默认关）
        if px <= 0:
            continue
        tp = _f(_g('CALL_TP_PCT', CALL_TP_PCT)) if rec['right'] == 'C' else _f(_g('PUT_TP_PCT', PUT_TP_PCT))
        if tp > 0 and rec['avg'] > 0:
            gain = (px - rec['avg']) / rec['avg'] * 100.0
            if gain >= tp:
                sell_close(C, code, rec['qty'], px, '止盈%+.1f%%' % gain)
                _led_close(code, px, '%s 止盈 %+.1f%% (%.4f->%.4f)' % (
                    rec['right'], gain, rec['avg'], px))
                if rec['right'] == 'C':
                    S.st['call_tp'] += 1


# ====================== 11. 报表 ======================
def _book_text(C):
    un = _unrealized(C)
    return 'call=%d手 put=%d手 已实现%+.1f 浮动%+.1f 合计%+.1f' % (
        S.call_lots, S.put_lots, S.st['realized'], un, S.st['realized'] + un)


def _day_summary(C, ymd):
    """ymd = 被汇总的交易日（日切时传入 S.day 而非当前 ymd，v1_3 修标签错一天）"""
    S.day_reported = ymd
    _log('DAY', '日终 %08d | %s | 今日开仓 %d 次' % (
        int(ymd), _book_text(C), S.entries_today), force=True)


def _final_summary(C):
    st = S.st
    total = st['realized'] + _unrealized(C)
    wr = ''
    closed = st['call_tp'] + st['expire']
    if closed > 0:
        wr = ' 平仓笔数=%d' % closed
    _log('SUM', '=' * 64, force=True)
    _log('SUM', '回测完成 build=%s bars=%d（评估区间 %s ~ %s，交易日 %d）' % (
        BUILD, st['bars'], _bar_str(st['first_bar']), _bar_str(st['last_bar']),
        st['days'] + 1), force=True)
    _log('SUM', '取数窗口 %08d~%08d（BT_START/BT_END，仅决定取数，不代表实际评估区间）' % (
        BT_START, BT_END), force=True)
    _log('SUM', '信号：B=%d（被 EMA610 拦 %d） S=%d' % (
        st['b_sig'], st['b_blocked_ema'], st['s_sig']), force=True)
    _log('SUM', '  入场尝试：Call %d / Put %d（B 减去 EMA 拦后的实际尝试数）' % (
        S.leg['C']['sig'], S.leg['P']['sig']), force=True)
    for _right, _name in (('C', 'Call'), ('P', 'Put ')):
        _lg = S.leg[_right]
        _blk = (_lg['cap'] + _lg['no_chain'] + _lg['nopick'] + _lg['px0'] +
                _lg['cash'] + _lg['fail'])
        _res = _lg['sig'] - _lg['open'] - _blk
        _log('SUM', '  拦截 %s：上限 %d / 无链 %d / 无档位 %d / 无报价 %d / 资金 %d / 下单失败 %d → 残差 %d' % (
            _name, _lg['cap'], _lg['no_chain'], _lg['nopick'], _lg['px0'],
            _lg['cash'], _lg['fail'], _res), force=True)
    _log('SUM', 'Call：开 %d 次 / %d 手，止盈 %d 次，期末持仓 %d 手，峰值 %d 手' % (
        st['call_open'], st['call_lots'], st['call_tp'], S.call_lots, st['max_call_lots']),
         force=True)
    _log('SUM', 'Put ：开 %d 次 / %d 手，期末持仓 %d 手，峰值 %d 手' % (
        st['put_open'], st['put_lots'], S.put_lots, st['max_put_lots']), force=True)
    _log('SUM', '到期结清 %d 笔（其中归零 %d 笔）%s' % (
        st['expire'], st['expire_zero'], wr), force=True)
    _log('SUM', '已实现 %+.1f 元 | 浮动 %+.1f 元 | 合计 %+.1f 元' % (
        st['realized'], _unrealized(C), total), force=True)
    _fric = st['fee'] + st['spread']
    _log('SUM', '成本：权利金支出 %.1f 元 | 手续费 %.1f | 价差 %.1f | 摩擦合计 %.1f 元（占权利金 %.2f%%）' % (
        st['premium_paid'], st['fee'], st['spread'], _fric,
        (_fric * 100.0 / st['premium_paid']) if st['premium_paid'] else 0.0), force=True)
    _log('SUM', '  手续费 = 开仓 %.1f（%.2f/张×%d手）+ 平仓 %.1f（%.2f/张×%d手）+ 到期 %.1f（0.00/张×%d手）' % (
        st['fee_open'], FEE_OPEN, st['call_lots'] + st['put_lots'],
        st['fee_close'], FEE_CLOSE, st['lots_close'],
        st['fee_expire'], st['lots_expire']), force=True)
    _log('SUM', '  价差   = 开仓 %.1f（%.2f/张×%d手）+ 平仓 %.1f（%.2f/张×%d手）［回测无盘口，按 1 tick 近似］' % (
        st['spread_open'], SPREAD_TICK_YUAN, st['call_lots'] + st['put_lots'],
        st['spread_close'], SPREAD_TICK_YUAN, st['lots_close']), force=True)
    _log('SUM', '  口径：买开 %.2f/张 为推定（卖方实测「卖开 0.00 / 买平 1.70」，买方开未单独实测）；保守档（买开也收 %.2f）则手续费 %.1f、摩擦合计 %.1f 元' % (
        FEE_OPEN, 1.70, st['fee'] + 1.70 * (st['call_lots'] + st['put_lots']),
        _fric + 1.70 * (st['call_lots'] + st['put_lots'])), force=True)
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
    rows = _bars(C, UNDL, '1m', 2)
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
    S.blocked = 0
    S.logf = None
    S.acct = str(globals().get('account') or ACCOUNT_FALLBACK or '')
    S.acct_type = str(globals().get('accountType') or ACCOUNT_TYPE)
    S.day = 0
    S.day_reported = 0
    S.entries_today = 0
    S.fail_streak = 0
    S.period_warned = 0
    S.live_key = ''
    S.ema_warned = 0
    S.avail_warned = 0
    S.ema = None
    S.led = {}
    S.fired = {}
    S.call_cycle = 0
    S.call_lots = 0
    S.put_lots = 0
    S.month_cache = {}
    S.chain_cache = {}
    S.strike_cache = {}
    S.spot_cache = {}
    for k in S.st:
        S.st[k] = 0.0 if isinstance(S.st[k], float) else 0
    S.leg = {'C': _LEG_NEW(), 'P': _LEG_NEW()}
    _PICK_LAST.clear()
    _PRN.clear()
    _BT['on'] = bool(_gv(C, 'do_back_test', False))
    _BT['ymd'] = 0
    _BT['hm'] = 0
    _BT['closed'] = 0
    _BT['eod_done'] = 0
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
    _log('INIT', 'UNDL=%s 周期=%s 多周期=%s | Setup=%d | EMA%d 过滤 %.2f%% | '
                 'Call止盈 %.0f%% Put止盈 %.0f%% | 上限 C%d/P%d | 季度 DTE≈%d' % (
        UNDL, SIGNAL_PERIOD, str(PERIODS), TD_SETUP_PERIOD, EMA_N, EMA_OFFSET_PCT,
        CALL_TP_PCT, PUT_TP_PCT, CALL_MAX_LOTS, PUT_MAX_LOTS, TARGET_DTE), force=True)
    _log('INIT', 'Call档位=%s | MIN_CALL_OTM=%d（%s）' % (
        str(CALL_CYCLE), _i(_g('MIN_CALL_OTM', MIN_CALL_OTM)),
        '只买虚值' if _i(_g('MIN_CALL_OTM', MIN_CALL_OTM)) >= 1 else '含 ATM/实值'),
        force=True)


def _check_period(C):
    """主图周期必须是 1 分钟（多周期由 1m 合成）"""
    p = str(_gv(C, 'period', '') or '').lower()
    if p and p != '1m' and not S.period_warned:
        S.period_warned = 1
        _log('INIT', '⚠ 主图周期=%r 非 1m：本策略按 1 分钟 bar 合成多周期，'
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
            # BT_START 之前只推进状态（EMA/信号去重），不交易：让 EMA610 有预热
            try:
                _signals(C)
            except BaseException:
                pass
            return
        S.st['bars'] += 1
        # v1_2：记录实际评估的首末 bar（终局区间标签用它，不再打 BT_START/BT_END 常量）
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
        # 信号去重键只保留当天（否则长回测会无限增长）
        if len(S.fired) > 4000:
            keep = {}
            for kk in S.fired:
                if len(kk) >= 3 and str(kk[2])[:8] >= str(d):
                    keep[kk] = 1
            S.fired = keep

    # 出场（先平后开）
    try:
        _do_exits(C)
    except BaseException as e:
        _log('ERR', '出场异常 %s: %s' % (type(e).__name__, str(e)[:120]), force=True)

    if _i(_g('ORDER_MAX_FAIL', ORDER_MAX_FAIL)) > 0 and \
            S.fail_streak >= _i(_g('ORDER_MAX_FAIL', ORDER_MAX_FAIL)):
        _log('ERR', '连续下单失败 %d 次，本 bar 停止开仓' % S.fail_streak, force=True)
    else:
        # 信号
        try:
            sig = _signals(C)
        except BaseException as e:
            _log('ERR', '信号异常 %s: %s' % (type(e).__name__, str(e)[:120]), force=True)
            sig = {'sigs': [], 'close': 0.0, 'ema': None}
        if sig['sigs']:
            spot = _spot(C)
            if spot > 0:
                for period, kind, bt in sig['sigs']:
                    if kind == 'B':
                        S.st['b_sig'] += 1
                        if not _ema_pass(sig['close'], sig['ema']):
                            S.st['b_blocked_ema'] += 1
                            _log('FILTER', 'B%d 被 EMA%d 拦：close=%.4f > EMA=%.4f*(1-%.2f%%)' % (
                                period, EMA_N, sig['close'], _f(sig['ema']),
                                _f(EMA_OFFSET_PCT)), key='EF' + str(period), force=False)
                            continue
                        _open_call(C, period, spot)
                    else:
                        S.st['s_sig'] += 1
                        _open_put(C, period, spot)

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
