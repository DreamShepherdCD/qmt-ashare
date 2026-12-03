# -*- coding: utf-8 -*-
"""CP588000 \u590d\u523b\u7248\uff08\u4e70\u65b9\u53cc\u817f\uff0cQMT \u5185\u7f6e Python \u7b56\u7565\uff09

\u7528\u9014
----
\u628a\u5916\u90e8\u62a5\u544a\u300cCP588000\u300d\u63cf\u8ff0\u7684\u7b56\u7565\u5728 QMT \u91cc\u539f\u6837\u8dd1\u4e00\u904d\uff0c\u770b\u5b9e\u9645\u6548\u679c\u3002
\u590d\u523b\u4f9d\u636e\u662f**\u7b56\u7565\u63cf\u8ff0**\uff0c\u4e0d\u662f\u5bf9\u65b9\u4ea4\u4ed8\u7684\u4ee3\u7801\uff08\u5bf9\u65b9\u4ee3\u7801 signals \u6052\u7a7a\u3001EMA610 \u672a\u63a5\u7ebf\u3001
\u65e0\u5230\u671f\u7ed3\u7b97\uff0c\u672c\u8eab\u4e0d\u53ef\u80fd\u6210\u4ea4\uff0c\u89c1\u8bc4\u5ba1\u8bb0\u5f55\uff09\u3002

\u7b56\u7565\u672c\u4f53\uff08\u7167\u63cf\u8ff0\u9010\u6761\u5b9e\u73b0\uff09
--------------------------
1. \u6807\u7684 588000.SH\uff0c\u4e3b\u56fe 1 \u5206\u949f\uff1b\u7528 1m K \u7ebf\u5408\u6210 2/3/5/8 \u5206\u949f\u5468\u671f\u3002
2. \u5404\u5468\u671f\u72ec\u7acb\u5224 TD Setup 9\uff1a
     Buy  Setup 9\uff08\u8fde\u7eed 9 \u6839 close < close[4]\uff09 = \u5408\u683c B
     Sell Setup 9\uff08\u8fde\u7eed 9 \u6839 close > close[4]\uff09 = \u5408\u683c S
   \u8ba1\u6570\u5c5e\u300c\u9996\u6b21\u7a7f\u8d8a\u300d\u53e3\u5f84\uff1a\u672c\u5468\u671f\u9996\u6b21\u5230\u8fbe 9 \u624d\u7b97\u4e00\u6b21\u4fe1\u53f7\uff0c\u7d2f\u52a0\u671f\u4e0d\u518d\u91cd\u590d\u89e6\u53d1\u3002
   \u8ba1\u6570\u6309\u4ea4\u6613\u65e5\u5207\u5206\uff08\u9694\u591c\u4ece 0 \u91cd\u6570\uff09\uff0c\u4e0e\u4e91\u7aef A \u80a1 TD \u53e3\u5f84\u4e00\u81f4\u3002
3. B \u4fe1\u53f7\u989d\u5916\u8981\u6c42 1 \u5206\u949f EMA610 \u8fc7\u6ee4\uff1aclose <= EMA610 * (1 - 0.5%)\uff08\u53ea\u8fc7\u6ee4 B\uff0c\u4e0d\u8fc7\u6ee4 S\uff09\u3002
4. \u5408\u7ea6\uff1a\u5b63\u5ea6\u671f\u6743\uff08\u4e09\u4e2a\u6708\u5230\u671f\uff09\u2014\u2014\u5728\u5b63\u6708\uff083/6/9/12\uff09\u91cc\u9009 DTE \u6700\u63a5\u8fd1 90 \u5929\u3001
   \u4e14\u843d\u5728 [MIN_ENTRY_DTE, MAX_ENTRY_DTE] \u5185\u7684\u5230\u671f\u6708\u3002
5. Call \u6863\u4f4d\u8f6e\u8f6c\uff1a\u6bcf\u9047\u4e00\u4e2a\u5408\u683c B\uff0c\u6309
     \u865a3 \u2192 \u865a2 \u2192 \u865a1 \u2192 \u865a3 \u2192 \u865a2 \u2192 \u865a1
   \u5faa\u73af\u53d6\u6863\uff08\u865a = \u884c\u6743\u4ef7\u9ad8\u4e8e\u73b0\u4ef7\u7684\u865a\u503c call\uff09\u3002
   v1_1 \u8d77 MIN_CALL_OTM=1 \u21d2 \u53ea\u4e70\u865a\u503c\u6863\uff0c\u539f\u5e8f\u5217\u91cc\u7684 ATM(0) \u4e0e\u5b9e1~\u5b9e3 \u88ab\u8fc7\u6ee4\u6389\u3002
   \u52a8\u56e0\uff08v1 \u56de\u6d4b\u5b9e\u6d4b\uff09\uff1a50 \u624b\u91cc\u6709 10 \u624b\u4e70\u5728\u5b9e1~\u5b9e3\uff0c19,903 \u5143\u4e2d 12,000 \u5143\u662f\u5185\u5728\u4ef7\u503c\u3001
   delta\u22480.85~0.95\uff0c\u6807\u7684\u4ece 1.70 \u8dcc\u5230 1.25 \u65f6\u8fd9 10 \u624b\u662f\u4e3b\u8981\u4e8f\u635f\u653e\u5927\u5668\uff1b
   \u5b9e\u503c call \u7b49\u4e8e\u7528\u671f\u6743\u4ef7\u4e70\u6b63\u80a1\uff0c\u8fdd\u80cc\u300c\u4e70 call \u8d4c\u6ce2\u52a8/\u53f3\u5c3e\u300d\u7684\u5b9a\u4f4d\u3002
6. \u5f00\u4ed3\u624b\u6570\uff1a1/2/3/5/8 \u5206\u949f\u5468\u671f\u5206\u522b\u5f00 1/2/3/5/8 \u624b\uff08\u540c\u4e00\u4fe1\u53f7\u5468\u671f\u5404\u5f00\u5404\u7684\uff09\u3002
7. \u6bcf\u9047\u5408\u683c S\uff1a\u5356 put \u6863\u4f4d = \u865a10\uff08\u884c\u6743\u4ef7\u4f4e\u4e8e\u73b0\u4ef7 10 \u4e2a\u6863\u4f4d\uff09\uff0c\u5f00 1 \u624b\uff08PUT_LOTS\uff09\u3002
8. \u51fa\u573a\uff1aCall \u6743\u5229\u91d1\u8f83\u5f00\u4ed3\u5747\u4ef7\u4e0a\u6da8 >= CALL_TP_PCT(35%) \u5373\u5356\u51fa\u5e73\u4ed3\uff1b
   Put \u6c38\u4e0d\u5e73\u4ed3\uff08PUT_TP_PCT=0\uff09\uff0c\u4e00\u76f4\u6301\u6709\u5230\u5230\u671f\u3002
9. \u4e0a\u9650\uff1aCall \u5408\u8ba1 50 \u624b\u3001Put \u5408\u8ba1 100 \u624b\u3002
10. \u4e0d\u8bbe\u6b62\u635f\uff08\u63cf\u8ff0\u91cc\u6ca1\u6709\uff09\uff1b\u4e70\u65b9\u6700\u5927\u4e8f\u635f = \u5df2\u4ed8\u6743\u5229\u91d1\u3002
11. \u5230\u671f\uff1aQMT \u56de\u6d4b\u6ca1\u6709\u5230\u671f\u7ed3\u7b97\uff0c\u672c\u811a\u672c\u81ea\u5efa\u8d26\u672c\uff0c\u5230\u671f\u65e5\u6309\u6700\u540e\u6210\u4ea4\u4ef7\u7ed3\u6e05
    \uff08\u65e0\u4ef7\u5219\u6309\u5185\u5728\u4ef7\u503c\uff09\uff0c\u5e76\u8bb0\u4e00\u884c\u300c\u5230\u671f\u300d\u3002

\u53e3\u5f84\u8bf4\u660e\uff08\u4e0e\u751f\u4ea7\u811a\u672c v5_6 \u7684\u5dee\u522b\uff09
----------------------------------
* \u672c\u811a\u672c\u662f**\u4e70\u65b9**\uff1a\u4e70\u5165\u5f00\u4ed3 op=50\u3001\u5356\u51fa\u5e73\u4ed3 op=51\uff08\u4e0a\u4ea4\u6240 ETF \u671f\u6743\u56db\u679a\u4e3e\uff09\u3002
  v5_6 \u662f\u5356\u65b9\uff0852/53\uff09\u3002
* \u76c8\u4e8f\u4ee5**\u81ea\u5efa\u8d26\u672c**\u4e3a\u51c6\uff08\u5e73\u53f0\u4f59\u989d\u5bf9\u671f\u6743\u4e49\u52a1\u4ed3\u4e0d\u53ef\u9760\uff0c\u5bf9\u6743\u5229\u4ed3\u4e5f\u4e0d\u542b\u6743\u5229\u91d1\u53e3\u5f84\uff09\uff0c
  \u5e73\u53f0\u865a\u62df\u8d26\u53f7\u53ea\u7528\u4e8e\u6210\u4ea4\u590d\u6838\u4e0e\u8d44\u91d1\u95e8\u3002
* \u4ef7\u5dee\u6210\u672c\u6309 SPREAD_TICK_YUAN \u5143/\u5f20\u9010\u7b14\u6263\uff08\u56de\u6d4b\u65e0\u76d8\u53e3\uff1b\u4e70\u65b9\u5f00\u4ed3\u4ed8 ask\u3001\u5e73\u4ed3\u5403 bid\uff0c
  \u5404 1 \u4e2a tick \u21d2 \u5f80\u8fd4\u6309 1 \u5143/\u5f20 \u8bb0\u4e3a 1 tick \u5355\u8fb9\u3001\u5408\u8ba1 2 \u6b21\u5355\u8fb9\uff09\u3002
  v1_2 \u8d77**\u5f00\u4ed3\u5373\u8ba1**\uff1av1_1 \u53ea\u5728\u5e73\u4ed3\u65f6\u7d2f\u52a0\uff0c0 \u5e73\u4ed3\u7684\u8f6e\u6b21\u6210\u672c\u884c\u6052\u663e\u793a 0.0\uff08\u8bef\u5bfc\uff09\u3002
* \u624b\u7eed\u8d39\uff1a\u4e70\u65b9\u5f00\u4ed3\u6309\u5b9e\u6d4b\u53e3\u5f84 FEE_OPEN=0.00\u3001\u5e73\u4ed3 FEE_CLOSE=1.70 \u5143/\u5f20
  \uff08\u5356\u65b9\u5b9e\u6d4b\u300c\u5356\u5f00 0.00 / \u4e70\u5e73 1.70\u300d\uff1b\u4e70\u65b9\u5f00\u4ed3\u672a\u5355\u72ec\u5b9e\u6d4b\uff0c\u6309\u540c\u4e00\u8d39\u7387\u7ed3\u6784\u8bb0\u4e3a 0\uff0c
   \u5982\u9700\u4fdd\u5b88\u53ef\u628a FEE_OPEN \u6539\u6210 1.70 \u590d\u8dd1\u5bf9\u6bd4\uff09\u3002
  \u7ec8\u5c40\u6210\u672c\u884c\u62c6\u300c\u5f00\u4ed3/\u5e73\u4ed3/\u5230\u671f\u300d\u4e09\u6863\uff0c\u5e76\u540c\u65f6\u6253\u5370\u4fdd\u5b88\u6863\uff08\u4e70\u5f00\u4e5f\u6536 1.70\uff09\u53c2\u7167\u503c\u3002

\u8fd0\u884c\u65b9\u5f0f
--------
* \u56de\u6d4b\uff1a\u300c\u6a21\u578b\u7814\u7a76\u300d\u7c7b\u578b\u4e0b\u65b0\u5efa\u7b56\u7565 \u2192 \u4e3b\u56fe 588000.SH\u3001\u5468\u671f 1 \u5206\u949f \u2192 \u6392\u5165\u672c\u4ee3\u7801 \u2192
  \u9762\u677f\u8bbe\u56de\u6d4b\u533a\u95f4\uff08\u9762\u677f\u63a7\u5236\u65f6\u949f\u8303\u56f4\u3001\u4ee3\u7801 START/END \u63a7\u5236\u53d6\u6570\u7a97\u53e3\uff0c\u4e8c\u8005 AND\uff09\u3002
* \u5b9e\u76d8\uff1aBT_ONLY=0 \u4e14 LIVE_CONFIRM=1 \u624d\u4f1a\u771f\u4e0b\u5355\uff1b\u9ed8\u8ba4 LIVE_CONFIRM=0 = \u53ea\u8bb0\u610f\u56fe\u3002
* \u6539\u53c2\u6570\u4e00\u5f8b\u6539\u6587\u4ef6\u9876\u90e8\u5e38\u91cf\u540e\u505c\u7b56\u7565 \u2192 \u91cd\u542f\uff08QMT \u9762\u677f\u4e0d\u4f1a\u81ea\u52a8\u751f\u6210\u540c\u540d\u53c2\u6570\u9879\uff09\u3002

BUILD \u53d8\u66f4\u5386\u53f2
--------------
20261203-1800  v1 \u9996\u7248\uff1a\u590d\u523b\u63cf\u8ff0\u53e3\u5f84\uff08\u591a\u5468\u671f Setup 9 + EMA610 \u8fc7\u6ee4 + \u5b63\u5ea6\u671f\u6743 +
                    \u6863\u4f4d\u8f6e\u8f6c(\u53ea\u4e70\u865a\u503c) + 35% \u6b62\u76c8 + Put \u6c38\u4e0d\u5e73 + \u81ea\u5efa\u8d26\u672c/\u5230\u671f\u7ed3\u6e05\uff09
20261204-0030  v1_2 \u53ea\u6539\u53ef\u89c2\u6d4b\u6027\uff08\u96f6\u51b3\u7b56\u5f71\u54cd\u3001\u96f6\u5165\u573a/\u51fa\u573a/\u4ed3\u4f4d\u53d8\u66f4\uff09\uff1a
                    \u2460 \u7ec8\u5c40\u300c\u533a\u95f4\u300d\u6539\u8bfb**\u5b9e\u9645\u9996\u672b\u8bc4\u4f30 bar**\uff08v1_1 \u6253\u5370 BT_START~BT_END
                      \u5e38\u91cf\uff0c\u4f1a\u88ab\u8bef\u8bfb\u6210\u300c\u56de\u6d4b\u4e86 11 \u4e2a\u6708\u300d\uff09\uff1b\u53d6\u6570\u7a97\u53e3\u53e6\u8d77\u4e00\u884c\u6807\u6ce8\u4e3a\u914d\u7f6e\u503c
                    \u2461 \u6210\u672c\u884c\u63a5\u4e0a**\u5f00\u4ed3\u4fa7\u6469\u64e6**\u2014\u2014v1_1 \u53ea\u5728 _led_close \u7d2f\u52a0 fee/spread\uff0c
                      0 \u5e73\u4ed3\u65f6\u6210\u672c\u884c\u6052\u4e3a 0.0\uff1b\u73b0\u5f00\u4ed3\u5373\u8ba1 FEE_OPEN \u4e0e\u5355\u8fb9\u4ef7\u5dee\uff0c\u5e76\u6309
                      \u5f00\u4ed3/\u5e73\u4ed3/\u5230\u671f\u4e09\u6863\u62c6\u5f00\u3001\u6807\u53e3\u5f84\u6765\u6e90 + \u4fdd\u5b88\u6863\u53c2\u7167
20261204-0052  v1_3 \u53ea\u6539\u53ef\u89c2\u6d4b\u6027\uff08\u96f6\u51b3\u7b56\u5f71\u54cd\u3001\u96f6\u5165\u573a/\u51fa\u573a/\u4ed3\u4f4d\u53d8\u66f4\uff09\uff1a
                    \u2460 BT.DAY \u6807\u7b7e\u9519\u4e00\u5929 \u2014\u2014 \u65e5\u5207\u65f6\u6807\u7b7e\u53d6\u7684\u662f**\u65b0\u7684\u4e00\u5929**\uff08\u5982 08-07 09:30
                      \u6253\u300c\u65e5\u7ec8 20260807\u300d\uff09\uff0c\u800c\u7edf\u8ba1\u53e3\u5f84\u662f\u521a\u7ed3\u675f\u7684\u4e0a\u4e00\u4ea4\u6613\u65e5\uff0808-06\uff09\uff1b
                      \u73b0\u4f20 S.day\uff08\u88ab\u6c47\u603b\u65e5\uff09\uff0c\u5e76\u5728\u7ec8\u5c40\u8865\u6253\u6700\u540e\u4e00\u4e2a\u4ea4\u6613\u65e5\u7684 DAY \u884c
                    \u2461 put \u5907\u6ce8\u300c\u865a10\u300d\u662f\u786c\u7f16\u7801\u5b57\u7b26\u4e32\uff0c\u6539 PUT_OTM_STEPS \u540e\u65e5\u5fd7\u7167\u65e7\uff1b
                      \u73b0\u6309**\u5b9e\u9645\u8fbe\u6210\u6863\u4f4d**\u6253\u5370\uff08\u5939\u5230\u94fe\u6761\u7aef\u70b9\u65f6\u663e\u793a\u771f\u5b9e\u6863\u6570\uff09\uff0c
                      call \u4fa7\u300c\u6863%+d\u300d\u540c\u6539
                    \u2462 put \u7684\u300c\u9009\u6863\u5931\u8d25 / \u65e0\u62a5\u4ef7\u300d\u539f\u5148**\u9759\u9ed8 return**\uff08v1_1 \u5b9e\u6d4b 220 \u4e2a
                      S \u4fe1\u53f7\u53ea\u6210\u4ea4 73 \u624b\u3001147 \u7b14\u65e0\u4efb\u4f55\u539f\u56e0\u884c\uff09\uff1b\u73b0\u6240\u6709\u8df3\u8fc7\u8def\u5f84\u90fd\u843d
                      \u8ba1\u6570\u4e0e\uff08\u53bb\u91cd\uff09\u65e5\u5fd7\uff0cBT.SUM \u6309\u817f\u8f93\u51fa\u95ed\u5408\u5f0f
                      \u300c\u4fe1\u53f7 = \u5f00 + \u5404\u62e6\u622a\u300d\uff0c\u6b8b\u5dee\u6052\u4e3a 0\uff0c\u675c\u7edd\u9759\u9ed8
                    \u2463 \u65b0\u589e\u9009\u6863\u8bca\u65ad\u884c\uff08\u865a\u503c% / \u6863\u4f4d j/n / \u662f\u5426\u5939\u7d27\uff09\uff0ckey \u53bb\u91cd\u540e\u6bcf\u5929\u6bcf
                      \u5408\u7ea6\u6700\u591a\u4e00\u884c
20261204-0120  v1_4 A2 \u6279\uff1a\u53ea\u6539\u53ef\u89c2\u6d4b\u6027\uff08\u96f6\u51b3\u7b56\u5f71\u54cd\u3001\u96f6\u5165\u573a/\u51fa\u573a/\u4ed3\u4f4d\u53d8\u66f4\uff09\uff1a
                    \u2460 \u300c\u65e0\u62a5\u4ef7\u300d\u8def\u5f84\u539f\u5148\u53ea\u6253\u5408\u7ea6\u53f7\uff08BT.BUY \u65e0\u62a5\u4ef7 xxx -> \u8df3\u8fc7\uff09\uff0c
                      \u770b\u4e0d\u5230\u5f53\u65f6\u7684\u865a\u503c% / \u6863\u4f4d / DTE \u2014\u2014 \u8865\u4e00\u884c BT.PICK \u8bca\u65ad\uff0c
                      \u5185\u5bb9\u4e0e\u6210\u529f\u9009\u6863\u4e00\u81f4\u4f46 px=0 \u5e76\u6807 [\u65e0\u62a5\u4ef7]
                    \u2461 \u8be5\u8bca\u65ad\u7528\u72ec\u7acb\u53bb\u91cd key\uff08PKQ vs PK\uff09\uff1a\u540c\u5408\u7ea6\u5f53\u5929\u5148\u6210\u529f\u9009\u6863\u8fc7\uff0c
                      \u540e\u9762\u6ca1\u62a5\u4ef7\u90a3\u6b21\u4ecd\u4f1a\u6253\u51fa\u6765\uff0c\u4e0d\u88ab\u53bb\u91cd\u541e\u6389
"""

