#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import time
import csv
import logging
from io import StringIO
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

logging.basicConfig(
    level=logging.WARNING,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

MAX_RETRIES = 3
RETRY_DELAY = 5

STOCKS_TO_QUERY = [
    {"name": "比亚迪", "code": "002594", "market": "cn", "exchange": "SZ"},
    {"name": "特斯拉", "code": "TSLA", "market": "us"},
    {"name": "谷歌", "code": "GOOGL", "market": "us"},
]


def retry_with_backoff(func, max_retries=MAX_RETRIES, delay=RETRY_DELAY, **kwargs):
    last_exception = None
    for attempt in range(1, max_retries + 1):
        try:
            return func(**kwargs)
        except Exception as e:
            last_exception = e
            if attempt < max_retries:
                logging.warning(f"尝试 {attempt}/{max_retries} 失败: {e}，{delay}秒后重试...")
                time.sleep(delay)
                delay *= 2
            else:
                logging.error(f"尝试 {attempt}/{max_retries} 失败: {e}")
    raise last_exception


def get_stock_data(ticker_code: str, market: str, exchange: str = None, days: int = 30) -> Tuple[Optional[Any], Optional[str]]:
    if market == 'cn':
        for source_name, source_func in [
            ("efinance", _get_cn_stock_data_efinance),
            ("akshare", _get_cn_stock_data_akshare),
            ("yfinance", _get_stock_data_yfinance),
        ]:
            try:
                df = retry_with_backoff(source_func, stock_code=ticker_code, exchange=exchange, days=days)
                return df, None
            except Exception as e:
                error_msg = str(e)
                logging.warning(f"{source_name} 获取失败: {error_msg}，尝试下一个数据源")
                continue
    else:
        for source_name, source_func in [
            ("yfinance", _get_stock_data_yfinance),
            ("alpha_vantage", _get_us_stock_data_alpha_vantage),
        ]:
            try:
                df = retry_with_backoff(source_func, stock_code=ticker_code, days=days)
                return df, None
            except Exception as e:
                error_msg = str(e)
                logging.warning(f"{source_name} 获取失败: {error_msg}，尝试下一个数据源")
                continue
    
    return None, "所有数据源均失败"


def _get_cn_stock_data_efinance(stock_code: str, exchange: str = None, days: int = 30):
    import efinance as ef
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days * 2)
    
    df = ef.stock.get_quote_history(
        stock_code,
        beg=start_date.strftime('%Y-%m-%d'),
        end=end_date.strftime('%Y-%m-%d')
    )
    
    if df is None or df.empty:
        raise Exception("efinance 未查询到数据")
    
    df = df.rename(columns={
        '日期': 'date',
        '开盘': 'open',
        '最高': 'high',
        '最低': 'low',
        '收盘': 'close',
        '成交量': 'volume',
        '涨跌幅': 'pct_chg',
    })
    
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date', ascending=True).reset_index(drop=True)
    
    return df


def _get_cn_stock_data_akshare(stock_code: str, exchange: str = None, days: int = 30):
    import akshare as ak
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days * 2)
    
    if exchange == 'SZ':
        df = ak.stock_zh_a_hist(
            symbol=stock_code,
            period="daily",
            start_date=start_date.strftime('%Y%m%d'),
            end_date=end_date.strftime('%Y%m%d'),
            adjust="hfq"
        )
    else:
        df = ak.stock_zh_a_hist(
            symbol=stock_code,
            period="daily",
            start_date=start_date.strftime('%Y%m%d'),
            end_date=end_date.strftime('%Y%m%d'),
            adjust="hfq"
        )
    
    if df is None or df.empty:
        raise Exception("akshare 未查询到数据")
    
    df = df.rename(columns={
        '日期': 'date',
        '开盘': 'open',
        '最高': 'high',
        '最低': 'low',
        '收盘': 'close',
        '成交量': 'volume',
        '涨跌幅': 'pct_chg',
    })
    
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date', ascending=True).reset_index(drop=True)
    
    return df


