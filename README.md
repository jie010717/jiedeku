# X7自动交易系统

这是一个可扩展的自动交易策略系统骨架，核心是多因子打分选币框架，满足以下约束：

1. 全局参数：统一参数，不做"一币一策"
2. 权重扰动测试：Sensitivity Test
3. 动态阈值：滚动分位数阈值替代硬编码
4. 幸存者偏差清扫：按历史时点可交易币池回测
5. 相关性与仓位上限压力测试
6. 回测包含斐波那契回撤分析

## 快速开始

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python scripts/prepare_data.py
python scripts/build_universe.py
python scripts/data_quality.py
python main.py
```

实时扫盘（示例，单轮）：

```bash
python main.py --mode realtime --loops 1
```

小时级多空双开：

```bash
python scripts/prepare_hourly_data.py
python main.py --mode hourly
```

## 数据分层

- `data/raw`：原始数据（csv/parquet）
- `data/staging`：标准化后的 parquet
- `data/feature`：预留因子缓存层
- `data/backtest`：回测输出与质检报告

## 原始数据格式（data/raw）

将数据放在 `data/raw/` 下：

- `daily_bars.csv` 或 `daily_bars.parquet`
- `universe_history.csv` 或 `universe_history.parquet`
- `hourly_bars.csv` 或 `hourly_bars.parquet`（小时策略）
- `hourly_universe_history.csv` 或 `hourly_universe_history.parquet`（可选）

`daily_bars.csv` 列示例：

- `date` (YYYY-MM-DD)
- `symbol` (如 BTC-USDT-SWAP)
- `close`
- `high`
- `low`
- `volume`
- `quote_volume`
- `market_cap` (可选，缺失会降级处理)

`universe_history.csv` 列示例：

- `date`
- `symbol`
- `is_tradable` (0/1)

## 目录

- `strategy_system/config.py`：全局参数
- `strategy_system/data_loader.py`：数据读取与对齐（支持 csv/parquet）
- `strategy_system/factors.py`：多因子计算与 0~10 打分
- `strategy_system/scoring.py`：加权总分
- `strategy_system/threshold.py`：动态阈值
- `strategy_system/portfolio.py`：选币与仓位分配（相关性约束）
- `strategy_system/backtest.py`：回测主流程
- `strategy_system/sensitivity.py`：权重扰动测试
- `strategy_system/stress.py`：相关性与仓位上限压力测试
- `strategy_system/fib.py`：斐波那契回撤分析
- `strategy_system/hourly_longshort.py`：小时级多空双开回测
- `scripts/prepare_data.py`：原始数据标准化与 staging 落盘
- `scripts/build_universe.py`：按近90天成交额 TopN（月度刷新）构建主流币清单
- `scripts/data_quality.py`：生成 `data/backtest/data_quality_report.csv`
- `scripts/prepare_hourly_data.py`：小时数据预处理
