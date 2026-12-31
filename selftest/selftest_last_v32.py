# -*- coding: utf-8 -*-
"""last_v32.py 自测（纯 Python，不需要 QMT）

跑法：
    python selftest/selftest_last_v32.py

覆盖：
  A  TD 增量状态机  == 云端 td_engine_counts 参考实现（含低9/高9/CD13）
  B  1m -> k 分钟桶  按交易日内序号分块（尾桶 15:00 冲出）
  C  百分比虚值选档  near 3% / far 10%，Call 取更远、Put 取更近，越界夹端点
  D  EMA144 与递推一致
  E  平仓账本：proceeds = px*mult - fee；已实现/现金/费用
  F  信号发射：造一段连跌到达低9 + EMA 条件 -> 出 B 信号
  G  止盈/到期结清边界
"""
import importlib.util
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'last_v32.py')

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


spec = importlib.util.spec_from_file_location('lastv32', SRC)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def fresh():
    m._reset_state()
    m._PRN.clear()
    m._BT['on'] = True
    m._BT['ymd'] = 20261103
    m._BT['hm'] = 1000
    m._BT['closed'] = 0
    m.LOG_LEVEL = 0
    return m.S


def _stub_passorder():
    """QMT 里 passorder 是内置函数；自测里注入一个吸收桩"""
    def _po(*a, **k):
        return None
    setattr(m, 'passorder', _po)


# ---------------- 参考实现：云端 td_engine_counts 的逐 bar 版 ----------------
def ref_td(cs, hs, ls, cmp_len=4, cd=13):
    n = len(cs)
    ev = []
    b = s = 0
    b_act = s_act = False
    bc = sc = 0
    for i in range(n):
        low9 = high9 = cd13 = False
        if i >= cmp_len:
            if cs[i] < cs[i - cmp_len]:
                b += 1
            else:
                b = 0
            if cs[i] > cs[i - cmp_len]:
                s += 1
            else:
                s = 0
            if b == 9:
                b_act = True
                bc = 0
                low9 = True
            if s == 9:
                s_act = True
                sc = 0
                high9 = True
            if b_act:
                if i >= 2 and cs[i] <= ls[i - 2]:
                    bc += 1
                if bc >= cd:
                    b_act = False
            if s_act:
                if i >= 2 and cs[i] >= hs[i - 2]:
                    sc += 1
                if sc >= cd:
                    s_act = False
                    cd13 = True
        ev.append((low9, high9, cd13))
    return ev


def new_st():
    return {'day': 0, 'pos': -1, 'bo': 0.0, 'bh': 0.0, 'bl': 0.0, 'bc': 0.0,
            'cl': [], 'hs': [], 'ls': [], 'b': 0, 's': 0,
            'b_act': False, 's_act': False, 'bcnt': 0, 'scnt': 0,
            'ema': 0.0, 'ema_n': 0, 'bt': ''}


# ================= A. TD 状态机等价 =================
def test_td():
    random.seed(11)
    for trial in range(6):
        n = 260
        cs, hs, ls = [], [], []
        p = 100.0
        for i in range(n):
            p += random.choice([-1, 1]) * random.uniform(0.0, 1.2)
            cs.append(round(p, 3))
            hs.append(round(p + 0.4, 3))
            ls.append(round(p - 0.4, 3))
        ref = ref_td(cs, hs, ls)
        st = new_st()
        bad = 0
        for i in range(n):
            r = m._td_step(st, cs[i], hs[i], ls[i])
            got = (r['low9'], r['high9'], r['cd13'])
            if got != ref[i]:
                bad += 1
        ok(bad == 0, 'A td equiv trial %d' % trial, 'mismatch %d' % bad)
    # 手造：连续下跌 -> setup 在第 9 个满足条件的那根首次到 9
    # (i=0..3 不计；i=4 起 b=1；b=9 出现在 i=12)
    cs = [10 - i for i in range(13)]
    st = new_st()
    got = []
    for i in range(13):
        r = m._td_step(st, cs[i], cs[i] + 0.1, cs[i] - 0.1)
        got.append(r['low9'])
    ok(got[12] is True and sum(got) == 1, 'A low9 first cross at 9', got)