def _get_stock_data_yfinance(stock_code: str, days: int = 30, **kwargs):
    import yfinance as yf
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days * 2)
    
    ticker_code = stock_code
    if 'exchange' in kwargs and kwargs['exchange'] == 'SZ':
        ticker_code = f"{stock_code}.SZ"
    elif 'exchange' in kwargs and kwargs['exchange'] == 'SH':
        ticker_code = f"{stock_code}.SS"
    
    df = yf.download(
        tickers=ticker_code,
        start=start_date.strftime('%Y-%m-%d'),
        end=end_date.strftime('%Y-%m-%d'),
        progress=False,
        auto_adjust=True
    )
    
    if df.empty:
        raise Exception("yfinance 未查询到数据")
    
    df = df.reset_index()
    df = df.rename(columns={
        'Date': 'date',
        'Open': 'open',
        'High': 'high',
        'Low': 'low',
        'Close': 'close',
        'Volume': 'volume',
    })
    
    df['pct_chg'] = df['close'].pct_change() * 100
    df['pct_chg'] = df['pct_chg'].fillna(0).round(2)
    
    return df


def _get_us_stock_data_alpha_vantage(stock_code: str, days: int = 30):
    import requests
    
    url = f"https://www.alphavantage.co/query?function=TIME_SERIES_DAILY_ADJUSTED&symbol={stock_code}&apikey=demo&outputsize=compact"
    
    response = requests.get(url, timeout=15)
    if response.status_code != 200:
        raise Exception(f"Alpha Vantage 返回错误: {response.status_code}")
    
    data = response.json()
    
    if "Time Series (Daily)" not in data:
        raise Exception("Alpha Vantage 无数据")
    
    time_series = data["Time Series (Daily)"]
    
    rows = []
    for date_str, values in sorted(time_series.items())[-days:]:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        rows.append({
            'date': dt,
            'open': float(values['1. open']),
            'high': float(values['2. high']),
            'low': float(values['3. low']),
            'close': float(values['4. close']),
            'volume': int(values['6. volume']),
        })
    
    if not rows:
        raise Exception("Alpha Vantage 无有效数据")
    
    import pandas as pd
    df = pd.DataFrame(rows)
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date', ascending=True).reset_index(drop=True)
    
    df['pct_chg'] = df['close'].pct_change() * 100
    df['pct_chg'] = df['pct_chg'].fillna(0).round(2)
    
    return df


def get_realtime_quote(ticker_code: str, market: str, exchange: str = None) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if market == 'cn':
        for source_name, source_func in [
            ("efinance", _get_cn_realtime_quote_efinance),
            ("akshare", _get_cn_realtime_quote_akshare),
            ("yfinance", _get_realtime_quote_yfinance),
        ]:
            try:
                quote = retry_with_backoff(source_func, stock_code=ticker_code, exchange=exchange)
                if quote:
                    return quote, None
            except Exception as e:
                error_msg = str(e)
                logging.warning(f"{source_name} 获取实时报价失败: {error_msg}，尝试下一个数据源")
                continue
    else:
        for source_name, source_func in [
            ("yfinance", _get_realtime_quote_yfinance),
            ("alpha_vantage", _get_us_realtime_quote_alpha_vantage),
        ]:
            try:
                quote = retry_with_backoff(source_func, stock_code=ticker_code)
                if quote:
                    return quote, None
            except Exception as e:
                error_msg = str(e)
                logging.warning(f"{source_name} 获取实时报价失败: {error_msg}，尝试下一个数据源")
                continue
    
    return None, "所有数据源均失败"


def _get_cn_realtime_quote_efinance(stock_code: str, exchange: str = None):
    import efinance as ef
    
    data = ef.stock.get_quote([stock_code])
    
    if data is None or data.empty:
        raise Exception("efinance 未获取到实时报价")
    
    row = data.iloc[0]
    
    return {
        "price": float(row['最新价']),
        "change_pct": float(row['涨跌幅']),
        "pre_close": float(row['昨收']),
        "open_price": float(row['开盘']),
        "high": float(row['最高']),
        "low": float(row['最低']),
        "volume": float(row['成交量']),
    }


def _get_cn_realtime_quote_akshare(stock_code: str, exchange: str = None):
    import akshare as ak
    
    data = ak.stock_zh_a_spot_em()
    
    if data is None or data.empty:
        raise Exception("akshare 未获取到实时报价")
    
    mask = data['代码'] == stock_code
    if not mask.any():
        raise Exception(f"akshare 未找到股票 {stock_code}")
    
    row = data[mask].iloc[0]
    
    return {
        "price": float(row['最新价']),
        "change_pct": float(row['涨跌幅']),
        "pre_close": float(row['昨收']),
        "open_price": float(row['今开']),
        "high": float(row['最高']),
        "low": float(row['最低']),
        "volume": float(row['成交量']),
    }


