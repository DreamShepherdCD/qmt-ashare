# -*- coding: utf-8 -*-
"""ashare_buy_cp_v1_4.py 自测（纯 Python，不需要 QMT）

跑法：
    python selftest/selftest_buy_cp_v1_4.py

覆盖：
  A 纯函数层   TD Setup 计数（按交易日切分）/ 多周期合成 / 增量 EMA / DTE
  B 选档层     严格虚值档（Call 虚3 / Put 虚6）/ 链条不足夹端点 / 边界
  C 过滤层     EMA610 负偏 -0.5% 的边界与 fail-open
  D 账本层     建仓/加仓加权/平仓净额/持仓归零
  E 出场层     Call 30% / Put 20% 止盈边界 + 到期结清
  F 端到端     造 9 连跌 -> 出 B 信号 -> 买 Call -> 同桶不重复 -> 双标的独立
"""
import importlib.util
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'ashare_buy_cp_v1_4.py')

PASS = [0]
FAIL = []


def ok(cond, name, extra=''):
    if cond:
        PASS[0] += 1
    else:
        FAIL.append(name + ((' | ' + str(extra)) if extra else ''))
        print('FAIL: %s %s' % (name, extra))


def eq(a, b, name, tol=1e-9):
    ok(abs(float(a) - float(b)) <= tol, name, 'got %r want %r' % (a, b))


# ---------------- 载入被测脚本 ----------------
spec = importlib.util.spec_from_file_location('buycp', SRC)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


# ---------------- 假 QMT 环境 ----------------
class _DF(object):
    def __init__(self, ts, rows):
        self.index = ts
        self.columns = ['open', 'high', 'low', 'close', 'volume']
        self.values = rows


def mk_ts(ymd, hm):
    return '%08d%04d00' % (ymd, hm)