BUILD = '20261204-0120'
VERSION_LABEL = 'cp588000_v1_4'
STRAT_TAG = 'CP588'

# ====================== 0. \u8fd0\u884c\u5f00\u5173 ======================
BT_ONLY = 0            # 1 = \u53ea\u5728\u56de\u6d4b\u5f62\u6001\u8fd0\u884c\uff08\u5b9e\u76d8/\u6a21\u62df\u4fe1\u53f7\u5168\u90e8\u8df3\u8fc7\uff09
LIVE_CONFIRM = 0       # \u5b9e\u76d8\u7b2c\u4e8c\u9053\u9501\uff1a1 \u624d\u771f\u4e0b\u5355\uff1b0 = \u53ea\u8bb0\u610f\u56fe\uff08\u56de\u6d4b\u4e0d\u53d7\u5f71\u54cd\uff09
LOG_DIR = ''           # '' = \u81ea\u52a8\u6311\u53ef\u5199\u76ee\u5f55\uff08USERPROFILE/TEMP/TMP\qmt_export\uff09\uff1b\u56de\u6d4b\u65e5\u5fd7\u843d\u552f\u4e00\u6587\u4ef6\u540d
LOG_LEVEL = 1          # 2=\u5185\u5bb9\u53d8\u5316\u5c31\u6253 / 1=\u6bcf key \u6bcf\u5929 1 \u884c / 0=\u53ea\u8ba1\u6570
PASSORDER_QUICK = 2

