# -*- coding: utf-8 -*-
"""cp588000_buy_options_v1.py 的离线自测（本地 mock QMT，不连券商、不下单）

跑法：python3 selftest_cp588000.py
覆盖：
  1. 交易时段偏移 / 多周期切桶 / TD Setup 首次穿越
  2. 档位轮转与行权价拾取
  3. 端到端回放：init + 逐根 handlebar（10 个交易日合成行情），
     验证开仓、EMA 过滤、止盈、到期结清、终局摘要都有输出且不抛异常
"""
import os
import sys
import time
import datetime

os.environ['TZ'] = 'Asia/Shanghai'
try:
    time.tzset()
except BaseException:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import importlib.util  # noqa: E402

MOD = os.environ.get('CP588_MOD', '')
if MOD:
    _spec = importlib.util.spec_from_file_location('cp588_mod', MOD)
    M = importlib.util.module_from_spec(_spec)
    sys.modules['cp588_mod'] = M
    _spec.loader.exec_module(M)
    print('[selftest] module = %s' % MOD)
else:
    import cp588000_buy_options_v1 as M  # noqa: E402

FAIL = []


def ok(cond, msg):
    if cond:
        print('  OK   %s' % msg)
    else:
        FAIL.append(msg)
        print('  FAIL %s' % msg)


# ====================== 1. 纯函数 ======================
def t_units():
    print('[1] 纯函数')
    ok(M._sess_off(931) == (1, 1), '_sess_off(931) = (1,1)')
    ok(M._sess_off(1130) == (1, 120), '_sess_off(1130) = (1,120)')
    ok(M._sess_off(1301) == (2, 1), '_sess_off(1301) = (2,1)')
    ok(M._sess_off(1500) == (2, 120), '_sess_off(1500) = (2,120)')
    ok(M._sess_off(1200) == (0, 0), '_sess_off(1200) = (0,0) 午休不算')

    closes = [10.0 - i * 0.1 for i in range(20)]
    days = ['20261102'] * 20
    cnt = M._setup_counts(closes, days, 4, sell=False)
    ok(cnt[12] == 9, '连续下跌 13 根 -> Buy Setup=9（实得 %d）' % cnt[12])
    cnt_s = M._setup_counts(closes, days, 4, sell=True)
    ok(max(cnt_s) == 0, '下跌序列的 Sell Setup 恒 0')

    # 隔夜重数
    d2 = ['20261102'] * 10 + ['20261103'] * 10
    c2 = M._setup_counts(closes, d2, 4, sell=False)
    ok(c2[10] == 0 and c2[11] == 0, '跨日首 4 根计数为 0（隔夜重数）')

    rows = [{'k': 1.0 + 0.05 * i} for i in range(21)]
    spot = 1.30
    atm = M._atm_idx(rows, spot)
    ok(abs(rows[atm]['k'] - 1.30) < 1e-9, 'ATM 档 = 最接近现价的行权价')
    p3 = M._pick_strike(rows, spot, 3)
    ok(abs(p3['k'] - (1.30 + 0.15)) < 1e-9, '虚3 = ATM + 3 档')
    m3 = M._pick_strike(rows, spot, -3)
    ok(abs(m3['k'] - (1.30 - 0.15)) < 1e-9, '实3 = ATM - 3 档')
    ok(M.CALL_CYCLE == tuple(o for o in M._CALL_CYCLE_ALL if o >= 1),
       'call 轮转序列 = 原序列过滤后只留虚值档（虚3虚2虚1）')
    ok(all(o >= 1 for o in M.CALL_CYCLE),
       'MIN_CALL_OTM=1：CALL_CYCLE 不含 ATM(0)/实1~实3')
    ok(M.CALL_CYCLE and 3 in M.CALL_CYCLE and 1 in M.CALL_CYCLE,
       '过滤后仍保留虚3/虚1，不会只剩单一档位')

    e = M._Ema(5)
    e.seed([1.0, 1.0, 1.0])
    ok(abs(e.v - 1.0) < 1e-12, 'EMA 播种：常数序列收敛到该常数')