def _get_realtime_quote_yfinance(stock_code: str, **kwargs):
    import yfinance as yf
    
    ticker_code = stock_code
    if 'exchange' in kwargs and kwargs['exchange'] == 'SZ':
        ticker_code = f"{stock_code}.SZ"
    elif 'exchange' in kwargs and kwargs['exchange'] == 'SH':
        ticker_code = f"{stock_code}.SS"
    
    ticker = yf.Ticker(ticker_code)
    hist = ticker.history(period='2d')
    
    if hist.empty:
        raise Exception("yfinance 未获取到实时报价")
    
    today_row = hist.iloc[-1]
    prev_row = hist.iloc[-2] if len(hist) > 1 else today_row
    
    price = float(today_row['Close'])
    prev_close = float(prev_row['Close'])
    change = price - prev_close
    change_pct = (change / prev_close) * 100 if prev_close else 0
    
    return {
        "price": price,
        "change_pct": change_pct,
        "pre_close": prev_close,
        "open_price": float(today_row['Open']),
        "high": float(today_row['High']),
        "low": float(today_row['Low']),
        "volume": float(today_row['Volume']),
    }


def _get_us_realtime_quote_alpha_vantage(stock_code: str):
    import requests
    
    url = f"https://www.alphavantage.co/query?function=GLOBAL_QUOTE&symbol={stock_code}&apikey=demo"
    
    response = requests.get(url, timeout=15)
    if response.status_code != 200:
        raise Exception(f"Alpha Vantage 返回错误: {response.status_code}")
    
    data = response.json()
    
    if "Global Quote" not in data or not data["Global Quote"]:
        raise Exception("Alpha Vantage 无实时报价数据")
    
    quote = data["Global Quote"]
    
    price = float(quote['05. price'])
    prev_close = float(quote['08. previous close'])
    change_pct = float(quote['10. change percent'].replace('%', ''))
    
    return {
        "price": price,
        "change_pct": change_pct,
        "pre_close": prev_close,
        "open_price": float(quote['02. open']),
        "high": float(quote['03. high']),
        "low": float(quote['04. low']),
        "volume": float(quote['06. volume']),
    }


def calculate_weekly_trend(df) -> str:
    if df is None or df.empty:
        return "未知"
    
    recent_days = min(10, len(df))
    recent_data = df.tail(recent_days)
    
    if len(recent_data) < 3:
        return "数据不足"
    
    first_close = recent_data.iloc[0]['close']
    last_close = recent_data.iloc[-1]['close']
    max_close = recent_data['close'].max()
    min_close = recent_data['close'].min()
    
    pct_change = (last_close - first_close) / first_close * 100
    
    volatility = (max_close - min_close) / first_close * 100
    
    if abs(pct_change) > 3 and abs(pct_change) > volatility * 0.5:
        return "上涨" if pct_change > 0 else "下跌"
    else:
        return "震荡"


def analyze_abnormal_movement(stock_name: str, change_pct: float) -> Optional[str]:
    if change_pct is None or abs(change_pct) <= 3:
        return None
    
    analysis = f"⚠️ 异常波动：{stock_name} 单日涨跌幅 {change_pct:.2f}%，超过 3% 阈值\n\n"
    
    if stock_name == "比亚迪":
        if change_pct > 0:
            analysis += "可能原因分析：\n"
            analysis += "- 公司发布新车型或技术突破\n"
            analysis += "- 新能源汽车销量数据超预期\n"
            analysis += "- 电池原材料价格下跌降低成本\n"
            analysis += "- 政策利好新能源汽车产业\n"
        else:
            analysis += "可能原因分析：\n"
            analysis += "- 新能源汽车补贴退坡影响预期\n"
            analysis += "- 销量不及市场预期\n"
            analysis += "- 电池原材料价格上涨压缩利润\n"
            analysis += "- 市场对新能源汽车增速放缓担忧\n"
    
    elif stock_name == "特斯拉":
        if change_pct > 0:
            analysis += "可能原因分析：\n"
            analysis += "- 季度交付量或财报超预期\n"
            analysis += "- 新车型发布或产能扩张计划\n"
            analysis += "- 降价促销带动需求增长\n"
            analysis += "- AI 业务（Optimus/FSD）进展利好\n"
        else:
            analysis += "可能原因分析：\n"
            analysis += "- 交付量不及预期\n"
            analysis += "- 价格战影响利润率\n"
            analysis += "- 监管压力或召回事件\n"
            analysis += "- 宏观经济担忧影响成长股估值\n"
    
    elif stock_name == "谷歌":
        if change_pct > 0:
            analysis += "可能原因分析：\n"
            analysis += "- 搜索广告业务复苏超预期\n"
            analysis += "- AI 产品发布或云业务增长\n"
            analysis += "- 季度财报亮眼，利润率提升\n"
            analysis += "- 反垄断诉讼进展利好\n"
        else:
            analysis += "可能原因分析：\n"
            analysis += "- 广告支出疲软影响收入\n"
            analysis += "- AI 竞争加剧（微软/Bing）\n"
            analysis += "- 云业务增长不及预期\n"
            analysis += "- 反垄断监管压力\n"
    
    return analysis