# ====================== 1. \u7b56\u7565\u53c2\u6570\uff08\u5199\u6b7b\uff09 ======================
UNDL = '588000.SH'
SIGNAL_PERIOD = '1m'
PERIODS = (1, 2, 3, 5, 8)
LOTS_BY_PERIOD = {1: 1, 2: 2, 3: 3, 5: 5, 8: 8}

TD_SETUP_PERIOD = 9        # Setup \u9608\u503c\uff08DeMark \u6807\u51c6 9\uff09
TD_CMP_LEN = 4             # \u6bd4\u8f83\u957f\u5ea6\uff08close vs close[4]\uff09

EMA_N = 610                # 1 \u5206\u949f EMA \u5468\u671f
EMA_OFFSET_PCT = 0.5       # B \u4fe1\u53f7\u8981\u6c42 close <= EMA*(1-0.5%)
EMA_SEED_BARS = 3200       # \u9996\u6839 bar \u9884\u53d6\u6839\u6570\uff085*tau=5*611/2\u22481528\uff0c\u53d6 2 \u500d\u4f59\u91cf\uff09

CALL_TP_PCT = 35.0         # call \u6743\u5229\u91d1\u4e0a\u6da8 35% \u5356\u51fa\u5e73\u4ed3
PUT_TP_PCT = 0.0           # put \u6c38\u4e0d\u5e73\uff080=\u5173\u95ed\uff09\uff1b\u586b 600 \u5b9e\u9645\u4e0a\u4e5f\u4e0d\u4f1a\u89e6\u53d1
MIN_CALL_OTM = 1           # call \u6700\u5c0f\u6863\u4f4d\uff1a>=1 \u53ea\u4e70\u865a\u503c\uff1b0=\u5141\u8bb8 ATM\uff1b\u8d1f=\u5141\u8bb8\u5b9e\u503c
CALL_MAX_LOTS = 50         # call \u5408\u8ba1\u624b\u6570\u4e0a\u9650
PUT_MAX_LOTS = 100         # put \u5408\u8ba1\u624b\u6570\u4e0a\u9650
PUT_LOTS = 1               # \u6bcf\u4e2a S \u4fe1\u53f7\u5f00 put \u7684\u624b\u6570
PUT_OTM_STEPS = 10         # put \u6863\u4f4d\uff1a\u865a 10

TARGET_DTE = 90            # \u5b63\u5ea6\u671f\u6743\uff08\u4e09\u4e2a\u6708\u5230\u671f\uff09
MIN_ENTRY_DTE = 40
MAX_ENTRY_DTE = 140
QUARTER_MONTHS = (3, 6, 9, 12)

CASH_USE_PCT = 50.0        # \u53ef\u7528\u8d44\u91d1\u6700\u591a\u52a8\u7528\u6bd4\u4f8b\uff08\u63cf\u8ff0\uff1a50% \u81ea\u7531\u73b0\u91d1\uff09
FEE_OPEN = 0.00            # \u5143/\u5f20\uff08\u4e70\u65b9\u5f00\u4ed3\uff1b\u5356\u65b9\u5b9e\u6d4b\u53e3\u5f84 0.00\uff09
FEE_CLOSE = 1.70           # \u5143/\u5f20\uff08\u4e70\u65b9\u5e73\u4ed3\uff1b\u5b9e\u6d4b 1.70\uff09
SPREAD_TICK_YUAN = 1.0     # \u5143/\u5f20\uff0c\u5355\u8fb9\u8fd1\u4f3c\uff081 \u4e2a tick\uff09
UNIT = 10000               # \u6bcf\u5f20\u4efd\u6570\uff08A \u80a1 ETF \u671f\u6743 10000\uff1b\u771f\u5b9e\u503c\u4ece OptUnit \u8bfb\uff09

BT_START = 20260105        # \u56de\u6d4b\u53d6\u6570\u7a97\u53e3\u8d77\u70b9\uff08YYYYMMDD\uff09
BT_END = 20261127          # \u5fc5\u987b\u7b49\u4e8e\u672c\u5730 1m \u6570\u636e\u6700\u540e\u4e00\u5929\uff0c\u5426\u5219\u7ec8\u5c40\u6458\u8981\u4e0d\u89e6\u53d1
BT_EOD_HM = 1459           # \u65e5\u7ec8\u65f6\u523b\uff08HHMM\uff09

BARS_FETCH = 600           # \u6bcf\u6839 bar \u62c9\u53d6\u7684 1m \u6839\u6570\uff08\u8986\u76d6 2 \u4e2a\u4ea4\u6613\u65e5\u7684 8m \u6876\uff09
ORDER_MAX_FAIL = 3         # \u8fde\u7eed\u4e0b\u5355\u5931\u8d25\u4e0a\u9650\uff08\u8d85\u4e86\u672c\u8f6e\u505c\u624b\uff09

ACCOUNT_FALLBACK = ''
ACCOUNT_TYPE = 'STOCK_OPTION'


# ====================== 2. \u72b6\u6001 ======================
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