# ====================== 2. mock QMT ======================
def _bar_time(day, idx):
    """day: date; idx: 0..239 -> ('YYYYMMDDHHMM', datetime)"""
    if idx < 120:
        t = datetime.datetime(day.year, day.month, day.day, 9, 31) + datetime.timedelta(minutes=idx)
    else:
        t = datetime.datetime(day.year, day.month, day.day, 13, 1) + datetime.timedelta(minutes=idx - 120)
    return t


class _DF(object):
    def __init__(self, rows):
        self.index = [r['t'] for r in rows]
        self.columns = ['open', 'high', 'low', 'close', 'volume']
        self.values = [[r['o'], r['h'], r['l'], r['c'], r['v']] for r in rows]


class _Ctx(object):
    pass


class Mock(object):
    """最小 QMT 环境：合成 588000 1m + 季度期权链 + 虚拟账号"""

    def __init__(self, days=None, strikes=None, month='202703',
                 exp_ymd=20270324, capital=500000.0):
        self.days = days or self._mk_days()
        self.month = month
        self.exp_ymd = exp_ymd
        self.capital = capital
        self.cash = capital
        self.pos = {}          # code -> qty
        self.bars_1m = []
        self.opt = {}          # code -> dict(detail)
        self.opt_series = {}   # code -> {t: px}
        self.cur_ts = 0
        self.cur_t = ''
        self.is_last = False
        self.strikes = strikes or [round(0.80 + 0.05 * i, 2) for i in range(25)]
        self._gen()

    # ---- 行情 ----
    def _mk_days(self):
        out = []
        d = datetime.date(2026, 11, 2)
        while len(out) < 10:
            if d.weekday() < 5:
                out.append(d)
            d += datetime.timedelta(days=1)
        return out

    def _gen(self):
        px = 1.32
        self.spot_at = {}
        for day in self.days:
            for i in range(240):
                # 每日节奏：先跌 45 根（造 Buy Setup 9 且跌到 EMA 下方）
                # -> 急涨 55 根（造 call 止盈）-> 回落 -> 小幅回升
                if i < 45:
                    px -= 0.0012
                elif i < 100:
                    px += 0.0018
                elif i < 160:
                    px -= 0.0010
                else:
                    px += 0.0002
                px = max(0.5, px)
                t = _bar_time(day, i)
                ts = t.strftime('%Y%m%d%H%M') + '00'
                hi = px + 0.0008
                lo = px - 0.0008
                self.bars_1m.append({'t': ts, 'o': px, 'h': hi, 'l': lo, 'c': px, 'v': 100.0})
                self.spot_at[ts] = px
        # 期权价格：内在价值 + 时间价值（随价差衰减），逐 bar 重算
        for k in self.strikes:
            code_c = self._code(k, 'C')
            code_p = self._code(k, 'P')
            self.opt[code_c] = {'OptExercisePrice': k, 'ExpireDate': self.exp_ymd,
                                'OptUnit': 10000, 'OptType': 'C',
                                'OptUndlCode': M.UNDL}
            self.opt[code_p] = {'OptExercisePrice': k, 'ExpireDate': self.exp_ymd,
                                'OptUnit': 10000, 'OptType': 'P',
                                'OptUndlCode': M.UNDL}
            self.opt_series[code_c] = {}
            self.opt_series[code_p] = {}
            for b in self.bars_1m:
                s = b['c']
                tv = 0.06 * pow(2.718281828, -pow((k - s) / 0.30, 2))
                c = max(0.0005, max(0.0, s - k) + tv)
                p = max(0.0005, max(0.0, k - s) + tv)
                self.opt_series[code_c][b['t']] = round(c, 4)
                self.opt_series[code_p][b['t']] = round(p, 4)

    def _code(self, k, right):
        base = 10000000 if right == 'C' else 10050000
        return '%d.SHO' % (base + int(round(k * 100)))

    # ---- QMT API ----
    def get_market_data_ex(self, fields, codes, period, start, end, count,
                           dividend_type='none', fill_data=True, is_subscribe=True):
        out = {}
        for code in codes:
            if code == M.UNDL:
                rows = [b for b in self.bars_1m if (not end or b['t'] <= end)]
            else:
                ser = self.opt_series.get(code) or {}
                rows = []
                for b in self.bars_1m:
                    if end and b['t'] > end:
                        continue
                    px = ser.get(b['t'])
                    if px is None:
                        continue
                    rows.append({'t': b['t'], 'o': px, 'h': px, 'l': px, 'c': px, 'v': 1.0})
            if count and len(rows) > count:
                rows = rows[-count:]
            out[code] = _DF(rows)
        return out

    def get_option_list(self, undl, month, opttype, available):
        if str(month) != self.month:
            return []
        return [self._code(k, opttype) for k in self.strikes]

    def get_option_detail_data(self, code):
        return self.opt.get(code)

    def get_trade_detail_data(self, acct, acct_type, kind):
        if kind == 'position':
            out = []
            for code, qty in self.pos.items():
                if qty <= 0:
                    continue
                o = _Ctx()
                o.m_strInstrumentID = code.split('.')[0]
                o.m_strExchangeID = code.split('.')[-1]
                o.m_nVolume = qty
                o.m_nCanUseVolume = qty
                o.m_dOpenPrice = 0.0
                o.m_eSideFlag = '0'
                o.m_dRealUsedMargin = 0.0
                o.m_dMargin = 0.0
                o.m_dOpenCost = 0.0
                out.append(o)
            return out
        if kind == 'account':
            o = _Ctx()
            o.m_dAvailable = self.cash
            o.m_dBalance = self.cash
            return [o]
        return []

    def get_bar_timetag(self, barpos):
        return int(self.cur_ts * 1000)

    def is_last_bar(self):
        return bool(self.is_last)

    def passorder(self, op, otype, acct, code, prtype, px, qty, *args):
        code = M._norm_code(code)
        q = int(qty)
        if op == 50:      # 买入开仓
            cost = px * 10000 * q
            if cost > self.cash:
                return 0
            self.cash -= cost
            self.pos[code] = self.pos.get(code, 0) + q
            return 1
        if op == 51:      # 卖出平仓
            have = self.pos.get(code, 0)
            if have < q:
                return 0
            self.cash += px * 10000 * q
            self.pos[code] = have - q
            return 1
        return 0


