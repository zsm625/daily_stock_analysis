# -*- coding: utf-8 -*-
import logging
import re
import json
from datetime import datetime, timedelta
import pandas as pd
import requests

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

SINA_REFERER = "https://finance.sina.com.cn"
SINA_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": SINA_REFERER,
}

TENCENT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}


def analyze_trend(df, days=7):
    """分析近一周趋势：上涨/下跌/震荡"""
    if len(df) < 2:
        return "数据不足"

    recent = df.tail(min(days, len(df)))
    if len(recent) < 2:
        return "数据不足"

    first_close = float(recent.iloc[0]["close"])
    last_close = float(recent.iloc[-1]["close"])
    change_pct = (last_close - first_close) / first_close * 100

    high_max = float(recent["high"].max())
    low_min = float(recent["low"].min())
    volatility = (high_max - low_min) / first_close * 100

    if abs(change_pct) < 2 and volatility < 5:
        return "震荡"
    elif change_pct > 0:
        return "上涨"
    else:
        return "下跌"


def get_sina_realtime_ashare(symbol):
    """获取A股实时行情（新浪财经）"""
    url = f"https://hq.sinajs.cn/list={symbol}"
    try:
        resp = requests.get(url, headers=SINA_HEADERS, timeout=10)
        resp.encoding = "gbk"
        text = resp.text.strip()
        match = re.search(r'="(.*)"', text)
        if not match:
            return None
        fields = match.group(1).split(",")
        if len(fields) < 32:
            return None
        return {
            "name": fields[0],
            "open": float(fields[1]),
            "prev_close": float(fields[2]),
            "current": float(fields[3]),
            "high": float(fields[4]),
            "low": float(fields[5]),
            "volume": int(float(fields[8])),
            "amount": float(fields[9]),
            "date": fields[30] if len(fields) > 30 else "",
            "time": fields[31] if len(fields) > 31 else "",
        }
    except Exception as e:
        logger.error(f"新浪A股实时行情获取失败 {symbol}: {e}")
        return None


def get_tencent_ashare_kline(symbol, days=60):
    """获取A股历史K线（腾讯财经）"""
    tencent_symbol = _to_tencent_symbol(symbol)
    if not tencent_symbol:
        return None

    end_date = datetime.now().strftime("%Y-%m-%d")
    start_date = (datetime.now() - timedelta(days=days + 30)).strftime("%Y-%m-%d")

    url = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
    params = {
        "param": f"{tencent_symbol},day,{start_date},{end_date},{days + 30},qfq"
    }

    try:
        resp = requests.get(url, params=params, headers=TENCENT_HEADERS, timeout=10)
        data = resp.json()
        if not data.get("data") or not isinstance(data["data"], dict):
            return None

        item = data["data"].get(tencent_symbol)
        if not item:
            return None

        rows = item.get("qfqday") or item.get("day") or []
        if not rows:
            return None

        records = []
        for row in rows:
            if len(row) < 6:
                continue
            records.append({
                "date": row[0],
                "open": float(row[1]),
                "close": float(row[2]),
                "high": float(row[3]),
                "low": float(row[4]),
                "volume": float(row[5]) * 100,
            })

        df = pd.DataFrame(records)
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)
        return df
    except Exception as e:
        logger.error(f"腾讯财经A股K线获取失败 {symbol}: {e}")
        return None


def _to_tencent_symbol(code):
    """转换为腾讯财经符号"""
    code_lower = code.lower()
    if code_lower.startswith("sh") or code_lower.startswith("sz") or code_lower.startswith("bj"):
        return code_lower

    code = code.replace(".SZ", "").replace(".SS", "").replace(".SH", "").replace(".BJ", "")
    if len(code) != 6 or not code.isdigit():
        return ""
    if code.startswith(("6", "5", "9")):
        return f"sh{code}"
    return f"sz{code}"


def get_sina_us_realtime(symbol):
    """获取美股实时行情（新浪财经）"""
    sina_symbol = f"gb_{symbol.lower()}"
    url = f"https://hq.sinajs.cn/list={sina_symbol}"
    try:
        resp = requests.get(url, headers=SINA_HEADERS, timeout=10)
        resp.encoding = "gbk"
        text = resp.text.strip()
        match = re.search(r'="(.*)"', text)
        if not match:
            return None
        fields = match.group(1).split(",")
        if len(fields) < 10:
            return None
        return {
            "name": fields[0],
            "current": float(fields[1]),
            "change_pct": float(fields[2]),
            "datetime": fields[3],
            "change": float(fields[4]),
            "open": float(fields[5]),
            "high": float(fields[6]),
            "low": float(fields[7]),
            "high_52w": float(fields[8]),
            "low_52w": float(fields[9]),
            "volume": int(float(fields[10])) if len(fields) > 10 else 0,
        }
    except Exception as e:
        logger.error(f"新浪美股实时行情获取失败 {symbol}: {e}")
        return None