# \u8d26\u672c\uff1acode -> {'right','qty','avg','open_ymd','open_hm','mult','strike','exp','open_px','lots'}
S.led = {}
# \u5df2\u89e6\u53d1\u8fc7\u7684\u4fe1\u53f7\u952e (period, bucket_end_t)
S.fired = {}
S.call_cycle = 0
S.call_lots = 0
S.put_lots = 0
S.ema = None
S.month_cache = {}
S.chain_cache = {}
S.strike_cache = {}
S.spot_cache = {}

# \u7edf\u8ba1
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

# \u5206\u817f\u62e6\u622a\u53f0\u8d26\uff08\u552f\u4e00\u6765\u6e90\uff09\uff1a\u4fe1\u53f7 = \u5f00\u4ed3 + \u5404\u62e6\u622a\uff0c\u6b8b\u5dee\u5fc5\u987b\u4e3a 0
_LEG_NEW = lambda: {'sig': 0, 'open': 0, 'cap': 0, 'no_chain': 0,
                    'nopick': 0, 'px0': 0, 'cash': 0, 'fail': 0}
S.leg = {'C': _LEG_NEW(), 'P': _LEG_NEW()}

_BT = {'on': False, 'ymd': 0, 'hm': 0, 'closed': 0, 'eod_done': 0}
_PRN = {}
_PICK_LAST = {}


# ====================== 3. \u57fa\u7840\u5de5\u5177 ======================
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
    """\u6807\u7684\u6240\u5c5e\u5e02\u573a -> \u671f\u6743\u4ee3\u7801\u540e\u7f00\uff08SHO/SZO\uff09

    \u4e0d\u80fd\u7528\u4ee3\u7801\u9996\u4f4d\u731c\uff1a\u6df1/\u6caa\u671f\u6743\u7684\u8ba4\u8d2d\u3001\u8ba4\u6cbd\u7f16\u53f7\u6bb5\u4e0d\u540c\uff0c\u731c\u9519\u4f1a\u8ba9
    get_option_detail_data \u62ff\u4e0d\u5230\u5408\u7ea6 -> \u94fe\u4e3a\u7a7a -> \u6c38\u4e0d\u5f00\u4ed3\u3002
    """
    u = str(UNDL or '').upper()
    if u.endswith('.SZ') or u.endswith('.SZO'):
        return 'SZO'
    return 'SHO'


def _norm_code(code, exch=''):
    """\u671f\u6743\u4ee3\u7801\u8865\u9f50\u5e02\u573a\u540e\u7f00\uff1a10012448 -> 10012448.SHO\uff08\u6caa\uff09/ .SZO\uff08\u6df1\uff09"""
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
    """YYYYMMDDHHMM -> 'YYYY-MM-DD HH:MM'\uff080 \u663e\u793a\u4e3a '-'\uff09"""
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
    """\u5230\u671f\u65e5(YYYYMMDD) \u8ddd\u4eca\u65e5\u7684\u81ea\u7136\u65e5\u6570\uff1b\u89e3\u6790\u5931\u8d25\u8fd4\u56de -1"""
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


# ====================== 4. \u65e5\u5fd7 ======================
def _open_log():
    """\u56de\u6d4b\u65e5\u5fd7\u843d\u552f\u4e00\u6587\u4ef6\u540d\uff08QMT \u6c99\u7bb1\u53ea\u653e\u884c\u65b0\u5efa\uff0c\u8986\u76d6\u5df2\u5b58\u5728\u6587\u4ef6\u4f1a\u88ab\u62d2\uff09

    LOG_DIR \u975e\u7a7a -> \u4f18\u5148\u7528\u5b83\uff1b\u4e3a\u7a7a -> \u81ea\u52a8\u6311\u53ef\u5199\u76ee\u5f55
    \uff08USERPROFILE / TEMP / TMP \u4e0b\u7684 qmt_export\uff0c\u6700\u540e\u515c\u5e95 C:\\Windows\\Temp\\qmt_export\uff09
    \u6ce8\uff1a\u65e9\u671f\u7248\u672c LOG_DIR='' \u88ab\u5f53\u6210\u201c\u5173\u95ed\u843d\u76d8\u201d\uff0c\u5bfc\u81f4\u5168\u7a0b\u53ea\u6709\u7a97\u53e3\u8f93\u51fa\u3001\u627e\u4e0d\u5230\u6587\u4ef6\u3002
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
                    f.write('===== CP588000 \u590d\u523b\u56de\u6d4b\u65e5\u5fd7 %s BUILD=%s =====\n' % (_ymd_now(), BUILD))
                    f.flush()
                except BaseException as e:
                    bad.append('%s (write %s)' % (p, type(e).__name__))
                    continue
                S.logpath = p
                print('[%s][LOG] \u65e5\u5fd7\u843d\u76d8 -> %s' % (STRAT_TAG, p))
                for b in bad[:6]:
                    print('[%s][LOG]   \u8df3\u8fc7 %s' % (STRAT_TAG, b))
                return f
    print('[%s][LOG] \u6240\u6709\u5019\u9009\u76ee\u5f55\u90fd\u5199\u4e0d\u4e86 -> \u672c\u8f6e\u56de\u6d4b\u53ea\u6709\u7a97\u53e3\u8f93\u51fa' % STRAT_TAG)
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
            # \u5199\u76d8\u5931\u8d25\u4e0d\u80fd\u9759\u9ed8\uff1a\u7f6e\u7a7a\u5e76\u558a\u4e00\u6b21\uff0c\u4e4b\u540e\u53ea\u8d70\u7a97\u53e3
            S.logf = None
            try:
                print('[%s][LOG] \u5199\u76d8\u5931\u8d25(%s) -> \u4e4b\u540e\u53ea\u8f93\u51fa\u5230\u7a97\u53e3' % (
                    STRAT_TAG, type(e).__name__))
            except BaseException:
                pass


# ====================== 5. \u6570\u636e\u5c42 ======================
def _bars_multi(C, codes, period, count):
    """\u6279\u91cf\u53d6 K \u7ebf -> {code: [{'t','o','h','l','c','v'}]}\uff0c\u5347\u5e8f

    \u56de\u6d4b\u5fc5\u987b\u9650\u5b9a end_time\uff0c\u5426\u5219 QMT \u8fd4\u56de\u300c\u5230\u6700\u65b0\u4e3a\u6b62\u300d\u7684\u6700\u8fd1 count \u6839 = \u672a\u6765\u6570\u636e\u3002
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
    """\u6279\u91cf\u6700\u65b0\u4ef7\uff1a\u56de\u6d4b\u53d6\u8be5 bar \u6536\u76d8\uff1b\u5b9e\u76d8\u4f18\u5148 tick last"""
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
    """\u8be5\u6708 call/put \u5408\u7ea6 -> ({'C': [(code,detail)], 'P': [...]})

    \u8ba4\u6cbd/\u8ba4\u8d2d\u8bc6\u522b\u7528 P \u5217\u8868 vs C \u5217\u8868\u5dee\u96c6\u505a\u6821\u9a8c\uff1a\u4e24\u5217\u8868\u5b8c\u5168\u76f8\u540c\u8bf4\u660e\u5ba2\u6237\u7aef\u4e0d\u652f\u6301
    \u6309\u65b9\u5411\u8fc7\u6ee4 -> fail-closed \u8fd4\u56de\u7a7a\uff08\u5b81\u53ef\u4e0d\u5f00\u4ed3\uff0c\u7edd\u4e0d\u628a put \u5f53 call \u4e70\uff09\u3002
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
        _log('CHAIN', 'FAIL-CLOSED %s opttype \u8fc7\u6ee4\u65e0\u6548\uff08P==C \u5171 %d\uff09' % (month, len(sp)),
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
    """\u5b63\u5ea6\u671f\u6743\uff08\u4e09\u4e2a\u6708\u5230\u671f\uff09\uff1a\u5b63\u6708\u91cc DTE \u6700\u63a5\u8fd1 TARGET_DTE \u4e14\u843d\u5728\u7a97\u53e3\u5185\u7684\u6708\u4efd"""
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
    """\u8be5\u6708\u8be5\u65b9\u5411\u7684\u884c\u6743\u4ef7\u8868\uff1a[{'code','k','d'}]\uff0c\u6309 k \u5347\u5e8f"""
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
    """offset = \u76f8\u5bf9 ATM \u7684\u6863\u4f4d\u504f\u79fb\uff08\u6b63 = \u66f4\u9ad8\u884c\u6743\u4ef7\uff09\u3002\u8d85\u51fa\u94fe\u6761\u5219\u5939\u5230\u7aef\u70b9"""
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


# ====================== 6. \u8ba1\u7b97\u5c42 ======================
def _t14(bar):
    return str(bar.get('t') or '')[:14]


def _sess_off(hm):
    """\u4ea4\u6613\u65f6\u6bb5\u5185\u5206\u949f\u504f\u79fb\uff1a\u65e9\u76d8 1..120\u3001\u5348\u76d8 1..120\uff1b\u975e\u4ea4\u6613\u65f6\u6bb5\u8fd4\u56de (0,0)"""
    h, m = hm // 100, hm % 100
    mins = h * 60 + m
    if 9 * 60 + 30 < mins <= 11 * 60 + 30:
        return 1, mins - (9 * 60 + 30)
    if 13 * 60 < mins <= 15 * 60:
        return 2, mins - (13 * 60)
    return 0, 0


def _buckets(bars, k):
    """\u628a 1m bars \u5408\u6210 k \u5206\u949f\u6876\uff08\u4ea4\u6613\u65f6\u6bb5\u65f6\u949f\u5bf9\u9f50\uff0c\u6574\u6876\u624d\u7b97\u6536\u76d8\uff09

    \u8fd4\u56de [{'key','day','t','hm','c','off'}] \u5347\u5e8f\uff1b\u540c\u6876\u53ea\u4fdd\u7559\u6700\u540e\u4e00\u6839\u7684\u6536\u76d8\u3002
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
    """\u7b2c i \u6839\u7684 Setup \u8ba1\u6570\uff08= \u8fde\u7eed\u547d\u4e2d\u957f\u5ea6\uff0c\u6309\u4ea4\u6613\u65e5\u5207\u5206\uff09

    Setup \u8ba1\u6570\u5c31\u662f\u300c\u8fde\u7eed\u547d\u4e2d\u7684\u957f\u5ea6\u300d\uff1a\u6b63\u5411\u7d2f\u8ba1\u5230 9 \u4ee5\u540e\u7ee7\u7eed\u52a0\uff0c\u4e00\u65e6\u4e0d\u547d\u4e2d\u5f52\u96f6\u3002
    \u56e0\u6b64\u53ea\u9700\u4ece i \u5f80\u56de\u6570\u547d\u4e2d\uff0c\u4e0d\u5fc5\u7b97\u5b8c\u6574\u5e8f\u5217\uff08\u56de\u6d4b 3.5 \u4e07\u6839\u65f6\u7701 2 \u4e2a\u91cf\u7ea7\uff09\u3002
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
    """TD Setup \u8ba1\u6570\uff08\u6309\u4ea4\u6613\u65e5\u5207\u5206\uff0c\u9694\u591c\u4ece 0 \u91cd\u6570\uff09

    Buy : close < close[cmp_len] \u8fde\u7eed\u7d2f\u8ba1\uff1bSell: close > close[cmp_len]\u3002
    \u8ba1\u6570\u5355\u8c03\u7d2f\u52a0\u5230 9 \u4ee5\u4e0a\uff0c\u6761\u4ef6\u4e0d\u6ee1\u8db3\uff08\u542b\u76f8\u7b49\uff09\u5373\u5f52\u96f6\u3002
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
    """\u589e\u91cf EMA\uff08\u03b1 = 2/(n+1)\uff0cadjust=False \u8bed\u4e49\uff0c\u4e0e\u4e91\u7aef\u53e3\u5f84\u4e00\u81f4\uff09"""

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


