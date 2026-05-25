"""
从OKX拉取USDT永续合约历史日线数据，生成D7系统所需格式的CSV。
格式: daily_bars.csv (date, symbol, close, high, low, volume, quote_volume)
       universe_history.csv (date, symbol, is_tradable)

用法: .venv\Scripts\python scripts/fetch_okx_data.py
"""

import ccxt
import pandas as pd
import time
import os
from pathlib import Path
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

# === 配置 ===
OKX_API_KEY = os.getenv("OKX_API_KEY", "2d698a6c-4933-49e5-93ad-0c62eb7cf579")
OKX_API_SECRET = os.getenv("OKX_API_SECRET", "6E60BE51620F3F319ACE816288DA3DFD")
OKX_PASSPHRASE = os.getenv("OKX_PASSPHRASE", "Qq488195337.")
PROXY = "http://127.0.0.1:7897"
START_DATE = "2021-01-01"
END_DATE = "2025-05-19"

# 目标币种列表（主要USDT永续合约）
TARGET_SYMBOLS = [
    "BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "DOGE", "AVAX", "DOT", "LINK",
    "MATIC", "UNI", "SHIB", "LTC", "BCH", "ATOM", "ETC", "XLM", "FIL", "NEAR",
    "TRX", "APT", "ARB", "OP", "SUI", "PEPE", "INJ", "TIA", "SEI", "ORDI",
    "FET", "AGIX", "RUNE", "EGLD", "ALGO", "FTM", "SAND", "MANA", "AXS", "AAVE",
    "CRV", "GRT", "ICP", "KAVA", "COMP", "MKR", "SNX", "YFI", "ZEC", "DASH",
    "WAVES", "ROSE", "FLOW", "MINA", "LDO", "RPL", "BLUR", "APT", "STRK",
]

# OKX交易对格式: BTC-USDT-SWAP
SYMBOLS = [f"{s}-USDT-SWAP" for s in TARGET_SYMBOLS]


def fetch_all_klines(exchange, symbol: str, timeframe: str = "1d", since_ts: int = None):
    """拉取所有历史K线，处理分页"""
    all_klines = []
    limit = 300  # OKX最大每次300

    while True:
        try:
            ohlcv = exchange.fetch_ohlcv(symbol, timeframe, since=since_ts, limit=limit)
            if not ohlcv:
                break
            all_klines.extend(ohlcv)
            last_ts = ohlcv[-1][0]
            if len(ohlcv) < limit:
                break
            since_ts = last_ts + 1
            time.sleep(0.2)  # 限速
        except Exception as e:
            print(f"  [!] {symbol}: {e}")
            time.sleep(2)
            break

    return all_klines


def get_all_tradable_symbols(exchange):
    """获取所有USDT-SWAP永续合约"""
    try:
        markets = exchange.load_markets()
        swaps = []
        for symbol, info in markets.items():
            if symbol.endswith("-USDT-SWAP") and info.get("active", False):
                swaps.append(symbol)
        swaps.sort()
        return swaps
    except Exception as e:
        print(f"  [!] 获取交易对列表失败: {e}")
        return SYMBOLS  # fallback


def main():
    print(f"[*] 初始化OKX ccxt客户端...")
    exchange = ccxt.okx({
        "apiKey": OKX_API_KEY,
        "secret": OKX_API_SECRET,
        "password": OKX_PASSPHRASE,
        "enableRateLimit": True,
        "https_proxy": PROXY,
        "options": {"defaultType": "swap"},
    })

    # 先检测所有可交易的USDT永续合约
    print("[*] 获取可交易币种列表...")
    all_swaps = get_all_tradable_symbols(exchange)
    print(f"    OKX上共 {len(all_swaps)} 个USDT-SWAP合约")

    # 用目标币种过滤
    target_set = set(SYMBOLS)
    available = [s for s in all_swaps if s in target_set]
    missing = [s for s in SYMBOLS if s not in all_swaps]
    print(f"    目标中可用: {len(available)}/{len(SYMBOLS)}")
    if missing:
        print(f"    缺失: {missing}")

    # 如果可用太少，直接用目标列表（可能只是命名差异）
    if len(available) < 10:
        available = SYMBOLS

    since = int(datetime.strptime(START_DATE, "%Y-%m-%d").timestamp() * 1000)

    all_bars = []
    tradable_records = []

    for idx, symbol in enumerate(available):
        print(f"[{idx+1}/{len(available)}] {symbol}...", end=" ")
        klines = fetch_all_klines(exchange, symbol, since_ts=since)
        print(f"{len(klines)} bars")

        for k in klines:
            ts, o, h, l, c, vol = k
            # OKX永续volume是合约张数，quote_volume = 名义成交额
            # k线格式: [timestamp, open, high, low, close, volume]
            # volume即交易额(USDT)
            dt = datetime.utcfromtimestamp(ts / 1000).strftime("%Y-%m-%d")
            all_bars.append({
                "date": dt,
                "symbol": symbol,
                "close": c,
                "high": h,
                "low": l,
                "volume": vol,
                "quote_volume": vol * c,  # 名义成交额 ≈ volume * close
            })

        # universe: 只要有数据就算可交易
        if klines:
            for k in klines:
                ts = k[0]
                dt = datetime.utcfromtimestamp(ts / 1000).strftime("%Y-%m-%d")
                tradable_records.append({
                    "date": dt,
                    "symbol": symbol,
                    "is_tradable": 1,
                })

        # 每10个币种暂停一下避免限频
        if (idx + 1) % 10 == 0:
            time.sleep(1)

    # === 写出 daily_bars ===
    df_bars = pd.DataFrame(all_bars)
    if not df_bars.empty:
        df_bars["date"] = pd.to_datetime(df_bars["date"])
        df_bars = df_bars.drop_duplicates(subset=["date", "symbol"], keep="last")
        df_bars = df_bars.sort_values(["symbol", "date"]).reset_index(drop=True)

        csv_path = RAW / "daily_bars.csv"
        df_bars.to_csv(csv_path, index=False)
        print(f"\n[✓] daily_bars.csv: {len(df_bars)} rows, {df_bars['symbol'].nunique()} symbols")
        print(f"    日期范围: {df_bars['date'].min().date()} ~ {df_bars['date'].max().date()}")
    else:
        print("[!] 未拉取到任何bars数据")

    # === 写出 universe_history ===
    df_uni = pd.DataFrame(tradable_records)
    if not df_uni.empty:
        df_uni["date"] = pd.to_datetime(df_uni["date"])
        df_uni = df_uni.drop_duplicates(subset=["date", "symbol"], keep="last")
        df_uni = df_uni.sort_values(["date", "symbol"]).reset_index(drop=True)

        uni_path = RAW / "universe_history.csv"
        df_uni.to_csv(uni_path, index=False)
        print(f"[✓] universe_history.csv: {len(df_uni)} rows, {df_uni['symbol'].nunique()} symbols")
    else:
        print("[!] 未生成universe数据")

    print("\n[*] 完成！准备调用 prepare_data.py 标准化数据...")


if __name__ == "__main__":
    main()