def get_sina_us_kline(symbol, days=60):
    """获取美股历史K线（新浪财经）"""
    url = f"https://stock.finance.sina.com.cn/usstock/api/jsonp.php/var%20{symbol}=/US_MinKService.getDailyK"
    params = {
        "symbol": symbol,
        "__sutitle": "",
        "d": datetime.now().strftime("%Y_%m_%d"),
    }
    try:
        resp = requests.get(url, params=params, headers=SINA_HEADERS, timeout=15)
        text = resp.text
        match = re.search(r'\((\[.*?\])\)', text, re.DOTALL)
        if not match:
            return None

        data = json.loads(match.group(1))
        if not data:
            return None

        records = []
        for item in data:
            records.append({
                "date": item["d"],
                "open": float(item["o"]),
                "high": float(item["h"]),
                "low": float(item["l"]),
                "close": float(item["c"]),
                "volume": int(float(item["v"])),
            })

        df = pd.DataFrame(records)
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)
        df = df.tail(days).reset_index(drop=True)
        return df
    except Exception as e:
        logger.error(f"新浪美股K线获取失败 {symbol}: {e}")
        return None


def get_sina_us_index(index_code):
    """获取美股指数实时行情（新浪财经）"""
    sina_code = f"int_{index_code}"
    url = f"https://hq.sinajs.cn/list={sina_code}"
    try:
        resp = requests.get(url, headers=SINA_HEADERS, timeout=10)
        resp.encoding = "gbk"
        text = resp.text.strip()
        match = re.search(r'="(.*)"', text)
        if not match:
            return None
        fields = match.group(1).split(",")
        if len(fields) < 4:
            return None
        return {
            "name": fields[0],
            "current": float(fields[1]),
            "change": float(fields[2]),
            "change_pct": float(fields[3]),
        }
    except Exception as e:
        logger.error(f"新浪美股指数获取失败 {index_code}: {e}")
        return None


def get_ashare_data(symbol, name):
    """获取A股完整数据"""
    realtime = get_sina_realtime_ashare(symbol)
    kline = get_tencent_ashare_kline(symbol, days=60)

    if not realtime and not kline:
        return None

    if kline is not None and len(kline) >= 2:
        latest_close = float(kline.iloc[-1]["close"])
        prev_close = float(kline.iloc[-2]["close"])
        change_pct = (latest_close - prev_close) / prev_close * 100
        current_price = latest_close
        trend = analyze_trend(kline, days=7)
        hist = kline
    elif realtime:
        current_price = realtime["current"]
        prev_close = realtime["prev_close"]
        change_pct = (current_price - prev_close) / prev_close * 100
        trend = "数据不足"
        hist = pd.DataFrame()
    else:
        return None

    return {
        "name": name,
        "code": symbol,
        "current_price": current_price,
        "prev_close": prev_close,
        "change_pct": change_pct,
        "trend": trend,
        "is_abnormal": abs(change_pct) > 3,
        "hist": hist,
        "currency": "CNY",
    }


def get_us_stock_data(symbol, name):
    """获取美股完整数据"""
    realtime = get_sina_us_realtime(symbol)
    kline = get_sina_us_kline(symbol, days=60)

    if not realtime and not kline:
        return None

    if kline is not None and len(kline) >= 2:
        latest_close = float(kline.iloc[-1]["close"])
        prev_close = float(kline.iloc[-2]["close"])
        change_pct = (latest_close - prev_close) / prev_close * 100
        current_price = latest_close
        trend = analyze_trend(kline, days=7)
        hist = kline
    elif realtime:
        current_price = realtime["current"]
        change_pct = realtime["change_pct"]
        prev_close = current_price / (1 + change_pct / 100)
        trend = "数据不足"
        hist = pd.DataFrame()
    else:
        return None

    return {
        "name": name,
        "code": symbol,
        "current_price": current_price,
        "prev_close": prev_close,
        "change_pct": change_pct,
        "trend": trend,
        "is_abnormal": abs(change_pct) > 3,
        "hist": hist,
        "currency": "USD",
    }


def get_market_overview():
    """获取美股大盘概况"""
    indices = [
        ("dji", "道琼斯工业平均指数"),
        ("nasdaq", "纳斯达克综合指数"),
        ("sp500", "标普500指数"),
    ]

    results = []
    for code, name in indices:
        data = get_sina_us_index(code)
        if data:
            data["code"] = code.upper()
            results.append(data)

    return results


