import pandas as pd


def build_mainstream_universe_history(
    bars: pd.DataFrame,
    top_n: int,
    lookback_days: int,
    refresh_freq: str = "MS",
) -> pd.DataFrame:
    """
    规则：每个刷新日（默认月初）按过去 lookback_days 的成交额均值选择 TopN，
    并将该清单用于下个刷新日前的交易日。
    """
    df = bars.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["date", "symbol"]).reset_index(drop=True)

    all_dates = pd.Series(sorted(df["date"].unique()))
    refresh_dates = pd.date_range(all_dates.min(), all_dates.max(), freq=refresh_freq)
    refresh_dates = [d for d in refresh_dates if d >= all_dates.min()]
    if not refresh_dates or refresh_dates[0] != all_dates.min():
        refresh_dates = [all_dates.min()] + refresh_dates

    segments = []
    for i, refresh_date in enumerate(refresh_dates):
        start = refresh_date
        end = refresh_dates[i + 1] if i + 1 < len(refresh_dates) else all_dates.max() + pd.Timedelta(days=1)

        lookback_start = refresh_date - pd.Timedelta(days=lookback_days)
        hist = df[(df["date"] < refresh_date) & (df["date"] >= lookback_start)].copy()

        if hist.empty:
            continue

        ranking = (
            hist.groupby("symbol")["quote_volume"].mean().sort_values(ascending=False).head(top_n)
        )
        selected = set(ranking.index.tolist())

        seg_dates = all_dates[(all_dates >= start) & (all_dates < end)]
        seg_data = []
        for d in seg_dates:
            day_syms = df[df["date"] == d]["symbol"].unique().tolist()
            for sym in day_syms:
                seg_data.append({
                    "date": d,
                    "symbol": sym,
                    "is_tradable": int(sym in selected),
                })
        if seg_data:
            segments.append(pd.DataFrame(seg_data))

    if not segments:
        return pd.DataFrame(columns=["date", "symbol", "is_tradable"])

    out = pd.concat(segments, ignore_index=True)
    out = out.sort_values(["date", "symbol"]).drop_duplicates(["date", "symbol"], keep="last")
    return out.reset_index(drop=True)