# ====================== 7. \u8d26\u672c ======================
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
    # v1_2\uff1a\u5f00\u4ed3\u4fa7\u6469\u64e6\u5373\u523b\u5165\u8d26\uff08v1_1 \u53ea\u5728\u5e73\u4ed3\u65f6\u7d2f\u52a0\uff0c0 \u5e73\u4ed3\u8f6e\u6b21\u6210\u672c\u884c\u6052 0.0\uff09
    fo = FEE_OPEN * lots
    so = SPREAD_TICK_YUAN * lots
    S.st['fee'] += fo
    S.st['spread'] += so
    S.st['fee_open'] += fo
    S.st['spread_open'] += so


def _led_close(code, px, reason, fee_per_lot=None, spread=None, bucket='close'):
    """\u6309\u5f53\u524d\u4ef7\u5168\u90e8\u5e73\u6389\u8be5\u5408\u7ea6\u6301\u4ed3\uff0c\u8fd4\u56de\u5df2\u5b9e\u73b0\u76c8\u4e8f

    fee_per_lot=None \u7528 FEE_CLOSE\uff1b\u5230\u671f\u7ed3\u6e05\u4f20 0\uff08\u884c\u6743\u8d39\u5b9e\u6d4b 0.00\uff09
    bucket='close'|'expire' \u53ea\u5f71\u54cd\u6210\u672c\u5206\u9879\u7edf\u8ba1\uff0c\u4e0d\u6539\u76c8\u4e8f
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
    _log('EXIT', '%s %s x%d \u5747\u4ef7%.4f \u5e73@%.4f \u51c0%+.1f\u5143 | %s' % (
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


# ====================== 8. \u6267\u884c\u5c42 ======================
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
    """\u8be5\u5408\u7ea6\u7684\u5e73\u53f0\u6301\u4ed3\u624b\u6570\uff08\u4e0d\u5206\u65b9\u5411\uff0c\u4ec5\u7528\u4e8e\u6210\u4ea4\u590d\u6838/\u8bca\u65ad\uff09"""
    code = _norm_code(code)
    tot = 0
    for p in _tdetail(C, 'position'):
        c = _norm_code(_gv(p, 'm_strInstrumentID', ''), _gv(p, 'm_strExchangeID', ''))
        if c == code:
            tot += _i(_gv(p, 'm_nVolume', 0))
    return tot


def _avail(C):
    """\u53ef\u7528\u8d44\u91d1\uff1a\u4e0d\u540c\u5238\u5546\u8d44\u91d1\u5728\u4e0d\u540c\u8d26\u53f7\u7c7b\u578b\u4e0b\uff0c\u4e24\u79cd\u90fd\u8bd5\uff0c\u53d6\u8f83\u5927\u8005"""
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
        _log('ORDER', 'passorder \u4e0d\u5b58\u5728\uff08\u6a21\u578b\u7814\u7a76/\u6a21\u62df\u6a21\u5f0f\uff1f\uff09', key='NP', force=True)
        return None
    code = _norm_code(code)
    px = round(px, 4)
    r = _safe('ORDER', fn, op, 1101, S.acct, code, 11, px, int(qty),
              STRAT_TAG, _i(_g('PASSORDER_QUICK', PASSORDER_QUICK)), remark, C)
    if r is None and _BT['on']:
        r = _safe('ORDER', fn, op, 1101, S.acct, code, 11, px, int(qty), C)
    return r


def buy_open(C, code, lots, px, remark):
    """\u4e70\u5165\u5f00\u4ed3\uff08op=50\uff0c\u4e0a\u4ea4\u6240 ETF \u671f\u6743\uff09"""
    if lots <= 0 or px <= 0:
        return None
    if not _can_trade():
        _log('DRY', '\u672c\u5e94 \u4e70\u5f00 %s x%d @%.4f | %s' % (code, lots, px, remark), force=True)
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
    _log('BUY', '\u4e70\u5f00 %s x%d @%.4f [%s] | %s' % (
        code, lots, px, '\u6210\u4ea4' if ok else '\u672a\u89c1\u6301\u4ed3', remark), force=True)
    if not ok:
        return None
    return 'ok'


def sell_close(C, code, lots, px, remark):
    """\u5356\u51fa\u5e73\u4ed3\uff08op=51\uff09"""
    if lots <= 0:
        return None
    if not _can_trade():
        _log('DRY', '\u672c\u5e94 \u5356\u5e73 %s x%d @%.4f | %s' % (code, lots, px, remark), force=True)
        return None
    before = _pos_qty(C, code)
    _passorder(51, code, lots, px, remark, C)
    ok = True
    if _BT['on']:
        after = _pos_qty(C, code)
        ok = (before - after) >= int(lots)
    return 'ok' if ok else None


# ====================== 9. \u5f00\u4ed3\u5224\u5b9a ======================
def _ema_feed(C, bars):
    """\u589e\u91cf EMA\uff08\u6bcf\u6839 1m \u6536\u76d8\u53ea\u63a8\u8fdb\u4e00\u6b21\uff1b\u9996\u8c03\u7528\u7528\u5386\u53f2\u7a97\u53e3\u64ad\u79cd\uff09"""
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
            _log('EMA', 'EMA%d \u64ad\u79cd %d \u6839\uff08\u6536\u655b\u5efa\u8bae %d \u6839\uff09%s' % (
                n, got, need, '' if got >= need else ' \u203b\u9884\u70ed\u4e0d\u8db3\uff0c\u524d\u51e0\u65e5\u8bfb\u6570\u4f1a\u504f'),
                force=True)
    if S.ema is not None:
        for b in bars:
            t = _t14(b)
            if S.ema.t and t <= S.ema.t:
                continue
            S.ema.update(t, _f(b['c']))
    return S.ema.v if S.ema is not None else None


def _ema_now(C, live_shift=0):
    """\u5f53\u524d EMA \u503c\uff08\u5df2\u7531 _ema_feed \u6bcf\u6839\u63a8\u8fdb\uff0c\u8fd9\u91cc\u53ea\u8bfb\uff09"""
    return S.ema.v if S.ema is not None else None


def _signals(C):
    """\u8fd4\u56de {'sigs': [(period, kind, bucket_end_t)], 'close': \u6700\u540e\u4e00\u6839\u5df2\u6536\u76d8 1m, 'ema': EMA}

    \u53ea\u8ba4\u300c\u672c\u6876\u662f\u5f53\u524d bar \u6700\u540e\u4e00\u6839\u300d\u7684\u6876\uff08\u6574\u6876\u6536\u76d8\u8bed\u4e49\uff09\uff1a\u6876\u7ed3\u675f\u5224\u636e =
    \u65f6\u6bb5\u5185\u504f\u79fb % k == 0\uff08\u65e9\u5348\u76d8\u5404 120 \u5206\u949f\uff0c2/3/5/8 \u90fd\u80fd\u6574\u9664\uff0c\u65e0\u6b8b\u6876\uff09\u3002
    \u672a\u6536\u76d8\u7684\u6876\u4e0d\u63d0\u524d\u7b97\uff08partial bar \u4f1a\u628a 8m \u4fe1\u53f7\u63d0\u524d/\u6f0f\u62a5\uff0c\u4e0e\u4e91\u7aef\u53e3\u5f84\u4e00\u81f4\uff09\u3002
    """
    res = {'sigs': [], 'close': 0.0, 'ema': None}
    bars = _bars(C, UNDL, '1m', _i(_g('BARS_FETCH', BARS_FETCH)))
    if len(bars) < 60:
        return res
    if not _BT['on']:
        bars = bars[:-1]          # \u5b9e\u76d8\uff1a\u6700\u540e\u4e00\u6839\u8fdb\u884c\u4e2d\uff0c\u4e22\u6389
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
        # \u672c\u6876\u672a\u6536\u76d8\u5c31\u6574\u6863\u8df3\u8fc7\uff08\u7701\u6389 7/8 \u7684\u65e0\u6548\u641c\u6876\uff09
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
    """B \u4fe1\u53f7\u8fc7\u6ee4\uff1aclose <= EMA*(1-offset%)\uff08EMA \u7f3a\u5931 fail-open\uff0c\u4f46\u8ba1\u6570\uff09"""
    if ema is None or ema <= 0:
        return True
    off = _f(_g('EMA_OFFSET_PCT', EMA_OFFSET_PCT))
    return close <= ema * (1.0 - off / 100.0)


_CALL_CYCLE_ALL = (3, 2, 1, 0, -1, -2, -3, 3, 2, 1)
# \u6309 MIN_CALL_OTM \u8fc7\u6ee4\uff1aoffset >= MIN_CALL_OTM \u624d\u4fdd\u7559\uff08\u865a\u503c\u6863 offset \u4e3a\u6b63\uff09
CALL_CYCLE = tuple(o for o in _CALL_CYCLE_ALL if o >= _i(_g('MIN_CALL_OTM', MIN_CALL_OTM)))
if not CALL_CYCLE:            # \u515c\u5e95\uff1a\u8fc7\u6ee4\u7a7a\u4e86\u5c31\u9000\u56de\u6700\u5c0f\u865a\u503c\u6863\uff0c\u907f\u514d\u9664\u96f6
    CALL_CYCLE = (_i(_g('MIN_CALL_OTM', MIN_CALL_OTM)),)


def _open_call(C, period, spot):
    """\u6309\u8f6e\u8f6c\u6863\u4f4d\u4e70 call\uff1b\u624b\u6570 = LOTS_BY_PERIOD[period]"""
    lg = S.leg['C']
    lg['sig'] += 1
    lots = _i(LOTS_BY_PERIOD.get(period, 1))
    if S.call_lots + lots > _i(_g('CALL_MAX_LOTS', CALL_MAX_LOTS)):
        S.st['cap_block'] += 1
        lg['cap'] += 1
        _log('CAP', 'call \u4e0a\u9650\u62e6\u622a\uff1a\u73b0\u6709 %d + \u672c\u6b21 %d > %d' % (
            S.call_lots, lots, CALL_MAX_LOTS), key='CC', force=False)
        return 0
    month, dte = _pick_month(C)
    if not month:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', '\u65e0\u53ef\u7528\u5b63\u5ea6\u5408\u7ea6\uff08\u5b63\u6708/DTE \u7a97\u53e3\u5185\u65e0\u94fe\uff09', key='NM' + str(_ymd_now()), force=True)
        return 0
    rows = _strikes(C, month, 'C')
    if not rows:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', 'call \u5408\u7ea6\u6e05\u5355\u4e3a\u7a7a inst=%s' % month, key='NE' + str(_ymd_now()), force=False)
        return 0
    off = CALL_CYCLE[S.call_cycle % len(CALL_CYCLE)]
    pick = _pick_strike(rows, spot, off)
    if pick is None:
        S.st['skip_nopick'] += 1
        lg['nopick'] += 1
        _log('PICK', 'C B%d \u9009\u6863\u5931\u8d25\uff08ATM \u5b9a\u4f4d\u4e0d\u5230\uff0cn=%d\uff09' % (period, len(rows)),
             key='NP' + str(month), force=False)
        return 0
    px = _price_of(C, pick['code'])
    if px <= 0:
        S.st['skip_px0'] += 1
        lg['px0'] += 1
        _pick_log('C', period, pick, spot, dte, 0.0, note='\u65e0\u62a5\u4ef7')
        _log('BUY', '\u65e0\u62a5\u4ef7 %s -> \u8df3\u8fc7' % pick['code'], key='NQ' + pick['code'], force=False)
        return 0
    _pick_log('C', period, pick, spot, dte, px)
    cost = px * _mult_of(pick['d']) * lots
    avail = _avail(C)
    if avail <= 0 and not S.avail_warned:
        S.avail_warned = 1
        _log('CASH', '\u53ef\u7528\u8d44\u91d1\u67e5\u8be2\u4e3a 0 -> \u672c\u6b21\u4e0d\u62e6\uff08\u8d44\u91d1\u95e8 fail-open\uff09\uff0c\u8bf7\u786e\u8ba4\u8d26\u53f7/\u7c7b\u578b', force=True)
    if avail > 0 and cost > avail * _f(_g('CASH_USE_PCT', CASH_USE_PCT)) / 100.0:
        S.st['cash_block'] += 1
        lg['cash'] += 1
        _log('CASH', '\u8d44\u91d1\u4e0d\u8db3 %s x%d \u9700%.0f \u53ef\u7528%.0f' % (
            pick['code'], lots, cost, avail), key='CS', force=True)
        return 0
    tag = 'B%d \u6863%+d K=%.3f DTE=%d' % (period, _PICK_LAST.get('got', off), pick['k'], dte)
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
        _log('CAP', 'put \u4e0a\u9650\u62e6\u622a\uff1a\u73b0\u6709 %d + \u672c\u6b21 %d > %d' % (
            S.put_lots, lots, PUT_MAX_LOTS), key='PC', force=False)
        return 0
    month, dte = _pick_month(C)
    if not month:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', '\u65e0\u53ef\u7528\u5b63\u5ea6\u5408\u7ea6\uff08\u5b63\u6708/DTE \u7a97\u53e3\u5185\u65e0\u94fe\uff09', key='NM' + str(_ymd_now()), force=True)
        return 0
    rows = _strikes(C, month, 'P')
    if not rows:
        S.st['no_chain'] += 1
        lg['no_chain'] += 1
        _log('CHAIN', 'put \u5408\u7ea6\u6e05\u5355\u4e3a\u7a7a inst=%s' % month, key='NE' + str(_ymd_now()), force=False)
        return 0
    pick = _pick_strike(rows, spot, -steps)
    if pick is None:
        S.st['skip_nopick'] += 1
        lg['nopick'] += 1
        _log('PICK', 'P S%d \u9009\u6863\u5931\u8d25\uff08ATM \u5b9a\u4f4d\u4e0d\u5230\uff0cn=%d\uff09' % (period, len(rows)),
             key='NP' + str(month), force=False)
        return 0
    px = _price_of(C, pick['code'])
    if px <= 0:
        S.st['skip_px0'] += 1
        lg['px0'] += 1
        _pick_log('P', period, pick, spot, dte, 0.0, note='\u65e0\u62a5\u4ef7')
        _log('BUY', '\u65e0\u62a5\u4ef7 %s -> \u8df3\u8fc7\uff08put \u817f\uff09' % pick['code'], key='NQ' + pick['code'], force=False)
        return 0
    _pick_log('P', period, pick, spot, dte, px)
    cost = px * _mult_of(pick['d']) * lots
    avail = _avail(C)
    if avail > 0 and cost > avail * _f(_g('CASH_USE_PCT', CASH_USE_PCT)) / 100.0:
        S.st['cash_block'] += 1
        lg['cash'] += 1
        _log('CASH', '\u8d44\u91d1\u4e0d\u8db3 %s x%d \u9700%.0f \u53ef\u7528%.0f' % (
            pick['code'], lots, cost, avail), key='CS', force=True)
        return 0
    tag = 'S%d \u865a%d K=%.3f DTE=%d' % (period, steps - _PICK_LAST.get('got', -steps), pick['k'], dte)
    r = buy_open(C, pick['code'], lots, px, tag)
    if r:
        _led_open(C, pick['code'], 'P', lots, px, pick['d'])
        S.entries_today += 1
        lg['open'] += 1
        return lots
    lg['fail'] += 1
    return 0


def _pick_log(right, period, pick, spot, dte, px, note=''):
    """\u9009\u6863\u8bca\u65ad\uff08\u53bb\u91cd\u540e\u6bcf\u5408\u7ea6\u6bcf\u5929 1 \u884c\uff09\uff1a\u865a\u503c\u5e45\u5ea6 + \u6863\u4f4d\u662f\u5426\u88ab\u5939\u7d27

    note \u975e\u7a7a = \u8be5\u6863\u4f4d**\u672a\u6210\u4ea4**\uff08\u5982\u65e0\u62a5\u4ef7\uff09\uff0c\u7528\u72ec\u7acb\u53bb\u91cd key\uff08PKQ\uff09\uff0c
    \u907f\u514d\u540c\u5408\u7ea6\u5f53\u5929\u5148\u6210\u529f\u9009\u6863\u540e\u628a\u5931\u8d25\u8bca\u65ad\u884c\u541e\u6389\u3002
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
        mark = ' [\u5939\u5230\u94fe\u6761%s\uff1a\u8bf7\u6c42\u6863\u4f4d %+d\uff0c\u5b9e\u9645 %+d]' % ('\u5e95' if clamp < 0 else '\u9876', want, got)
    tail = (' [%s]' % note) if note else ''
    _log('PICK', '%s %s%d K=%.3f \u865a\u503c%+.1f%% \u6863\u4f4d %d/%d(n=%d) DTE=%d px=%.4f%s%s' % (
        right, 'B' if right == 'C' else 'S', period, pick['k'], pct,
        i + got, i, n, dte, px, mark, tail),
        key=('PKQ' if note else 'PK') + str(pick['code']), force=False)


