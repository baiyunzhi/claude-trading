"""
回测主入口 — claude系统交易
运行: python -m backtest.run_backtest
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd

from engine.data_validator import DataValidator
from engine.event_recorder import EventRecorder
from engine.indicators import add_atr, add_basic_features
from engine.replay_engine import ReplayEngine
from strategy.claude_strategy import ClaudeStrategy
from analysis.stats_engine import StatsEngine


def load_settings() -> dict:
    path = ROOT / "config" / "settings.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_") and not k.startswith("改善")}


def run():
    settings = load_settings()
    data_path = ROOT / settings["data_path"]
    print(f"[回测] 加载数据: {data_path}")
    df = pd.read_csv(data_path)

    validator = DataValidator()
    df = validator.validate(df)
    df = add_atr(df, period=settings.get("atr_period", 14))
    df = add_basic_features(df)

    out_dir = ROOT / "data" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    recorder = EventRecorder(str(out_dir))
    strategy = ClaudeStrategy(settings)
    engine = ReplayEngine(strategy, recorder, settings)

    print("[回测] 开始运行...")
    trades, equity_curve = engine.run(df)

    stats = StatsEngine(trades, equity_curve, settings["initial_equity"])
    summary = stats.summary()

    print("\n" + "=" * 50)
    print("  claude系统交易 — 回测结果")
    print("=" * 50)
    print(f"  总交易次数:   {summary.get('total_trades', 0)}")
    print(f"  净利润:       ¥{summary.get('net_profit', 0):,.2f}")
    print(f"  胜率:         {summary.get('win_rate', 0):.1%}")
    print(f"  盈亏比:       {summary.get('profit_factor', 0):.2f}")
    print(f"  最大回撤:     ¥{summary.get('max_drawdown', 0):,.2f}  ({summary.get('max_drawdown_pct', 0):.1%})")
    print(f"  单笔期望值:   ¥{summary.get('expectancy', 0):,.2f}")
    print(f"  最终权益:     ¥{summary.get('final_equity', 0):,.2f}")
    print("=" * 50)

    trades_path = out_dir / "trades.csv"
    pd.DataFrame(trades).to_csv(trades_path, index=False, encoding="utf-8-sig")
    equity_path = out_dir / "equity_curve.csv"
    pd.DataFrame(equity_curve).to_csv(equity_path, index=False, encoding="utf-8-sig")
    print(f"\n[输出] {trades_path}")
    print(f"[输出] {equity_path}")

    return trades, equity_curve, summary


if __name__ == "__main__":
    run()
