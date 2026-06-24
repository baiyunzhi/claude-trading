# Claude 系统交易

职业级国内期货回测系统，在原 trading_system_v2 基础上落地7条职业交易员改善意见。

## 7条改善说明

| # | 改善项 | 实现位置 |
|---|--------|----------|
| 1 | 成交量+实体双重突破确认 | `strategy/claude_strategy.py` |
| 2 | 结构止损（前摆动点外侧） | `strategy/claude_strategy.py` + `execution/position_manager.py` |
| 3 | 分批止盈（2R平50%，剩余跑趋势） | `execution/position_manager.py` |
| 4 | ADX>22 + 布林带宽度>0.05 双重市场环境过滤 | `strategy/claude_strategy.py` |
| 5 | 板块风险限制（同板块同向≤2仓，板块风险≤3%） | `engine/replay_engine.py` |
| 6 | 分级滑点（开仓0.5tick，止损出场2tick） | `execution/position_manager.py` |
| 7 | 时间止损（30根K线内浮盈<0.3R强制平仓） | `execution/position_manager.py` |

## 快速开始

```bash
pip install pandas numpy
python -m backtest.run_backtest   # 跑回测，输出到 data/reports/
python -m dashboard.build_dashboard  # 生成 docs/index.html
```

## 回测结果（v1.0）

- 总交易：61笔
- 净利润：¥10,500
- 胜率：41%
- 盈亏比：1.20
- 最大回撤：6.3%

## 在线仪表盘

GitHub Pages 地址：**https://baiyunzhi.github.io/claude-trading/**

功能：
- 左侧品种列表，点击切换
- K线支持滚轮缩放、拖拽平移
- 周期切换：日/周/月
- 日期范围筛选
- 交易信号标记（入场蓝圆圈B/紫圆圈S，出场彩色✕）
- 盈利连线绿色虚线，亏损红色虚线
- 下方权益曲线（含回撤填充）