def _price_of(C, code):
    m = _last_px_map(C, [code])
    return _f(m.get(_norm_code(code), 0.0))


# ====================== 10. \u51fa\u573a ======================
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
        # 1) \u5230\u671f\u7ed3\u6e05\uff08QMT \u56de\u6d4b\u65e0\u5230\u671f\u7ed3\u7b97\uff0c\u81ea\u5efa\u8d26\u672c\u6309\u6700\u540e\u4ef7/\u5185\u5728\u4ef7\u503c\u7ed3\u6e05\uff09
        if dte is not None and dte <= 0:
            settle = px
            how = '\u6700\u540e\u6210\u4ea4\u4ef7'
            if settle <= 0:
                spot = _spot(C)
                if rec['right'] == 'C':
                    settle = max(0.0, spot - rec['strike'])
                else:
                    settle = max(0.0, rec['strike'] - spot)
                how = '\u5185\u5728\u4ef7\u503c'
            if settle > 0.0001:
                sell_close(C, code, rec['qty'], settle, '\u5230\u671f\u7ed3\u6e05')
            _led_close(code, settle, '\u5230\u671f(%s %.4f, DTE=%d)' % (how, settle, dte),
                       fee_per_lot=0.0, spread=0.0, bucket='expire')
            S.st['expire'] += 1
            if settle <= 0.0001:
                S.st['expire_zero'] += 1
            continue
        # 2) \u6b62\u76c8\uff08call 35%\uff1bput \u9ed8\u8ba4\u5173\uff09
        if px <= 0:
            continue
        tp = _f(_g('CALL_TP_PCT', CALL_TP_PCT)) if rec['right'] == 'C' else _f(_g('PUT_TP_PCT', PUT_TP_PCT))
        if tp > 0 and rec['avg'] > 0:
            gain = (px - rec['avg']) / rec['avg'] * 100.0
            if gain >= tp:
                sell_close(C, code, rec['qty'], px, '\u6b62\u76c8%+.1f%%' % gain)
                _led_close(code, px, '%s \u6b62\u76c8 %+.1f%% (%.4f->%.4f)' % (
                    rec['right'], gain, rec['avg'], px))
                if rec['right'] == 'C':
                    S.st['call_tp'] += 1