def get_us_indices() -> Tuple[List[Dict[str, Any]], List[str]]:
    indices = []
    errors = []
    
    index_mapping = {
        'SPX': ('^GSPC', '标普500指数'),
        'IXIC': ('^IXIC', '纳斯达克综合指数'),
    }
    
    for code, (yf_symbol, name) in index_mapping.items():
        success = False
        
        for source_name, source_code in [("yfinance", yf_symbol), ("alpha_vantage", code)]:
            try:
                if source_name == "yfinance":
                    quote = _get_us_index_yfinance(source_code)
                else:
                    quote = _get_us_index_alpha_vantage(source_code)
                
                if quote:
                    quote["code"] = code
                    quote["name"] = name
                    indices.append(quote)
                    success = True
                    break
            except Exception as e:
                logging.warning(f"{source_name} 获取 {name} 失败: {e}")
                continue
        
        if not success:
            errors.append(f"获取 {name} 失败")
    
    return indices, errors


def _get_us_index_yfinance(yf_symbol: str):
    import yfinance as yf
    
    ticker = yf.Ticker(yf_symbol)
    hist = ticker.history(period='2d')
    
    if hist.empty:
        return None
    
    today_row = hist.iloc[-1]
    prev_row = hist.iloc[-2] if len(hist) > 1 else today_row
    
    current = float(today_row['Close'])
    prev_close = float(prev_row['Close'])
    change = current - prev_close
    change_pct = (change / prev_close) * 100 if prev_close else 0
    
    return {
        "current": current,
        "change_pct": change_pct,
        "change": change,
        "open": float(today_row['Open']),
        "high": float(today_row['High']),
        "low": float(today_row['Low']),
    }


def _get_us_index_alpha_vantage(index_code: str):
    import requests
    
    func_map = {
        'SPX': 'SP500',
        'IXIC': 'NASDAQ',
    }
    
    func = func_map.get(index_code)
    if not func:
        return None
    
    url = f"https://www.alphavantage.co/query?function={func}&apikey=demo"
    
    response = requests.get(url, timeout=15)
    if response.status_code != 200:
        return None
    
    data = response.json()
    
    if f"{func} Index" not in data:
        return None
    
    index_data = data[f"{func} Index"]
    
    current = float(index_data['02. index'])
    prev_close = float(index_data.get('03. previous close', current))
    change = current - prev_close
    change_pct = (change / prev_close) * 100 if prev_close else 0
    
    return {
        "current": current,
        "change_pct": change_pct,
        "change": change,
        "open": None,
        "high": None,
        "low": None,
    }