def session_minutes():
    """一个交易日按 1m 的合法 HM 序列：9:31..11:30 + 13:01..15:00（共 240 根）"""
    out = []
    for i in range(1, 121):                      # 9:30 起第 1..120 分钟
        mins = 9 * 60 + 30 + i
        out.append((mins // 60) * 100 + (mins % 60))
    for i in range(1, 121):                      # 13:00 起第 1..120 分钟
        mins = 13 * 60 + i
        out.append((mins // 60) * 100 + (mins % 60))
    return out


class FakeC(object):
    def __init__(self):
        self.bars = {}       # code -> [(ts, close)]
        self.prices = {}     # code -> last price
        self.chain = {}      # (undl, month) -> {'C': [...], 'P': [...]}
        self.detail = {}     # code -> dict
        self.is_last = False
        self.do_back_test = True     # handlebar 按这个判形态
        self.period = '1m'

    def get_market_data_ex(self, fields, codes, period, start, end, count,
                           fill, isdict, one):
        out = {}
        for c in codes:
            rows = self.bars.get(c) or []
            if end:
                rows = [r for r in rows if r[0][:12] <= end[:12]]
            rows = rows[-count:] if count and count > 0 else rows
            ts = [r[0] for r in rows]
            vals = [[r[1], r[1], r[1], r[1], 1.0] for r in rows]
            out[c] = _DF(ts, vals)
        return out

    def get_option_list(self, undl, month, right, z):
        ch = self.chain.get((undl, month)) or {'C': [], 'P': []}
        return list(ch[right])

    def get_option_detail_data(self, code):
        return self.detail.get(code)

    def is_last_bar(self):
        return self.is_last

    def get_bar_timetag(self, bp):
        return 0


def setup_env():
    m._BT['on'] = True
    m._BT['ymd'] = 20261103
    m._BT['hm'] = 1500
    m._BT['closed'] = 0
    m._reset_state()
    m._PICK_LAST.clear()
    m._PRN.clear()
    m.S.acct = 'test'
    m.S.acct_type = 'STOCK_OPTION'
    m.LOG_LEVEL = 0          # 测试期静音（避免刷屏）
    return FakeC()


# ================= A. 纯函数层 =================
def test_run_len():
    # 连续 16 根下跌（setup 到 9 需要 i>=12：9 + cmp_len - 1）
    closes = [10.0 - i * 0.1 for i in range(16)]
    days = ['d1'] * len(closes)
    eq(m._run_len(closes, days, 4, False, 12), 9, 'A1 连续下跌第9根=9')
    eq(m._run_len(closes, days, 4, False, 13), 10, 'A2 第10根累加=10')
    eq(m._run_len(closes, days, 4, False, 8), 5, 'A3 窗口内最多 i-cmp_len+1=5')
    eq(m._run_len(closes, days, 4, False, 3), 0, 'A4 窗口不足=0')
    # 中断归零
    c2 = [10.0, 9.9, 9.8, 9.7, 9.6, 9.7, 9.8, 9.9, 10.0, 9.9]
    d2 = ['d1'] * len(c2)
    eq(m._run_len(c2, d2, 4, False, 8), 0, 'A5 反弹后归零')
    # 跨交易日重置（只在本日内部往回数）
    c3 = [10.0 - i * 0.1 for i in range(16)]
    d3 = ['d1'] * 8 + ['d2'] * 8
    eq(m._run_len(c3, d3, 4, False, 15), 4, 'A6 跨日只在本日内数（8-4=4）')
    # 卖出方向
    eq(m._run_len(closes, days, 4, True, 12), 0, 'A7 下跌序列的 sell 计数=0')
    up = [10.0 + i * 0.1 for i in range(16)]
    eq(m._run_len(up, ['d1'] * 16, 4, True, 13), 10, 'A8 上涨序列 sell 计数')


def test_buckets():
    bars = []
    ymd = 20261103
    for i, hm in enumerate(session_minutes()):
        bars.append({'t': mk_ts(ymd, hm), 'c': 2.0 + i * 0.001})
    b2 = m._buckets(bars, 2)
    eq(len(b2), 120, 'A9 240根1m -> 120个2m桶')
    eq(b2[0]['c'], bars[1]['c'], 'A10 2m 首桶取第2根收盘')
    b8 = m._buckets(bars, 8)
    eq(len(b8), 30, 'A11 240根 -> 30个8m桶（早午盘各15）')
    eq(b8[0]['c'], bars[7]['c'], 'A12 8m 首桶取第8根收盘')
    # 非交易时段丢弃
    bars2 = list(bars) + [{'t': mk_ts(ymd, 1200), 'c': 9.9},
                          {'t': mk_ts(ymd, 1531), 'c': 9.9}]
    eq(len(m._buckets(bars2, 2)), 120, 'A13 午休/收盘后 bar 被丢弃')


def test_ema():
    e = m._Ema(3)          # alpha = 0.5
    e.seed([10.0, 10.0, 10.0])
    eq(e.v, 10.0, 'A14 EMA seed')
    e.update('t1', 20.0)
    eq(e.v, 15.0, 'A15 EMA 单步 = 0.5*10+0.5*20')
    v = e.update('t1', 99.0)
    eq(v, 15.0, 'A16 同一时间戳不重复推进')
    e.update('t2', 20.0)
    eq(e.v, 17.5, 'A17 推进后 = 0.5*15+0.5*20')


def test_dte():
    eq(m._dte('20261223', 20261103), 50, 'A18 DTE 自然日')
    eq(m._dte('20261103', 20261103), 0, 'A19 DTE=0 当天到期')
    eq(m._ym_add(202611, 2), 202701, 'A20 跨年加月')
    eq(m._ym_add(202612, 1), 202701, 'A21 12月+1')


# ================= B. 选档层 =================
def mk_rows(ks):
    return [{'code': 'C%03d' % int(k * 100), 'k': k, 'd': {}} for k in ks]


def test_pick_otm():
    ks = [2.40, 2.45, 2.50, 2.55, 2.60, 2.65, 2.70, 2.75, 2.80]
    rows = mk_rows(ks)
    p = m._pick_otm(rows, 2.50, 3, 'C')
    eq(p['k'], 2.65, 'B1 Call 虚3档（spot=2.50）')
    eq(m._PICK_LAST['got'], 3, 'B2 got=3')
    p = m._pick_otm(rows, 2.50, 6, 'P')
    eq(p['k'], 2.20 if 2.20 in ks else 2.40, 'B3 Put 虚6档（链条不足夹底）')
    eq(m._PICK_LAST['clamped'], 1, 'B4 Put 链条不足标 clamped')
    # 严格虚值：spot 恰在档上，同价不算
    p = m._pick_otm(rows, 2.50, 1, 'C')
    eq(p['k'], 2.55, 'B5 严格虚值：K=spot 不算虚值')
    p = m._pick_otm(rows, 2.50, 1, 'P')
    eq(p['k'], 2.45, 'B6 Put 严格虚值取下一档')
    # spot 落在两档之间
    p = m._pick_otm(rows, 2.52, 1, 'C')
    eq(p['k'], 2.55, 'B7 spot 2.52 -> Call 虚1 = 2.55')
    p = m._pick_otm(rows, 2.52, 1, 'P')
    eq(p['k'], 2.50, 'B8 spot 2.52 -> Put 虚1 = 2.50')
    # 无候选
    ok(m._pick_otm(rows, 9.99, 1, 'C') is None, 'B9 无更高档 -> None')
    ok(m._pick_otm(rows, 0.01, 1, 'P') is None, 'B10 无更低档 -> None')


# ================= C. 过滤层 =================
def test_ema_pass():
    m.EMA_OFFSET_PCT = 0.5
    ok(m._ema_pass(100.0 * 0.995, 100.0), 'C1 恰好 -0.5% 放行')
    ok(not m._ema_pass(100.0 * 0.9951, 100.0), 'C2 -0.495% 被拦')
    ok(m._ema_pass(99.0, 100.0), 'C3 -1% 放行')
    ok(not m._ema_pass(101.0, 100.0), 'C4 正偏被拦')
    ok(m._ema_pass(2.5, None), 'C5 EMA 缺失 fail-open')
    ok(m._ema_pass(2.5, 0), 'C6 EMA=0 fail-open')


# ================= D. 账本层 =================
def test_ledger():
    C = setup_env()
    d = {'OptExercisePrice': 2.65, 'ExpireDate': '20261223', 'OptUnit': 10000}
    m._led_open(C, '588000.SH', 'C265.SHO', 'C', 1, 0.0500, d)
    eq(m.S.lots[('588000.SH', 'C')], 1, 'D1 建仓后持仓=1')
    eq(m.S.st['premium_paid'], 500.0, 'D2 权利金 = 0.05*10000*1')
    eq(m.S.st['fee_open'], 0.0, 'D3 买开费 0.00/张')
    eq(m.S.st['spread_open'], 1.0, 'D4 开仓价差 1 元/张')
    # 同合约加仓 -> 成本加权
    m._led_open(C, '588000.SH', 'C265.SHO', 'C', 1, 0.0700, d)
    eq(m.S.led['C265.SHO']['avg'], 0.06, 'D5 加仓成本加权 = 0.06')
    eq(m.S.led['C265.SHO']['qty'], 2, 'D6 数量累加 = 2')
    eq(m.S.lots[('588000.SH', 'C')], 2, 'D7 持仓 = 2')
    # 平仓
    net = m._led_close('C265.SHO', 0.0780, 'test')
    # gross = (0.078-0.06)*10000*2 = 360；fee = 1.70*2 = 3.4；spread = 1*2 = 2
    eq(net, 360.0 - 3.4 - 2.0, 'D8 平仓净额 = 毛-费-价差')
    eq(m.S.st['realized'], net, 'D9 已实现累计')
    eq(m.S.lots[('588000.SH', 'C')], 0, 'D10 持仓归零')
    ok('C265.SHO' not in m.S.led, 'D11 账本移除')


# ================= E. 出场层 =================
def _seed_position(C, right, avg, qty=1, exp='20261223', code='X1.SHO'):
    d = {'OptExercisePrice': 2.65, 'ExpireDate': exp, 'OptUnit': 10000}
    m._led_open(C, '588000.SH', code, right, qty, avg, d)
    C.prices[code] = avg
    C.bars[code] = [(mk_ts(20261103, 1400), avg)]
    return code


def test_exits():
    # 阈值从模块常量取，参数一改测试自动跟随（v1_4 起不再写死 30/20）
    tp_c = m.CALL_TP_PCT / 100.0
    tp_p = m.PUT_TP_PCT / 100.0
    # Call 到止盈线触发
    C = setup_env()
    code = _seed_position(C, 'C', 0.0500)
    C.bars[code] = [(mk_ts(20261103, 1400), 0.0500 * (1 + tp_c) + 1e-9)]
    m._do_exits(C)
    ok(code not in m.S.led, 'E1 Call 到止盈线平仓')
    eq(m.S.st['call_tp'], 1, 'E2 call_tp 计数')
    # Call 差一点不触发
    C = setup_env()
    code = _seed_position(C, 'C', 0.0500)
    C.bars[code] = [(mk_ts(20261103, 1400), 0.0500 * (1 + tp_c) - 1e-5)]
    m._do_exits(C)
    ok(code in m.S.led, 'E3 Call 未到止盈线不动')
    # Put 到止盈线触发
    C = setup_env()
    code = _seed_position(C, 'P', 0.0500)
    C.bars[code] = [(mk_ts(20261103, 1400), 0.0500 * (1 + tp_p) + 1e-9)]
    m._do_exits(C)
    ok(code not in m.S.led, 'E4 Put 到止盈线平仓')
    eq(m.S.st['put_tp'], 1, 'E5 put_tp 计数')
    # Put 差一点不触发
    C = setup_env()
    code = _seed_position(C, 'P', 0.0500)
    C.bars[code] = [(mk_ts(20261103, 1400), 0.0500 * (1 + tp_p) - 1e-5)]
    m._do_exits(C)
    ok(code in m.S.led, 'E6 Put 未到止盈线不动')
    # 到期结清（OTM 归零）
    C = setup_env()
    m._BT['ymd'] = 20261223
    code = _seed_position(C, 'C', 0.0500, exp='20261223')
    C.bars[code] = []
    m._do_exits(C)
    ok(code not in m.S.led, 'E7 到期结清（落账）')
    eq(m.S.st['expire'], 1, 'E8 expire 计数')
    eq(m.S.st['expire_zero'], 1, 'E9 OTM 归零计数')
    eq(m.S.st['fee_expire'], 0.0, 'E10 到期费 0.00')


# ================= F. 端到端 =================
def _mk_bars(ymd, closes):
    mins = session_minutes()
    rows = []
    for i, hm in enumerate(mins):
        rows.append((mk_ts(ymd, hm), closes[i] if i < len(closes) else closes[-1]))
    return rows


def test_e2e():
    C = setup_env()
    m._BT['on'] = True
    m._BT['ymd'] = 20261103
    m._BT['hm'] = 1500
    m._avail = lambda c=None: 500000.0
    m._ema_feed = lambda c, u, b: 3.0     # 远高于价格 -> 负偏放行

    # 造 240 根 1m：前面横盘 2.60，最后 9 根连续下跌（恰好 setup 9，第 10 根持平）
    closes = [2.60] * 231 + [2.59 - i * 0.01 for i in range(9)]
    for u in m.SYMBOLS:
        C.bars[u] = _mk_bars(20261103, closes)
        C.bars[u] = [r for r in C.bars[u]]
    # 期权链（202612 季月）
    month = '202612'
    for u in m.SYMBOLS:
        cs, ps = [], []
        for i in range(40):
            k = 2.00 + i * 0.05
            cc = '%sC%03d.SHO' % (u[:3], i)
            pc = '%sP%03d.SHO' % (u[:3], i)
            cs.append(cc)
            ps.append(pc)
            C.detail[cc] = {'OptExercisePrice': k, 'ExpireDate': '20261223',
                            'OptUnit': 10000, 'OptType': 'C'}
            C.detail[pc] = {'OptExercisePrice': k, 'ExpireDate': '20261223',
                            'OptUnit': 10000, 'OptType': 'P'}
            C.bars[cc] = [(mk_ts(20261103, 1500), 0.0500)]
            C.bars[pc] = [(mk_ts(20261103, 1500), 0.0500)]
        C.chain[(u, month)] = {'C': cs, 'P': ps}
    # 让 _pick_month 只认 202612
    m.MIN_ENTRY_DTE = 1
    m.MAX_ENTRY_DTE = 400
    m.QUARTER_MONTHS = (12,)

    opened = []
    m.passorder = lambda op, ot, acct, code, pt, px, lots, c: opened.append(
        (op, code, lots, px))

    m.handlebar(C)
    ok(len(opened) >= 1, 'F1 出 B 信号并下单', opened)
    if opened:
        ok(opened[0][0] == 50, 'F2 op=50 买开')
        eq(opened[0][2], 1, 'F3 每信号 1 张')
    ok(m.S.st['call_open'] >= 1, 'F4 call_open 计数', m.S.st['call_open'])
    # 同桶不重复
    n1 = len(opened)
    m.handlebar(C)
    eq(len(opened), n1, 'F5 同一桶不重复开仓')
    # 双标的：两个标的分腿各自计数
    ok(len(m.S.st_undl) == 2, 'F6 两标的统计各自独立')
    cnts = [m.S.st_undl[u]['call_open'] for u in m.SYMBOLS]
    ok(sum(cnts) == m.S.st['call_open'], 'F7 分标的计数之和 = 总计')

    # Put 腿：造 9 连涨
    C2 = setup_env()
    m._BT['ymd'] = 20261103
    m._avail = lambda c=None: 500000.0
    m._ema_feed = lambda c, u, b: 3.0
    up = [2.60] * 231 + [2.61 + i * 0.01 for i in range(9)]
    for u in m.SYMBOLS:
        C2.bars[u] = _mk_bars(20261103, up)
    for u in m.SYMBOLS:
        C2.chain[(u, month)] = C.chain[(u, month)]
    C2.detail = C.detail
    C2.bars.update({k: v for k, v in C.bars.items() if k not in C2.bars})
    opened2 = []
    m.passorder = lambda op, ot, acct, code, pt, px, lots, c: opened2.append(
        (op, code, lots, px))
    m.handlebar(C2)
    ok(len(opened2) >= 1, 'F8 出 S 信号并下单', opened2)
    ok(m.S.st['put_open'] >= 1, 'F9 put_open 计数', m.S.st['put_open'])
    if opened2:
        eq(opened2[0][2], 1, 'F10 Put 每信号 1 张')


def test_leg_residual():
    """分腿拦截台账：信号 = 开仓 + 各拦截（残差必须为 0）"""
    C = setup_env()
    for u in m.SYMBOLS:
        lg = m.S.leg[u]['C']
        lg['sig'] = 10
        lg['open'] = 3
        lg['cap'] = 4
        lg['no_chain'] = 1
        lg['nopick'] = 1
        lg['px0'] = 1
        lg['cash'] = 0
        lg['fail'] = 0
        blk = (lg['cap'] + lg['no_chain'] + lg['nopick'] + lg['px0'] +
               lg['cash'] + lg['fail'])
        eq(lg['sig'] - lg['open'] - blk, 0, 'G1 %s 分腿残差=0' % u)


def test_caps():
    C = setup_env()
    m.CALL_MAX_LOTS = 100
    m.S.lots[('588000.SH', 'C')] = 100
    lg = m.S.leg['588000.SH']['C']
    m._avail = lambda c=None: 1e9
    m.passorder = lambda *a, **k: 1
    n = m._open_call(C, '588000.SH', 1, 2.50)
    eq(n, 0, 'G2 每标的 Call 上限 100 生效')
    eq(lg['cap'], 1, 'G3 上限拦截计数')
    eq(m.S.lots.get(('159915.SZ', 'C'), 0), 0, 'G4 另一标的不受影响')


def test_bar_str():
    """展示层：_bar_str 同时接受 12 位 / 14 位（QMT timetag 带秒）"""
    ok(m._bar_str('20261204113000') == '2026-12-04 11:30',
       'H1 bar_str 14 位', m._bar_str('20261204113000'))
    ok(m._bar_str(202612041130) == '2026-12-04 11:30',
       'H2 bar_str 12 位', m._bar_str(202612041130))
    ok(m._bar_str(0) == '-', 'H3 bar_str 0 -> -')


# ================= I. 观测层（v1_2）：标的×腿拆分 =================
def test_obs_split():
    C = setup_env()
    dC = {'OptExercisePrice': 2.50, 'ExpireDate': '20261223', 'OptUnit': 10000}
    dP = {'OptExercisePrice': 2.40, 'ExpireDate': '20261223', 'OptUnit': 10000}
    m._led_open(C, '588000.SH', 'OC.SHO', 'C', 2, 0.0500, dC)
    m._led_open(C, '159915.SZ', 'OP.SHO', 'P', 1, 0.0400, dP)
    C.bars['OC.SHO'] = [(mk_ts(20261103, 1400), 0.0600)]
    C.bars['OP.SHO'] = [(mk_ts(20261103, 1400), 0.0300)]
    sp = m._unreal_split(C)
    eq(round(sp[('588000.SH', 'C')]['unreal'], 2), 200.0, 'I1 Call 浮动 = (0.06-0.05)*1万*2')
    eq(round(sp[('159915.SZ', 'P')]['unreal'], 2), -100.0, 'I2 Put 浮动 = (0.03-0.04)*1万*1')
    eq(sp[('588000.SH', 'C')]['qty'], 2, 'I3 张数按标的×腿分组')
    eq(round(m._unrealized(C), 2), 100.0, 'I4 _unrealized = 拆分合计（单一实现）')
    eq(len(sp), 2, 'I5 只出现有持仓的 标的×腿')
    # 无报价 -> 按成本价，浮动归 0（不得拿 0 价当跌到零）
    C.bars['OC.SHO'] = []
    sp2 = m._unreal_split(C)
    eq(round(sp2[('588000.SH', 'C')]['unreal'], 6), 0.0, 'I6 无报价时按成本价 -> 浮动 0')


def test_obs_day_line():
    C = setup_env()
    d = {'OptExercisePrice': 2.50, 'ExpireDate': '20261223', 'OptUnit': 10000}
    m._led_open(C, '588000.SH', 'DC.SHO', 'C', 1, 0.0500, d)
    C.bars['DC.SHO'] = [(mk_ts(20261103, 1400), 0.0550)]
    m.S.entries_today = 3
    m._day_summary(C, 20261103)
    eq(m.S.day_reported, 20261103, 'I7 日终已上报（浮动拆分行未打断流程）')


def test_obs_pnl_bucket():
    C = setup_env()
    d = {'OptExercisePrice': 2.50, 'ExpireDate': '20261223', 'OptUnit': 10000}
    m._led_open(C, '588000.SH', 'PB.SHO', 'C', 2, 0.0500, d)
    p = m.S.pnl[('588000.SH', 'C')]
    eq(p['premium'], 1000.0, 'I8 腿权利金 = 0.05*1万*2')
    eq(p['open_lots'], 2, 'I9 腿开仓张数')
    net = m._led_close('PB.SHO', 0.0600, 'test')
    eq(round(p['realized'], 2), round(net, 2), 'I10 腿已实现 = 账本净额')
    ok((p['close_lots'], p['tp_n'], p['expire_n']) == (2, 1, 0),
       'I11 腿平仓张数/止盈次数',
       (p['close_lots'], p['tp_n'], p['expire_n']))
    m._led_open(C, '588000.SH', 'PB2.SHO', 'C', 1, 0.0500, d)
    m._led_close('PB2.SHO', 0.0, 'expire', fee_per_lot=0.0, spread=0.0,
                 bucket='expire')
    ok((p['expire_n'], p['expire_zero']) == (1, 1), 'I12 到期归零计数',
       (p['expire_n'], p['expire_zero']))


# ================= J. 观测层（v1_2）：IV / 方向归因 =================
def test_bs_basic():
    T = 90.0 / 365.0
    c = m._bs_price(3.0, 3.0, T, 0.30, 'C')
    p = m._bs_price(3.0, 3.0, T, 0.30, 'P')
    eq(round(c, 10), round(p, 10), 'J1 ATM 且 r=0 -> Call = Put（平价）')
    ok(abs(c - 3.0 * 0.30 * (T ** 0.5) * 0.3989423) < 2e-3,
       'J2 ATM 近似 = S*σ*√T*0.3989', c)
    eq(m._bs_price(3.0, 2.0, 0.0, 0.3, 'C'), 1.0, 'J3 T=0 -> 内在价值(C)')
    eq(m._bs_price(3.0, 2.0, 0.0, 0.3, 'P'), 0.0, 'J4 T=0 -> 内在价值(P)')
    eq(m._bs_price(0.0, 2.0, 0.2, 0.3, 'P'), 0.0, 'J5 缺现价 -> 0（不抛）')


def test_iv_roundtrip():
    T = 60.0 / 365.0
    for right in ('C', 'P'):
        for vol in (0.15, 0.30, 0.60):
            px = m._bs_price(2.5, 2.6, T, vol, right)
            iv = m._bs_iv(px, 2.5, 2.6, T, right)
            ok(iv is not None and abs(iv - vol) < 1e-4,
               'J6 IV 往返 %s σ=%.2f' % (right, vol), iv)
    ok(m._bs_iv(0.0, 2.5, 2.6, 0.2, 'C') is None, 'J7 零报价不可反解 -> None')
    ok(m._bs_iv(0.001, 3.0, 2.0, 0.2, 'C') is None,
       'J8 低于内在价值不可反解 -> None')
    ok(m._bs_iv(0.05, 2.5, 2.6, 0.0, 'C') is None, 'J9 T<=0 不可反解 -> None')


def test_tau_years():
    eq(round(m._tau_years(20261223, 20261223, 1400) * 525600.0, 6), 60.0,
       'J10 到期日盘中剩余 = 距 15:00 的分钟数')
    eq(m._tau_years(20261223, 20261224, 1000), 0.0, 'J11 已到期 -> 0')
    ok(abs(m._tau_years(20261223, 20261222, 1500) - 1.0 / 365.0) < 1e-9,
       'J12 前一日 15:00 = 1 天')
    eq(m._tau_years('bad', 20261222, 1500), 0.0, 'J13 到期解析失败 -> 0（不抛）')


def test_attr_identity():
    rec = {'undl': '588000.SH', 'right': 'C', 'qty': 1, 'avg': 0.0500,
           'mult': 10000, 'strike': 2.60, 'exp': '20261223',
           'open_ymd': 20261103, 'open_hm': 1000, 'open_spot': 2.50}
    r = m._attr_one(rec, 0.0600, 2.55, 'close')
    ok(r is not None, 'J14 归因可算')
    tot = r['d_dir'] + r['d_vega'] + r['d_theta'] + r['resid']
    ok(abs(tot - (0.0600 - 0.0500)) < 1e-12, 'J15 四项之和 = 实际价差（自洽）', tot)
    ok(r['d_dir'] > 0, 'J16 标的上涨 -> 方向项为正', r['d_dir'])
    ok(r['d_theta'] < 0, 'J17 持仓时间流逝 -> Theta 为负', r['d_theta'])
    # 缺入场现价 -> None（不硬凑）
    rec2 = dict(rec)
    rec2['open_spot'] = 0.0
    ok(m._attr_one(rec2, 0.06, 2.55, 'close') is None, 'J18 缺入场现价 -> None')
    # 汇总桶按 标的×腿 累加
    m.S.attr.clear()
    m._attr_book(rec, 0.0600, 1, 10000, 'close', 2.55)
    a = m.S.attr[('588000.SH', 'C')]
    eq(a['n'], 1, 'J19 归因桶计笔数')
    eq(round(a['d_dir'], 6), round(r['d_dir'] * 10000, 6), 'J20 归因桶按 元 累计')


# ================= K. 到期结清模式（v1_4：默认 1，同 v1_3） =================
def test_expire_mode():
    # K0 版本与默认值：v1_4 的到期结清默认改为「到期日尾盘内在价值」
    eq(m.EXPIRE_SETTLE_MODE, 1, 'K0a EXPIRE_SETTLE_MODE 默认 = 1')
    ok(m.VERSION_LABEL == 'buy_cp_v1_4', 'K0b VERSION_LABEL = buy_cp_v1_4',
       m.VERSION_LABEL)
    m._BT['hm'] = 1000
    ok(not m._expire_due(0), 'K0c 默认口径下到期日盘中不结清（非 09:30 首根）')
    m._BT['hm'] = 1500
    ok(m._expire_due(0), 'K0d 默认口径下收盘 bar 结清')
    # 以下为模式切换本身的行为（两档都保留、可回退）
    C = setup_env()
    m.EXPIRE_SETTLE_MODE = 0
    ok(m._expire_due(0) and m._expire_due(-1), 'K1 mode=0 -> DTE<=0 当根结清')
    m.EXPIRE_SETTLE_MODE = 1
    m.EXPIRE_SETTLE_HM = 1457
    m._BT['hm'] = 1000
    ok(not m._expire_due(0), 'K2 mode=1 到期日盘中不结清')
    ok(m._expire_due(-1), 'K3 mode=1 已过期仍结清（不悬空）')
    m._BT['hm'] = 1458
    ok(m._expire_due(0), 'K4 mode=1 尾盘结清')
    # 尾盘按 ETF 内在价值结清（Call: S-K / Put: K-S）
    d = {'OptExercisePrice': 2.50, 'ExpireDate': '20261223', 'OptUnit': 10000}
    m._led_open(C, '588000.SH', 'SL.SHO', 'C', 1, 0.0500, d)
    m._BT['ymd'] = 20261223
    m._BT['hm'] = 1500
    C.bars['588000.SH'] = [(mk_ts(20261223, 1500), 2.6000)]
    C.bars['SL.SHO'] = [(mk_ts(20261223, 1458), 0.0400)]
    m._do_exits(C)
    ok('SL.SHO' not in m.S.led, 'K5 尾盘结清已完成')
    eq(round(m.S.st['realized'], 2), 500.0,
       'K6 结清价 = 内在价值 0.10（非末价 0.04），按内在价值入账')
    # 收尾兑底：仍挂着已到期合约必须结清
    m._led_open(C, '588000.SH', 'SL2.SHO', 'P', 1, 0.0500,
                {'OptExercisePrice': 2.70, 'ExpireDate': '20261223', 'OptUnit': 10000})
    m._BT['ymd'] = 20261224
    m._settle_leftover(C)
    ok('SL2.SHO' not in m.S.led, 'K7 收尾把已到期仓位结清')
    m.EXPIRE_SETTLE_MODE = 1     # 复原到 v1_4 默认（后续用例沿用）
    m._BT['ymd'] = 20261103
    m._BT['hm'] = 1500


# ============ M. v1_4 回测窗口与日志字段（纯展示，零决策影响） ============
def _fresh_module():
    """重新加载一份干净的被测模块（前序用例会改模块常量，默认值只能从新实例读）"""
    spec = importlib.util.spec_from_file_location('buycp_fresh', SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_v14_window_and_logs():
    m0 = _fresh_module()
    # M1/M2 版本与窗口：BT_END 必须对齐数据末日，否则 is_last_bar 不触发
    ok(m0.VERSION_LABEL == 'buy_cp_v1_4', 'M1 VERSION_LABEL = buy_cp_v1_4',
       m0.VERSION_LABEL)
    eq(m0.BT_END, 20261204, 'M2 BT_END = 20261204（= 本地数据末日）')
    ok(m0.BT_START < m0.BT_END, 'M3 BT_START < BT_END')
    # M4/M5 到期档口径（v1_4 实跑档）
    eq(m0.TARGET_DTE, 45, 'M4 TARGET_DTE = 45')
    eq(m0.MIN_ENTRY_DTE, 30, 'M5a MIN_ENTRY_DTE = 30')
    eq(m0.MAX_ENTRY_DTE, 60, 'M5b MAX_ENTRY_DTE = 60')
    # M6/M7 可选月份标签
    ok(m0._months_label() == '全月', 'M6 可选月份 = 全月', m0._months_label())
    m0.QUARTER_MONTHS = (3, 6, 9, 12)
    ok(m0._months_label() == '3,6,9,12', 'M7 季月标签 = 3,6,9,12',
       m0._months_label())
    # M8/M9 换月日志与标签不得再写死 90
    src = open(SRC, encoding='utf-8').read()
    ok('|DTE-%d| 更小' in src, 'M8 换月日志按 TARGET_DTE 动态打印')
    ok('季度 DTE≈%d' not in src, 'M9 不再写死「季度 DTE≈%d」标签')
    # M10-M13 [SUM] 参数行带 DTE 窗口 / 可选月份 / 结清模式
    m.TARGET_DTE, m.MIN_ENTRY_DTE, m.MAX_ENTRY_DTE = 45, 30, 60
    m.QUARTER_MONTHS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)
    C = setup_env()
    out = []
    orig = m._log
    m._log = lambda cat, msg, **kw: out.append((cat, msg))
    try:
        m._final_summary(C)
    finally:
        m._log = orig
    params = [msg for cat, msg in out if cat == 'SUM' and '参数：' in msg]
    ok(bool(params), 'M10 [SUM] 有参数行')
    p0 = params[0] if params else ''
    ok('DTE≈45 [30,60]' in p0, 'M11 [SUM] 参数行含 DTE 窗口', p0[:120])
    ok('可选月份=全月' in p0, 'M12 [SUM] 参数行含可选月份', p0[:120])
    ok('结清模式=' in p0, 'M13 [SUM] 参数行含结清模式', p0[:120])


def test_final_summary_smoke():
    """[SUM] 全量输出不抛异常，且腿明细合计与账本合计一致"""
    C = setup_env()
    dC = {'OptExercisePrice': 2.50, 'ExpireDate': '20261223', 'OptUnit': 10000}
    dP = {'OptExercisePrice': 2.40, 'ExpireDate': '20261223', 'OptUnit': 10000}
    m._led_open(C, '588000.SH', 'FC.SHO', 'C', 2, 0.0500, dC)
    m._led_open(C, '588000.SH', 'FP.SHO', 'P', 1, 0.0400, dP)
    m._led_close('FP.SHO', 0.0500, 'test')
    C.bars['FC.SHO'] = [(mk_ts(20261103, 1400), 0.0450)]
    m._final_summary(C)
    rz_sum = sum([v.get('realized', 0.0) for v in m.S.pnl.values()])
    eq(round(rz_sum, 2), round(m.S.st['realized'], 2),
       'L1 腿明细已实现合计 = 账本已实现合计')
    un_sum = sum([v['unreal'] for v in m._unreal_split(C).values()])
    eq(round(un_sum, 2), round(m._unrealized(C), 2), 'L2 腿明细浮动合计 = 总浮动')


def main():
    test_run_len()
    test_buckets()
    test_ema()
    test_dte()
    test_pick_otm()
    test_ema_pass()
    test_ledger()
    test_exits()
    test_e2e()
    test_leg_residual()
    test_caps()
    test_bar_str()
    test_obs_split()
    test_obs_day_line()
    test_obs_pnl_bucket()
    test_bs_basic()
    test_iv_roundtrip()
    test_tau_years()
    test_attr_identity()
    test_expire_mode()
    test_v14_window_and_logs()
    test_final_summary_smoke()
    print('')
    print('=' * 56)
    if FAIL:
        print('FAILED %d / %d' % (len(FAIL), PASS[0] + len(FAIL)))
        for f in FAIL:
            print('  - ' + f)
        return 1
    print('ALL PASSED  %d checks' % PASS[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