# ====================== 11. \u62a5\u8868 ======================
def _book_text(C):
    un = _unrealized(C)
    return 'call=%d\u624b put=%d\u624b \u5df2\u5b9e\u73b0%+.1f \u6d6e\u52a8%+.1f \u5408\u8ba1%+.1f' % (
        S.call_lots, S.put_lots, S.st['realized'], un, S.st['realized'] + un)


def _day_summary(C, ymd):
    """ymd = \u88ab\u6c47\u603b\u7684\u4ea4\u6613\u65e5\uff08\u65e5\u5207\u65f6\u4f20\u5165 S.day \u800c\u975e\u5f53\u524d ymd\uff0cv1_3 \u4fee\u6807\u7b7e\u9519\u4e00\u5929\uff09"""
    S.day_reported = ymd
    _log('DAY', '\u65e5\u7ec8 %08d | %s | \u4eca\u65e5\u5f00\u4ed3 %d \u6b21' % (
        int(ymd), _book_text(C), S.entries_today), force=True)


def _final_summary(C):
    st = S.st
    total = st['realized'] + _unrealized(C)
    wr = ''
    closed = st['call_tp'] + st['expire']
    if closed > 0:
        wr = ' \u5e73\u4ed3\u7b14\u6570=%d' % closed
    _log('SUM', '=' * 64, force=True)
    _log('SUM', '\u56de\u6d4b\u5b8c\u6210 build=%s bars=%d\uff08\u8bc4\u4f30\u533a\u95f4 %s ~ %s\uff0c\u4ea4\u6613\u65e5 %d\uff09' % (
        BUILD, st['bars'], _bar_str(st['first_bar']), _bar_str(st['last_bar']),
        st['days'] + 1), force=True)
    _log('SUM', '\u53d6\u6570\u7a97\u53e3 %08d~%08d\uff08BT_START/BT_END\uff0c\u4ec5\u51b3\u5b9a\u53d6\u6570\uff0c\u4e0d\u4ee3\u8868\u5b9e\u9645\u8bc4\u4f30\u533a\u95f4\uff09' % (
        BT_START, BT_END), force=True)
    _log('SUM', '\u4fe1\u53f7\uff1aB=%d\uff08\u88ab EMA610 \u62e6 %d\uff09 S=%d' % (
        st['b_sig'], st['b_blocked_ema'], st['s_sig']), force=True)
    _log('SUM', '  \u5165\u573a\u5c1d\u8bd5\uff1aCall %d / Put %d\uff08B \u51cf\u53bb EMA \u62e6\u540e\u7684\u5b9e\u9645\u5c1d\u8bd5\u6570\uff09' % (
        S.leg['C']['sig'], S.leg['P']['sig']), force=True)
    for _right, _name in (('C', 'Call'), ('P', 'Put ')):
        _lg = S.leg[_right]
        _blk = (_lg['cap'] + _lg['no_chain'] + _lg['nopick'] + _lg['px0'] +
                _lg['cash'] + _lg['fail'])
        _res = _lg['sig'] - _lg['open'] - _blk
        _log('SUM', '  \u62e6\u622a %s\uff1a\u4e0a\u9650 %d / \u65e0\u94fe %d / \u65e0\u6863\u4f4d %d / \u65e0\u62a5\u4ef7 %d / \u8d44\u91d1 %d / \u4e0b\u5355\u5931\u8d25 %d \u2192 \u6b8b\u5dee %d' % (
            _name, _lg['cap'], _lg['no_chain'], _lg['nopick'], _lg['px0'],
            _lg['cash'], _lg['fail'], _res), force=True)
    _log('SUM', 'Call\uff1a\u5f00 %d \u6b21 / %d \u624b\uff0c\u6b62\u76c8 %d \u6b21\uff0c\u671f\u672b\u6301\u4ed3 %d \u624b\uff0c\u5cf0\u503c %d \u624b' % (
        st['call_open'], st['call_lots'], st['call_tp'], S.call_lots, st['max_call_lots']),
         force=True)
    _log('SUM', 'Put \uff1a\u5f00 %d \u6b21 / %d \u624b\uff0c\u671f\u672b\u6301\u4ed3 %d \u624b\uff0c\u5cf0\u503c %d \u624b' % (
        st['put_open'], st['put_lots'], S.put_lots, st['max_put_lots']), force=True)
    _log('SUM', '\u5230\u671f\u7ed3\u6e05 %d \u7b14\uff08\u5176\u4e2d\u5f52\u96f6 %d \u7b14\uff09%s' % (
        st['expire'], st['expire_zero'], wr), force=True)
    _log('SUM', '\u5df2\u5b9e\u73b0 %+.1f \u5143 | \u6d6e\u52a8 %+.1f \u5143 | \u5408\u8ba1 %+.1f \u5143' % (
        st['realized'], _unrealized(C), total), force=True)
    _fric = st['fee'] + st['spread']
    _log('SUM', '\u6210\u672c\uff1a\u6743\u5229\u91d1\u652f\u51fa %.1f \u5143 | \u624b\u7eed\u8d39 %.1f | \u4ef7\u5dee %.1f | \u6469\u64e6\u5408\u8ba1 %.1f \u5143\uff08\u5360\u6743\u5229\u91d1 %.2f%%\uff09' % (
        st['premium_paid'], st['fee'], st['spread'], _fric,
        (_fric * 100.0 / st['premium_paid']) if st['premium_paid'] else 0.0), force=True)
    _log('SUM', '  \u624b\u7eed\u8d39 = \u5f00\u4ed3 %.1f\uff08%.2f/\u5f20\u00d7%d\u624b\uff09+ \u5e73\u4ed3 %.1f\uff08%.2f/\u5f20\u00d7%d\u624b\uff09+ \u5230\u671f %.1f\uff080.00/\u5f20\u00d7%d\u624b\uff09' % (
        st['fee_open'], FEE_OPEN, st['call_lots'] + st['put_lots'],
        st['fee_close'], FEE_CLOSE, st['lots_close'],
        st['fee_expire'], st['lots_expire']), force=True)
    _log('SUM', '  \u4ef7\u5dee   = \u5f00\u4ed3 %.1f\uff08%.2f/\u5f20\u00d7%d\u624b\uff09+ \u5e73\u4ed3 %.1f\uff08%.2f/\u5f20\u00d7%d\u624b\uff09\uff3b\u56de\u6d4b\u65e0\u76d8\u53e3\uff0c\u6309 1 tick \u8fd1\u4f3c\uff3d' % (
        st['spread_open'], SPREAD_TICK_YUAN, st['call_lots'] + st['put_lots'],
        st['spread_close'], SPREAD_TICK_YUAN, st['lots_close']), force=True)
    _log('SUM', '  \u53e3\u5f84\uff1a\u4e70\u5f00 %.2f/\u5f20 \u4e3a\u63a8\u5b9a\uff08\u5356\u65b9\u5b9e\u6d4b\u300c\u5356\u5f00 0.00 / \u4e70\u5e73 1.70\u300d\uff0c\u4e70\u65b9\u5f00\u672a\u5355\u72ec\u5b9e\u6d4b\uff09\uff1b\u4fdd\u5b88\u6863\uff08\u4e70\u5f00\u4e5f\u6536 %.2f\uff09\u5219\u624b\u7eed\u8d39 %.1f\u3001\u6469\u64e6\u5408\u8ba1 %.1f \u5143' % (
        FEE_OPEN, 1.70, st['fee'] + 1.70 * (st['call_lots'] + st['put_lots']),
        _fric + 1.70 * (st['call_lots'] + st['put_lots'])), force=True)
    if S.logpath:
        _log('SUM', '\u65e5\u5fd7\u6587\u4ef6 -> %s' % S.logpath, force=True)
    else:
        _log('SUM', '\u65e5\u5fd7\u672a\u843d\u76d8\uff1a\u672c\u8f6e\u53ea\u6709\u7a97\u53e3\u8f93\u51fa', force=True)
    _log('SUM', '=' * 64, force=True)