# ====================== 3. 端到端回放 ======================
def t_backtest():
    print('[2] 端到端回放（10 个交易日合成行情）')
    mock = Mock()
    M.S.logf = None
    M.get_trade_detail_data = mock.get_trade_detail_data
    M.passorder = mock.passorder

    C = _Ctx()
    C.do_back_test = True
    C.period = '1m'
    C.account = 'MOCK'
    C.accountType = 'STOCK_OPTION'
    C.barpos = 0
    C.get_market_data_ex = mock.get_market_data_ex
    C.get_option_list = mock.get_option_list
    C.get_option_detail_data = mock.get_option_detail_data
    C.get_bar_timetag = mock.get_bar_timetag
    C.is_last_bar = mock.is_last_bar

    M.init(C)
    ok(M._BT['on'] is True, '回测态识别（do_back_test=True）')

    n = 0
    for i, b in enumerate(mock.bars_1m):
        t = datetime.datetime.strptime(b['t'][:12], '%Y%m%d%H%M')
        mock.cur_ts = time.mktime(t.timetuple())
        mock.cur_t = b['t']
        mock.is_last = (i == len(mock.bars_1m) - 1)
        C.barpos = i
        M.handlebar(C)
        n += 1

    st = M.S.st
    print('  ---- 统计 ----')
    print('  bars=%d 信号 B=%d（EMA拦 %d） S=%d' % (
        st['bars'], st['b_sig'], st['b_blocked_ema'], st['s_sig']))
    print('  call 开仓 %d 次 / %d 手，止盈 %d 次，当前 %d 手' % (
        st['call_open'], st['call_lots'], st['call_tp'], M.S.call_lots))
    print('  put  开仓 %d 次 / %d 手，当前 %d 手' % (
        st['put_open'], st['put_lots'], M.S.put_lots))
    print('  到期 %d 笔（归零 %d），已实现 %+.1f 元，浮动 %+.1f 元' % (
        st['expire'], st['expire_zero'], st['realized'], M._unrealized(C)))
    print('  资金：初始 %.0f 余额 %.0f' % (mock.capital, mock.cash))

    ok(st['bars'] > 2000, '回放覆盖全部 bar（%d）' % st['bars'])
    ok(st['b_sig'] > 0, '至少出现 1 次 B 信号')
    ok(st['s_sig'] > 0, '至少出现 1 次 S 信号')
    ok(st['call_open'] > 0, 'B 信号真的开了 call（%d 次）' % st['call_open'])
    ok(st['call_tp'] > 0, '至少发生 1 次 call 止盈（%d）' % st['call_tp'])
    ok(M.S.call_lots <= M.CALL_MAX_LOTS, 'call 手数不超上限（%d<=%d）' % (
        M.S.call_lots, M.CALL_MAX_LOTS))
    ok(M.S.put_lots <= M.PUT_MAX_LOTS, 'put 手数不超上限（%d<=%d）' % (
        M.S.put_lots, M.PUT_MAX_LOTS))
    ok(st['fail'] == 0, '无下单失败（%d）' % st['fail'])
    ok(abs(mock.cash - (mock.capital + st['realized'])) < 1e6, '虚拟资金与自建账本同量级')
    ok(M._BT['closed'] == 1, '走完区间触发终局摘要')
    # ---- v1_2 可观测性：区间取实际首末 bar、成本含开仓侧摩擦 ----
    ok(st['first_bar'] > 0 and st['last_bar'] >= st['first_bar'],
       '终局区间取实际首末 bar（%d~%d）' % (st['first_bar'], st['last_bar']))
    ok(st['first_bar'] != M.BT_START * 10000,
       '区间不再打 BT_START 常量（%s）' % M._bar_str(st['first_bar']))
    ok(M._bar_str(202612031030) == '2026-12-03 10:30' and M._bar_str(0) == '-',
       '_bar_str 格式化')
    _lots = st['call_lots'] + st['put_lots']
    ok(abs(st['spread_open'] - M.SPREAD_TICK_YUAN * _lots) < 1e-6,
       '开仓价差已入账（%.1f元 / %d手）' % (st['spread_open'], _lots))
    ok(abs(st['fee_open'] - M.FEE_OPEN * _lots) < 1e-6,
       '开仓手续费按 FEE_OPEN=%.2f 入账（%.1f元）' % (M.FEE_OPEN, st['fee_open']))
    ok(abs(st['spread'] - (st['spread_open'] + st['spread_close'])) < 1e-6 and
       abs(st['fee'] - (st['fee_open'] + st['fee_close'] + st['fee_expire'])) < 1e-6,
       '成本合计 = 开仓 + 平仓 + 到期（口径不分叉）')
    ok(st['spread'] > st['spread_close'], 'v1_1 漏计的开仓价差已补上（%.1f > %.1f）' % (
        st['spread'], st['spread_close']))


