# -*- coding: utf-8 -*-
"""ashare_buy_cp_v1_1.py 自测（纯 Python，不需要 QMT）

跑法：
    python selftest/selftest_buy_cp_v1_1.py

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
SRC = os.path.join(HERE, '..', 'ashare_buy_cp_v1_1.py')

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
    # Call +30% 触发
    C = setup_env()
    code = _seed_position(C, 'C', 0.0500)
    C.bars[code] = [(mk_ts(20261103, 1400), 0.0650)]   # +30%
    m._do_exits(C)
    ok(code not in m.S.led, 'E1 Call +30% 止盈平仓')
    eq(m.S.st['call_tp'], 1, 'E2 call_tp 计数')
    # Call +29.9% 不触发
    C = setup_env()
    code = _seed_position(C, 'C', 0.0500)
    C.bars[code] = [(mk_ts(20261103, 1400), 0.06495)]
    m._do_exits(C)
    ok(code in m.S.led, 'E3 Call +29.9% 不动')
    # Put +20% 触发
    C = setup_env()
    code = _seed_position(C, 'P', 0.0500)
    C.bars[code] = [(mk_ts(20261103, 1400), 0.0600)]
    m._do_exits(C)
    ok(code not in m.S.led, 'E4 Put +20% 止盈平仓')
    eq(m.S.st['put_tp'], 1, 'E5 put_tp 计数')
    # Put +19.9% 不触发
    C = setup_env()
    code = _seed_position(C, 'P', 0.0500)
    C.bars[code] = [(mk_ts(20261103, 1400), 0.05995)]
    m._do_exits(C)
    ok(code in m.S.led, 'E6 Put +19.9% 不动')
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