def main():
    print("=" * 70)
    print("📊 股票行情查询报告")
    print(f"查询时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # 比亚迪
    print(f"\n{'─' * 70}")
    print("【比亚迪】(002594.SZ)")
    print(f"{'─' * 70}")
    byd_data = get_ashare_data("sz002594", "比亚迪")

    if byd_data:
        print(f"  当前价格: ¥{byd_data['current_price']:.2f}")
        print(f"  昨日收盘: ¥{byd_data['prev_close']:.2f}")
        print(f"  涨跌幅: {byd_data['change_pct']:+.2f}%")
        print(f"  近一周趋势: {byd_data['trend']}")

        if byd_data["is_abnormal"]:
            print("  ⚠️  异常波动（涨跌幅超过3%）")

        if not byd_data["hist"].empty:
            print(f"\n  近7个交易日数据:")
            recent_7 = byd_data["hist"].tail(7)
            for _, row in recent_7.iterrows():
                date_str = row["date"].strftime("%Y-%m-%d")
                print(f"    {date_str}: 收盘 ¥{row['close']:.2f}")
    else:
        print("  ⚠️  未获取到数据")

    # 特斯拉
    print(f"\n{'─' * 70}")
    print("【特斯拉】(TSLA)")
    print(f"{'─' * 70}")
    tsla_data = get_us_stock_data("TSLA", "特斯拉")

    if tsla_data:
        print(f"  当前价格: ${tsla_data['current_price']:.2f}")
        print(f"  昨日收盘: ${tsla_data['prev_close']:.2f}")
        print(f"  涨跌幅: {tsla_data['change_pct']:+.2f}%")
        print(f"  近一周趋势: {tsla_data['trend']}")

        if tsla_data["is_abnormal"]:
            print("  ⚠️  异常波动（涨跌幅超过3%）")

        if not tsla_data["hist"].empty:
            print(f"\n  近7个交易日数据:")
            recent_7 = tsla_data["hist"].tail(7)
            for _, row in recent_7.iterrows():
                date_str = row["date"].strftime("%Y-%m-%d")
                print(f"    {date_str}: 收盘 ${row['close']:.2f}")
    else:
        print("  ⚠️  未获取到数据")

    # 谷歌
    print(f"\n{'─' * 70}")
    print("【谷歌】(GOOGL)")
    print(f"{'─' * 70}")
    googl_data = get_us_stock_data("GOOGL", "谷歌")

    if googl_data:
        print(f"  当前价格: ${googl_data['current_price']:.2f}")
        print(f"  昨日收盘: ${googl_data['prev_close']:.2f}")
        print(f"  涨跌幅: {googl_data['change_pct']:+.2f}%")
        print(f"  近一周趋势: {googl_data['trend']}")

        if googl_data["is_abnormal"]:
            print("  ⚠️  异常波动（涨跌幅超过3%）")

        if not googl_data["hist"].empty:
            print(f"\n  近7个交易日数据:")
            recent_7 = googl_data["hist"].tail(7)
            for _, row in recent_7.iterrows():
                date_str = row["date"].strftime("%Y-%m-%d")
                print(f"    {date_str}: 收盘 ${row['close']:.2f}")
    else:
        print("  ⚠️  未获取到数据")

    # 大盘概况
    print(f"\n{'=' * 70}")
    print("🌍 今日美股大盘概况")
    print(f"{'=' * 70}")

    indices = get_market_overview()
    if indices:
        for idx in indices:
            print(f"\n  {idx['name']} ({idx['code']}):")
            print(f"    当前点位: {idx['current']:.2f}")
            print(f"    涨跌: {idx['change']:+.2f} ({idx['change_pct']:+.2f}%)")
    else:
        print("  ⚠️  未获取到大盘数据")

    # 异常波动分析
    print(f"\n{'=' * 70}")
    print("⚠️  异常波动分析")
    print(f"{'=' * 70}")

    all_stocks = [d for d in [byd_data, tsla_data, googl_data] if d is not None]
    abnormal_stocks = [s for s in all_stocks if s.get("is_abnormal", False)]

    if abnormal_stocks:
        for s in abnormal_stocks:
            print(f"\n  【{s['name']}】涨跌幅: {s['change_pct']:+.2f}%")
            print(f"  → 可能原因分析：")
            if s["name"] == "比亚迪":
                print("    · 新能源汽车销量数据公布或行业政策变动")
                print("    · 财报发布或业绩预告超预期/不及预期")
                print("    · 动力电池原材料价格大幅波动")
                print("    · 行业竞争格局变化（如特斯拉降价、新势力冲击）")
            elif s["name"] == "特斯拉":
                print("    · 交付量数据公布或产销快报超预期/不及预期")
                print("    · 财报发布，毛利率、自动驾驶业务进展受关注")
                print("    · 新产品发布或产能扩张消息")
                print("    · 美联储政策变化影响成长股估值")
            elif s["name"] == "谷歌":
                print("    · 财报发布，广告收入、AI业务进展受关注")
                print("    · 反垄断监管进展或重大诉讼结果")
                print("    · AI产品/云服务重大发布")
                print("    · 行业整体估值调整（科技股普涨/普跌）")
    else:
        print("\n  ✅ 今日无异常波动（涨跌幅均在±3%以内）")

    print(f"\n{'=' * 70}")
    print("📝 报告结束")
    print(f"{'=' * 70}")


if __name__ == "__main__":
    main()