def generate_report(stocks_results: List[Dict[str, Any]], 
                    indices_results: List[Dict[str, Any]],
                    errors: List[str]) -> str:
    today = datetime.now().strftime('%Y-%m-%d')
    
    report = f"# 股票行情日报\n\n"
    report += f"**生成时间**: {today}\n\n"
    
    all_failed = all(stock.get('error') for stock in stocks_results) and not indices_results
    
    if all_failed:
        report += "**今日数据获取完全失败**\n\n"
        report += "**错误摘要**: 所有数据源均无法获取数据，可能是网络问题或 API 限流。\n\n"
    
    report += "---\n\n"
    report += "## 个股行情\n\n"
    
    for stock in stocks_results:
        report += f"### {stock['name']} ({stock['code']})\n\n"
        
        if stock.get('error'):
            report += f"❌ **数据获取失败**: {stock['error']}\n\n"
            continue
        
        report += f"- **当前价格**: {stock['price']:.2f} USD" if stock['market'] == 'us' else f"- **当前价格**: {stock['price']:.2f} 元\n"
        
        if stock['change_pct'] is not None:
            report += f"- **昨日涨跌幅**: {stock['change_pct']:+.2f}%\n"
        else:
            report += f"- **昨日涨跌幅**: 无法计算\n"
        
        report += f"- **近一周趋势**: {stock['weekly_trend']}\n\n"
        
        if stock.get('abnormal_analysis'):
            report += stock['abnormal_analysis'] + "\n\n"
    
    report += "---\n\n"
    report += "## 大盘概况（美股）\n\n"
    
    if indices_results:
        for idx in indices_results:
            report += f"### {idx['name']} ({idx['code']})\n\n"
            report += f"- **当前点位**: {idx['current']:.2f}\n"
            if idx['change_pct'] is not None:
                report += f"- **涨跌幅**: {idx['change_pct']:+.2f}%\n"
            else:
                report += f"- **涨跌幅**: 无法计算\n"
            if idx['change'] is not None:
                report += f"- **涨跌点数**: {idx['change']:+.2f}\n"
            if idx.get('open'):
                report += f"- **开盘**: {idx['open']:.2f}\n"
            if idx.get('high') and idx.get('low'):
                report += f"- **高低**: {idx['low']:.2f} - {idx['high']:.2f}\n"
            report += "\n"
        
        spx = next((i for i in indices_results if i['code'] == 'SPX'), None)
        ndx = next((i for i in indices_results if i['code'] == 'IXIC'), None)
        
        if spx and ndx and spx['change_pct'] is not None and ndx['change_pct'] is not None:
            report += "### 今日概况\n\n"
            report += f"标普500指数{'上涨' if spx['change_pct'] > 0 else '下跌'} {abs(spx['change_pct']):.2f}%，"
            report += f"纳斯达克综合指数{'上涨' if ndx['change_pct'] > 0 else '下跌'} {abs(ndx['change_pct']):.2f}%。"
            
            if spx['change_pct'] > 0 and ndx['change_pct'] > 0:
                report += "市场整体情绪偏乐观。\n\n"
            elif spx['change_pct'] < 0 and ndx['change_pct'] < 0:
                report += "市场整体情绪偏悲观。\n\n"
            else:
                report += "市场表现分化。\n\n"
        elif spx or ndx:
            report += "### 今日概况\n\n"
            report += "部分指数数据不完整，无法进行综合判断。\n\n"
    else:
        report += "❌ 未能获取大盘数据\n\n"
    
    if errors:
        report += "---\n\n"
        report += "## 错误汇总\n\n"
        for error in errors:
            report += f"- {error}\n"
    
    return report


def main():
    global pd
    try:
        import pandas as pd
    except ImportError:
        logging.error("pandas 未安装")
        return
    
    results = []
    errors = []
    
    for stock in STOCKS_TO_QUERY:
        result = {
            "name": stock["name"],
            "code": stock["code"],
            "market": stock["market"],
        }
        
        logging.info(f"正在查询 {stock['name']} ({stock['code']})...")
        
        df, df_error = get_stock_data(
            stock["code"], 
            market=stock["market"], 
            exchange=stock.get("exchange"),
            days=30
        )
        
        if df_error:
            result["error"] = df_error
            results.append(result)
            errors.append(f"{stock['name']} ({stock['code']}): {df_error}")
            continue
        
        quote, quote_error = get_realtime_quote(
            stock["code"], 
            market=stock["market"],
            exchange=stock.get("exchange")
        )
        
        if quote_error:
            if df is not None and not df.empty:
                last_row = df.iloc[-1]
                result["price"] = float(last_row['close'])
                if len(df) > 1:
                    prev_row = df.iloc[-2]
                    result["change_pct"] = ((last_row['close'] - prev_row['close']) / prev_row['close']) * 100
                else:
                    result["change_pct"] = 0
            else:
                result["error"] = quote_error
                results.append(result)
                errors.append(f"{stock['name']} ({stock['code']}): {quote_error}")
                continue
        else:
            result["price"] = quote["price"]
            result["change_pct"] = quote["change_pct"]
        
        result["weekly_trend"] = calculate_weekly_trend(df)
        
        abnormal_analysis = analyze_abnormal_movement(stock["name"], result["change_pct"])
        if abnormal_analysis:
            result["abnormal_analysis"] = abnormal_analysis
        
        results.append(result)
        time.sleep(2)
    
    logging.info("正在获取大盘数据...")
    indices, index_errors = get_us_indices()
    errors.extend(index_errors)
    
    report = generate_report(results, indices, errors)
    
    date_str = datetime.now().strftime('%Y%m%d')
    report_path = f"/workspace/stock_report_{date_str}.md"
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"报告已保存到: {report_path}")
    print("\n" + "="*50)
    print(report)
    print("="*50)
    
    return results, indices, errors


if __name__ == "__main__":
    main()