# ====================== 12. \u751f\u547d\u5468\u671f ======================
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
        _log('INIT', 'BT_ONLY=1\uff1a\u975e\u56de\u6d4b\u5f62\u6001 -> handlebar \u5168\u90e8\u8df3\u8fc7\u3002'
                     '\u8bf7\u628a\u6587\u4ef6\u9876\u90e8 BT_ONLY \u6539\u6210 0\uff0c\u6216\u5728\u300c\u6a21\u578b\u7814\u7a76\u300d\u4e0b\u65b0\u5efa\u7b56\u7565', force=True)
    _log('INIT', 'UNDL=%s \u5468\u671f=%s \u591a\u5468\u671f=%s | Setup=%d | EMA%d \u8fc7\u6ee4 %.2f%% | '
                 'Call\u6b62\u76c8 %.0f%% Put\u6b62\u76c8 %.0f%% | \u4e0a\u9650 C%d/P%d | \u5b63\u5ea6 DTE\u2248%d' % (
        UNDL, SIGNAL_PERIOD, str(PERIODS), TD_SETUP_PERIOD, EMA_N, EMA_OFFSET_PCT,
        CALL_TP_PCT, PUT_TP_PCT, CALL_MAX_LOTS, PUT_MAX_LOTS, TARGET_DTE), force=True)
    _log('INIT', 'Call\u6863\u4f4d=%s | MIN_CALL_OTM=%d\uff08%s\uff09' % (
        str(CALL_CYCLE), _i(_g('MIN_CALL_OTM', MIN_CALL_OTM)),
        '\u53ea\u4e70\u865a\u503c' if _i(_g('MIN_CALL_OTM', MIN_CALL_OTM)) >= 1 else '\u542b ATM/\u5b9e\u503c'),
        force=True)


def _check_period(C):
    """\u4e3b\u56fe\u5468\u671f\u5fc5\u987b\u662f 1 \u5206\u949f\uff08\u591a\u5468\u671f\u7531 1m \u5408\u6210\uff09"""
    p = str(_gv(C, 'period', '') or '').lower()
    if p and p != '1m' and not S.period_warned:
        S.period_warned = 1
        _log('INIT', '\u26a0 \u4e3b\u56fe\u5468\u671f=%r \u975e 1m\uff1a\u672c\u7b56\u7565\u6309 1 \u5206\u949f bar \u5408\u6210\u591a\u5468\u671f\uff0c'
                     '\u8bf7\u628a\u4e3b\u56fe\u5207\u5230 1 \u5206\u949f' % (p,), force=True)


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
            # BT_START \u4e4b\u524d\u53ea\u63a8\u8fdb\u72b6\u6001\uff08EMA/\u4fe1\u53f7\u53bb\u91cd\uff09\uff0c\u4e0d\u4ea4\u6613\uff1a\u8ba9 EMA610 \u6709\u9884\u70ed
            try:
                _signals(C)
            except BaseException:
                pass
            return
        S.st['bars'] += 1
        # v1_2\uff1a\u8bb0\u5f55\u5b9e\u9645\u8bc4\u4f30\u7684\u9996\u672b bar\uff08\u7ec8\u5c40\u533a\u95f4\u6807\u7b7e\u7528\u5b83\uff0c\u4e0d\u518d\u6253 BT_START/BT_END \u5e38\u91cf\uff09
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
        # \u5b9e\u76d8\u6309\u5206\u949f\u53bb\u91cd\uff1a\u540c\u4e00\u5206\u949f\u5185 handlebar \u4f1a\u88ab\u591a\u6b21\u8c03\u7528
        lk = '%08d%04d' % (_ymd_now(), _hhmm_now())
        if lk == S.live_key:
            return
        S.live_key = lk

    # \u65e5\u5207
    d = _ymd_now()
    if S.day == 0:
        S.day = d
    elif d != S.day:
        _day_summary(C, S.day)
        S.day = d
        S.entries_today = 0
        S.st['days'] += 1
        # \u4fe1\u53f7\u53bb\u91cd\u952e\u53ea\u4fdd\u7559\u5f53\u5929\uff08\u5426\u5219\u957f\u56de\u6d4b\u4f1a\u65e0\u9650\u589e\u957f\uff09
        if len(S.fired) > 4000:
            keep = {}
            for kk in S.fired:
                if len(kk) >= 3 and str(kk[2])[:8] >= str(d):
                    keep[kk] = 1
            S.fired = keep

    # \u51fa\u573a\uff08\u5148\u5e73\u540e\u5f00\uff09
    try:
        _do_exits(C)
    except BaseException as e:
        _log('ERR', '\u51fa\u573a\u5f02\u5e38 %s: %s' % (type(e).__name__, str(e)[:120]), force=True)

    if _i(_g('ORDER_MAX_FAIL', ORDER_MAX_FAIL)) > 0 and \
            S.fail_streak >= _i(_g('ORDER_MAX_FAIL', ORDER_MAX_FAIL)):
        _log('ERR', '\u8fde\u7eed\u4e0b\u5355\u5931\u8d25 %d \u6b21\uff0c\u672c bar \u505c\u6b62\u5f00\u4ed3' % S.fail_streak, force=True)
    else:
        # \u4fe1\u53f7
        try:
            sig = _signals(C)
        except BaseException as e:
            _log('ERR', '\u4fe1\u53f7\u5f02\u5e38 %s: %s' % (type(e).__name__, str(e)[:120]), force=True)
            sig = {'sigs': [], 'close': 0.0, 'ema': None}
        if sig['sigs']:
            spot = _spot(C)
            if spot > 0:
                for period, kind, bt in sig['sigs']:
                    if kind == 'B':
                        S.st['b_sig'] += 1
                        if not _ema_pass(sig['close'], sig['ema']):
                            S.st['b_blocked_ema'] += 1
                            _log('FILTER', 'B%d \u88ab EMA%d \u62e6\uff1aclose=%.4f > EMA=%.4f*(1-%.2f%%)' % (
                                period, EMA_N, sig['close'], _f(sig['ema']),
                                _f(EMA_OFFSET_PCT)), key='EF' + str(period), force=False)
                            continue
                        _open_call(C, period, spot)
                    else:
                        S.st['s_sig'] += 1
                        _open_put(C, period, spot)

    # \u7ec8\u5c40\uff08\u56de\u6d4b\uff09\uff1a\u6700\u540e\u4e00\u6839 bar \u6216\u8d70\u5230 BT_END -> \u6536\u5c3e\u6458\u8981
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