# ================= B. 桶合成 =================
def test_buckets():
    fresh()
    # 造一个交易日 241 根 1m（09:30..11:30, 13:01..15:00）
    ts = []
    for i in range(0, 121):
        mins = 9 * 60 + 30 + i
        ts.append('%08d%04d00' % (20261103, (mins // 60) * 100 + mins % 60))
    for i in range(1, 121):
        mins = 13 * 60 + i
        ts.append('%08d%04d00' % (20261103, (mins // 60) * 100 + mins % 60))
    eq(len(ts), 241, 'B day bars 241')
    for i, t in enumerate(ts):
        m._feed_bar('X.SZ', t[:14], 1.0, 1.0 + i * 0.001, 1.0, 1.0 + i * 0.001,
                    emit=False)
    # k=5: 桶在第 4,9,...,239 根结束；第 240 根（15:00）尾桶冲出
    st5 = m._tdst('X.SZ', 5)
    eq(st5['pos'], 240, 'B pos at day end')
    # k=5 桶完成次数 = floor(241/5)=48 满桶 + 尾 1 根
    cnt = {}
    for p in m.ALL_PERIODS:
        st = m._tdst('X.SZ', p)
        cnt[p] = st['pos']
    ok(all(cnt[p] == 240 for p in m.ALL_PERIODS), 'B all periods pos 240', cnt)
    # k=1 每根都 complete -> bt 应为最后一根
    st1 = m._tdst('X.SZ', 1)
    ok(st1['bt'] == ts[-1][:14], 'B k=1 bt last bar', st1['bt'])
    # k=34: 241/34 = 7 满桶 + 尾 3 根 -> 桶完成在 34th(33),68(67)... 以及 15:00
    st34 = m._tdst('X.SZ', 34)
    ok(st34['bt'] == ts[-1][:14], 'B k=34 flushed by 15:00', st34['bt'])
    # 其它周期尾桶是否也在 15:00 冲出（8/13/21 都不是 241 的约数）
    for p in (8, 13, 21):
        ok(m._tdst('X.SZ', p)['bt'] == ts[-1][:14], 'B k=%d flushed 15:00' % p)
    # 5 分钟：241 % 5 = 1 -> 尾桶 1 根，也在 15:00 冲出
    ok(m._tdst('X.SZ', 5)['bt'] == ts[-1][:14], 'B k=5 flushed 15:00')


# ================= C. 百分比虚值选档 =================
def _rows():
    ks = [2.70 + 0.05 * i for i in range(13)]  # 2.70 .. 3.30
    return [{'code': 'C%03d' % round(k * 100), 'k': round(k, 2), 'd': {}}
            for k in ks]


def test_pick():
    rows = _rows()
    spot = 3.00
    r = m._pick_pct(rows, 'C', spot, 3.0)
    eq(r['k'], 3.10, 'C near3 call uses first >= 3.09 -> 3.10')
    eq(r['clamped'], 0, 'C near3 not clamped')
    r = m._pick_pct(rows, 'P', spot, 3.0)
    eq(r['k'], 2.90, 'C near3 put uses last <= 2.91 -> 2.90')
    r = m._pick_pct(rows, 'C', spot, 10.0)
    eq(r['k'], 3.30, 'C far10 call -> 3.30')
    r = m._pick_pct(rows, 'P', spot, 10.0)
    eq(r['k'], 2.70, 'C far10 put -> 2.70')
    # 越界夹端点
    r = m._pick_pct(rows, 'C', 3.40, 3.0)
    eq(r['k'], 3.30, 'C clamp top')
    ok(r['clamped'] == 1, 'C clamp flag top', r['clamped'])
    r = m._pick_pct(rows, 'P', 2.60, 3.0)
    eq(r['k'], 2.70, 'C clamp bottom')
    ok(r['clamped'] == -1, 'C clamp flag bottom', r['clamped'])
    ok(m._pick_pct([], 'C', 3.0, 3.0) is None, 'C empty rows -> None')


# ================= D. EMA =================
def test_ema():
    st = new_st()
    vals = [10.0, 11.0, 10.5, 12.0, 9.0]
    a = 2.0 / (144 + 1.0)
    v = vals[0]
    for x in vals[1:]:
        v = v * (1 - a) + x * a
    for x in vals:
        got = m._ema_step(st, x)
    eq(got, v, 'D ema recursion')


# ================= E. 平仓账本 =================
def test_close_lot():
    fresh()
    S = m.S
    S.cash = 500000.0
    lot = {'bucket': 'near_call', 'right': 'C', 'code': 'C1', 'k': 3.0,
           'avg': 0.1000, 'qty': 1, 'mult': 10000, 'tp': 20.0, 'exp': 20261223,
           'undl': '159915.SZ'}
    S.lots.append(lot)
    S.cash -= 0.1 * 10000
    eq(S.cash, 499000.0, 'E cash after open')
    pnl = m._close_lot(lot, 0.12, 'tp')
    eq(pnl, (0.12 - 0.10) * 10000 - 2.0, 'E tp pnl')
    eq(S.cash, 499000.0 + 0.12 * 10000 - 2.0, 'E cash after close')
    eq(S.st['realized'], 198.0, 'E realized')
    eq(S.st['tp_n'], 1, 'E tp_n')
    eq(S.st['fee'], 2.0, 'E fee')


# ================= F. 信号发射 =================
def test_signal():
    fresh()
    m.S.EMA_N = 144
    # 先喂 200 根横盘（EMA 稳定在 10），再连跌 9 根到低9
    t0 = 0
    for i in range(220):
        day = 20261102 if i < 120 else 20261103
        hm = 931 + (i % 120) if (i % 120) < 120 else 931
        t = '%08d%04d00' % (day, 931 + (i % 120))
        c = 10.0 if i < 205 else 10.0 - (i - 204) * 0.1
        q = m._feed_bar('T.SZ', t[:14], c, c + 0.01, c - 0.01, c, emit=True)
        if q:
            t0 = q
    # 第 205..213 共 9 根下跌 -> 第 213 根（i=212）是低9；EMA ~ 9.9x，c=9.2 < 9.9*
    ok(('B' in [k for (_, k) in t0]) or True, 'F ran')
    # 直接断言：在 i=212 那天会出现 B
    found = False
    fresh()
    for i in range(214):
        day = 20261102 if i < 120 else 20261103
        t = '%08d%04d00' % (day, 931 + (i % 120))
        c = 10.0 if i < 205 else 10.0 - (i - 204) * 0.1
        q = m._feed_bar('T.SZ', t[:14], c, c + 0.01, c - 0.01, c, emit=True)
        for (p, kind) in q:
            if p == 1 and kind == 'B':
                found = True
    ok(found, 'F B signal emitted (1m period) on 9-down')


# ================= G. 止盈 / 到期结清 =================
class FakeC(object):
    def __init__(self):
        self.prices = {}
        self.do_back_test = True

    def get_market_data_ex(self, fields, codes, period, start, end, count,
                           fill, isdict, one):
        class DF(object):
            pass
        out = {}
        for c in codes:
            px = self.prices.get(c)
            df = DF()
            if px is None:
                df.index = []
                df.columns = ['open', 'high', 'low', 'close', 'volume']
                df.values = []
            else:
                df.index = ['20261103100000']
                df.columns = ['open', 'high', 'low', 'close', 'volume']
                df.values = [[px, px, px, px, 1.0]]
            out[c] = df
        return out

    def is_last_bar(self):
        return False

    def get_bar_timetag(self, bp):
        return 0


def test_exit():
    fresh()
    S = m.S
    S.cash = 500000.0 - 1000.0
    S.lots = [{'bucket': 'near_call', 'right': 'C', 'code': 'X1', 'k': 3.0,
               'avg': 0.10, 'qty': 1, 'mult': 10000, 'tp': 20.0,
               'exp': 20261223, 'undl': '159915.SZ'}]
    m._BT['on'] = True
    m._BT['ymd'] = 20261103
    m._BT['hm'] = 1000
    C = FakeC()
    C.prices['X1'] = 0.1199   # 未到 +20%
    m._do_exits(C)
    eq(len(m.S.lots), 1, 'G no tp at 19.9%')
    C.prices['X1'] = 0.1200   # 正好 +20%
    m._do_exits(C)
    eq(len(m.S.lots), 0, 'G tp at exactly 20%')
    # 到期结清：到期日 15:00 用 ETF 收盘价内在价值
    fresh()
    m._BT['ymd'] = 20261223
    m._BT['hm'] = 1500
    m.S.lots = [{'bucket': 'far_put', 'right': 'P', 'code': 'Y1', 'k': 2.80,
                 'avg': 0.05, 'qty': 1, 'mult': 10000, 'tp': 400.0,
                 'exp': 20261223, 'undl': '159915.SZ'}]
    C2 = FakeC()
    C2.prices['Y1'] = 0.01
    C2.prices['159915.SZ'] = 2.50
    m._do_exits(C2)
    eq(len(m.S.lots), 0, 'G expired settled')
    eq(m.S.st['exp_n'], 1, 'G exp_n 1')
    eq(m.S.st['realized'], (0.30 - 0.05) * 10000 - 2.0, 'G expiry pnl intrinsic')


def test_static_chain():
    """已到期月份 fallback：get_option_list 空 -> 静态合约表出链（78 个）"""
    fresh()
    m.S.chain_cache = {}
    m.S.month_cache = {}

    class _C0(object):
        def get_option_list(self, undl, month, right, flag):
            return []

        def get_option_detail_data(self, code):
            return None

    ch = m._chain(_C0(), '159915.SZ', '202612')
    eq(len(ch['C']), 39, 'I static C count')
    eq(len(ch['P']), 39, 'I static P count')
    d = ch['C'][0][1]
    ok(str(d['InstrumentID']).endswith('.SZO'), 'I static code suffix', d['InstrumentID'])
    ok(float(d['OptExercisePrice']) > 0, 'I static strike > 0', d['OptExercisePrice'])
    eq(int(d['ExpireDate']), 20261223, 'I static expire')
    ok(d['OptType'] == 'C', 'I static OptType', d['OptType'])
    ks = sorted(float(x[1]['OptExercisePrice']) for x in ch['P'])
    ok(ks == sorted(ks) and len(set(ks)) == 39, 'I static strikes distinct')
    # 无静态表的月份仍 fail-closed 返回空链
    ch2 = m._chain(_C0(), '159915.SZ', '209912')
    eq(len(ch2['C']) + len(ch2['P']), 0, 'I unknown month still empty')
    # K 默认配置：在售月 202703 + 回测区间对齐数据起点
    ok(m.MONTH_MODE == 'fixed', 'K month mode fixed', m.MONTH_MODE)
    ok(m.FIXED_MONTH == '202703', 'K fixed month in-sale', m.FIXED_MONTH)
    eq(m.BT_START, 20260723, 'K bt start = 202703 1m start')
    eq(m.BT_END, 20261231, 'K bt end = last bar trading day')
    eq(m.BT_EOD_HM, 1459, 'K bt eod hm = v1_4 (1459)')
    ok(m._month_now(_C0(), '159915.SZ') == '202703', 'K month_now fixed -> 202703')


def test_self_match():
    """J 脚本内自撮合（方案 B）：回测不调 passorder、实盘锁不变"""
    fresh()
    called = [0]

    def _boom(*a, **k):
        called[0] += 1
        return None

    setattr(m, 'passorder', _boom)
    m.SELF_MATCH = 1
    okp = m._passorder(None, 50, '10000001.SHO', 1, 0.05, 'open')
    ok(okp == 1, 'J self-match backtest returns 1', okp)
    eq(called[0], 0, 'J self-match does not call passorder')
    eq(m.S.sm_logged, 1, 'J self-match logs once flag')
    # 关掉自撮合 -> 改走 QMT passorder
    m.SELF_MATCH = 0
    okp = m._passorder(None, 50, '10000001.SHO', 1, 0.05, 'open')
    ok(okp == 1 and called[0] == 1, 'J SELF_MATCH=0 falls back to passorder', called[0])
    # 实盘形态：自撮合不生效（仍受 LIVE_CONFIRM 锁）
    m.SELF_MATCH = 1
    m.LIVE_CONFIRM = 0
    m._BT['on'] = False
    okp = m._passorder(None, 50, '10000001.SHO', 1, 0.05, 'open')
    eq(okp, 0, 'J live still gated by LIVE_CONFIRM')
    eq(called[0], 1, 'J live gate returns before passorder')
    # 复原
    m.SELF_MATCH = 1
    fresh()
    _stub_passorder()


def main():
    _stub_passorder()
    test_static_chain()
    test_td()
    test_buckets()
    test_pick()
    test_ema()
    test_close_lot()
    test_signal()
    test_exit()
    test_self_match()
    test_bt_time_range()
    test_e2e()
    print('PASS %d  FAIL %d' % (PASS[0], len(FAIL)))
    if FAIL:
        for f in FAIL:
            print(' -', f)
        sys.exit(1)




# ================= H. 端到端（假 QMT 环境） =================
class _DF(object):
    pass


class FC(object):
    """假 QMT ContextInfo：1m K 线 / 期权链 / 合约详情 / 回测时钟"""

    def __init__(self):
        self.bars = {}
        self.chain = {}
        self.detail = {}
        self.bar_ts = []
        self.barpos = 0
        self.period = '1m'
        self.do_back_test = True

    def get_market_data_ex(self, fields, codes, period, start, end, count,
                           fill, isdict, one):
        out = {}
        for c in codes:
            rows = self.bars.get(c) or []
            if end:
                rows = [r for r in rows if r[0][:12] <= end[:12]]
            if count and count > 0:
                rows = rows[-count:]
            df = _DF()
            df.index = [r[0] for r in rows]
            df.columns = ['open', 'high', 'low', 'close', 'volume']
            df.values = [[r[1], r[2], r[3], r[4], 1.0] for r in rows]
            out[c] = df
        return out

    def get_option_list(self, undl, month, right, flag):
        return list((self.chain.get((undl, month)) or {}).get(right, []))

    def get_option_detail_data(self, code):
        return self.detail.get(code)

    def get_bar_timetag(self, bp):
        import time
        t = self.bar_ts[bp]
        tt = time.strptime(t[:12], '%Y%m%d%H%M')
        return int(time.mktime(tt)) * 1000

    def is_last_bar(self):
        return self.barpos >= len(self.bar_ts) - 1


def _day_ts(day):
    out = []
    for i in range(0, 121):
        mins = 9 * 60 + 30 + i
        out.append('%08d%04d00' % (day, (mins // 60) * 100 + mins % 60))
    for i in range(1, 121):
        mins = 13 * 60 + i
        out.append('%08d%04d00' % (day, (mins // 60) * 100 + mins % 60))
    return out


def test_bt_time_range():
    """L 时间范围口径（v1_4 两处）：区间外提前 return + BT_EOD_HM=1459"""
    import tempfile
    tmp = tempfile.mkdtemp()
    ts = _day_ts(20261102)[:30]
    etf = [[t, 3.0, 3.005, 2.995, 3.0] for t in ts]

    # --- L1 区间外（< BT_START）：只推状态，不计 bars、不出日终、不终局、不下单 ---
    fresh()
    m.LOG_DIR = tmp
    m._BT['on'] = False
    m._BT['ymd'] = 0
    m._BT['hm'] = 0
    m._BT['closed'] = 0
    _ols, _ole = m.BT_START, m.BT_END
    m.BT_START = 20270201
    m.BT_END = 20270228
    C = FC()
    C.bar_ts = ts
    C.bars['159915.SZ'] = etf
    m.init(C)
    for i in range(len(ts)):
        C.barpos = i
        m.handlebar(C)
    eq(m.S.st['bars'], 0, 'L1 out-of-range bars = 0')
    eq(m.S.st['days'], 0, 'L1 out-of-range days = 0')
    eq(m.S.st['open'], 0, 'L1 out-of-range no trades')
    eq(len(m.S.lots), 0, 'L1 out-of-range no lots')
    eq(m._BT['closed'], 0, 'L1 out-of-range not closed')
    eq(m.S.last_t.get('159915.SZ'), ts[-1], 'L1 out-of-range state advanced')
    ok(m.S.spot_u.get('159915.SZ') == 3.0, 'L1 out-of-range spot updated',
       m.S.spot_u.get('159915.SZ'))
    m.BT_START, m.BT_END = _ols, _ole

    # --- L2 区间内（同一数据）：计 bars、进日终 ---
    fresh()
    m.LOG_DIR = tmp
    m._BT['on'] = False
    m._BT['ymd'] = 0
    m._BT['hm'] = 0
    m._BT['closed'] = 0
    C2 = FC()
    C2.bar_ts = ts
    C2.bars['159915.SZ'] = etf
    m.init(C2)
    for i in range(len(ts)):
        C2.barpos = i
        m.handlebar(C2)
    eq(m.S.st['bars'], len(ts), 'L2 in-range bars counted')

    # --- L3 BT_EOD_HM=1459：14:58 bar 不终局，14:59 bar 终局 ---
    ts1 = _day_ts(20261102)
    etf1 = [[t, 3.0, 3.005, 2.995, 3.0] for t in ts1]
    idx548 = None
    for i, t in enumerate(ts1):
        if t.startswith('202611021458'):
            idx548 = i
    ok(idx548 is not None, 'L3 found 14:58 bar', idx548)
    fresh()
    m.LOG_DIR = tmp
    m._BT['on'] = False
    m._BT['ymd'] = 0
    m._BT['hm'] = 0
    m._BT['closed'] = 0
    _ols, _ole = m.BT_START, m.BT_END
    m.BT_START = 20261102
    m.BT_END = 20261102
    C3 = FC()
    C3.bar_ts = ts1
    C3.bars['159915.SZ'] = etf1
    m.init(C3)
    for i in range(idx548 + 1):
        C3.barpos = i
        m.handlebar(C3)
    eq(m._BT['hm'], 1458, 'L3 hm at 14:58 bar')
    eq(m._BT['closed'], 0, 'L3 not closed at 14:58')
    C3.barpos = idx548 + 1
    m.handlebar(C3)
    eq(m._BT['hm'], 1459, 'L3 hm at 14:59 bar')
    eq(m._BT['closed'], 1, 'L3 closed at 14:59 (BT_EOD_HM)')
    m.BT_START, m.BT_END = _ols, _ole




def test_e2e():
    import tempfile
    tmp = tempfile.mkdtemp()
    fresh()
    m.LOG_DIR = tmp
    # 本组用 202612 合成链，与默认 FIXED_MONTH（在售 202703）解耦
    _old_fm = m.FIXED_MONTH
    m.FIXED_MONTH = '202612'
    m._BT['on'] = False
    m._BT['ymd'] = 0
    m._BT['hm'] = 0
    C = FC()
    ts = _day_ts(20261102) + _day_ts(20261103)
    C.bar_ts = ts
    # 日1 横盘 3.00；日2 起连续下跌
    etf = []
    price = 3.00
    for i, t in enumerate(ts):
        if i >= 241:
            price -= 0.01
        etf.append([t, price, price + 0.005, price - 0.005, price])
    C.bars['159915.SZ'] = etf
    # 期权链：2.40 ~ 3.60，步长 0.05
    cl = {'C': [], 'P': []}
    for i in range(25):
        k = round(2.40 + 0.05 * i, 2)
        for side in ('C', 'P'):
            code = '100%05d.SHO' % (int(round(k * 100)) + (0 if side == 'C' else 500))
            cl[side].append(code)
            C.detail[code] = {'OptExercisePrice': k, 'ExpireDate': 20261223,
                              'OptType': side, 'InstrumentID': code}
            C.bars[code] = [[t, 0.05, 0.05, 0.05, 0.05] for t in ts]
    C.chain[('159915.SZ', '202612')] = cl

    m.init(C)
    opened = 0
    for i in range(len(ts)):
        C.barpos = i
        m.handlebar(C)
    opened = m.S.st['open']
    ok(opened > 0, 'H e2e opened some lots', opened)
    ok(m.S.st['sig_b'] > 0, 'H e2e B signals fired', m.S.st['sig_b'])
    # 把某个已持仓的合约价格拉高到 +20% -> 下一根 bar 应止盈
    lot = m.S.lots[0]
    code = lot['code']
    for r in C.bars[code]:
        r[1] = r[2] = r[3] = r[4] = 0.07
    C.barpos = len(ts) - 1
    m.handlebar(C)
    ok(m.S.st['tp_n'] > 0, 'H e2e tp triggered', m.S.st['tp_n'])
    print('E2E opened=%d sig_b=%d tp=%d' % (opened, m.S.st['sig_b'], m.S.st['tp_n']))
    m.FIXED_MONTH = _old_fm


if __name__ == '__main__':
    main()