def t_expiry():
    print('[3] 到期结清')
    mock = Mock()
    M.get_trade_detail_data = mock.get_trade_detail_data
    M.passorder = mock.passorder
    C = _Ctx()
    C.do_back_test = True
    C.period = '1m'
    C.get_market_data_ex = mock.get_market_data_ex
    C.get_option_list = mock.get_option_list
    C.get_option_detail_data = mock.get_option_detail_data
    C.get_bar_timetag = mock.get_bar_timetag
    C.is_last_bar = mock.is_last_bar
    M.init(C)
    M._BT['ymd'], M._BT['hm'] = 20261231, 1500
    code = mock._code(1.30, 'C')
    M.S.led[code] = {'code': code, 'right': 'C', 'qty': 2, 'avg': 0.05, 'mult': 10000,
                     'strike': 1.30, 'exp': 20261230, 'open_ymd': 20261201, 'open_hm': 1000}
    M.S.call_lots = 2
    M.S.st['call_lots'] = 2
    M._do_exits(C)
    ok(M.S.st['expire'] == 1, 'DTE<=0 触发到期结清（%d）' % M.S.st['expire'])
    ok(code not in M.S.led, '到期后从账本移除')
    ok(M.S.call_lots == 0, '到期后手数释放')


def main():
    t_units()
    t_backtest()
    t_expiry()
    print('')
    if FAIL:
        print('FAILED %d 项：' % len(FAIL))
        for f in FAIL:
            print('  - ' + f)
        return 1
    print('ALL PASSED')
    return 0


if __name__ == '__main__':
    sys.exit(main())
