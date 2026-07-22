#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
股票数据查询脚本（备用数据源版）
使用 Stooq API 和腾讯 API 获取数据
"""

import logging
import time
import csv
import json
from datetime import datetime, timedelta
from io import StringIO
from typing import Dict, List, Optional
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


STOCK_MAPPING = {
    '比亚迪': {'code': '002594.SZ', 'name': '比亚迪', 'currency': 'CNY', 'type': 'cn'},
    '特斯拉': {'code': 'TSLA', 'name': '特斯拉', 'currency': 'USD', 'type': 'us'},
    '谷歌': {'code': 'GOOGL', 'name': '谷歌', 'currency': 'USD', 'type': 'us'},
}


US_INDICES = {
    'SPX': ('^GSPC', '标普500指数'),
    'IXIC': ('^IXIC', '纳斯达克综合指数'),
    'DJI': ('^DJI', '道琼斯工业指数'),
}


HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/plain,text/csv,*/*',
}


def fetch_stooq_data(symbol: str, max_retries: int = 3) -> Optional[Dict]:
    """使用 Stooq API 获取股票数据"""
    stooq_symbol = f"{symbol.lower()}.us"
    
    for attempt in range(max_retries):
        try:
            url = f"https://stooq.com/q/l/?s={stooq_symbol}"
            request = Request(url, headers=HEADERS)
            
            with urlopen(request, timeout=15) as response:
                payload = response.read().decode("utf-8", "ignore").strip()
            
            if not payload or payload.upper().startswith("NO DATA"):
                logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
                continue
            
            reader = csv.reader(StringIO(payload))
            first_row = next(reader, None)
            if first_row is None:
                continue
            
            normalized_first_row = [cell.strip() for cell in first_row]
            header_tokens = {cell.lower() for cell in normalized_first_row if cell}
            has_header = 'open' in header_tokens and 'close' in header_tokens
            row = next(reader, None) if has_header else first_row
            
            if row is None:
                continue
            
            normalized_row = [cell.strip() for cell in row]
            while normalized_row and normalized_row[-1] == '':
                normalized_row.pop()
            
            if len(normalized_row) >= 8:
                open_index, high_index, low_index, price_index, volume_index = 3, 4, 5, 6, 7
            elif len(normalized_row) >= 7:
                open_index, high_index, low_index, price_index, volume_index = 2, 3, 4, 5, 6
            else:
                continue
            
            return {
                'price': float(normalized_row[price_index]),
                'open': float(normalized_row[open_index]),
                'high': float(normalized_row[high_index]),
                'low': float(normalized_row[low_index]),
                'volume': int(float(normalized_row[volume_index])),
            }
            
        except Exception as e:
            logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            wait_time = 2 ** attempt
            time.sleep(wait_time)
    
    return None


def fetch_stooq_history(symbol: str, days: int = 10, max_retries: int = 3) -> Optional[pd.DataFrame]:
    """使用 Stooq API 获取历史数据"""
    stooq_symbol = f"{symbol.lower()}.us"
    
    for attempt in range(max_retries):
        try:
            url = f"https://stooq.com/q/d/l/?s={stooq_symbol}&i=d&c=0"
            
            with urlopen(Request(url, headers=HEADERS), timeout=15) as response:
                payload = response.read().decode("utf-8", "ignore").strip()
            
            if not payload or payload.upper().startswith("NO DATA"):
                logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
                continue
            
            df = pd.read_csv(StringIO(payload))
            
            if df.empty:
                continue
            
            df = df.rename(columns={
                'Date': 'date',
                'Open': 'open',
                'High': 'high',
                'Low': 'low',
                'Close': 'close',
                'Volume': 'volume'
            })
            
            df['date'] = pd.to_datetime(df['date'])
            df = df.sort_values('date', ascending=True)
            
            return df
            
        except Exception as e:
            logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            wait_time = 2 ** attempt
            time.sleep(wait_time)
    
    return None


def fetch_tencent_stock(stock_code: str, max_retries: int = 3) -> Optional[Dict]:
    """使用腾讯 API 获取 A 股数据"""
    code = stock_code.replace('.SZ', '').replace('.SS', '')
    
    if code.startswith('6') or code.startswith('5') or code.startswith('9'):
        symbol = f"sh{code}"
    else:
        symbol = f"sz{code}"
    
    for attempt in range(max_retries):
        try:
            url = f"https://qt.gtimg.cn/q={symbol}"
            
            with urlopen(Request(url, headers=HEADERS), timeout=10) as response:
                payload = response.read().decode("gbk", "ignore").strip()
            
            if not payload or 'v_sz' not in payload:
                logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
                continue
            
            data = payload.split('~')
            
            if len(data) < 30:
                continue
            
            return {
                'name': data[1],
                'price': float(data[3]),
                'open': float(data[5]),
                'high': float(data[4]),
                'low': float(data[6]),
                'prev_close': float(data[2]),
                'volume': int(data[8]),
                'change_pct': float(data[32])
            }
            
        except Exception as e:
            logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            wait_time = 2 ** attempt
            time.sleep(wait_time)
    
    return None


def fetch_tencent_history(stock_code: str, days: int = 10, max_retries: int = 3) -> Optional[pd.DataFrame]:
    """使用腾讯 API 获取 A 股历史数据"""
    code = stock_code.replace('.SZ', '').replace('.SS', '')
    
    if code.startswith('6') or code.startswith('5') or code.startswith('9'):
        symbol = f"sh{code}"
    else:
        symbol = f"sz{code}"
    
    for attempt in range(max_retries):
        try:
            url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={symbol},day,,{days * 2},qfq"
            
            with urlopen(Request(url, headers=HEADERS), timeout=15) as response:
                payload = response.read().decode("utf-8", "ignore").strip()
            
            if not payload:
                logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
                continue
            
            data = json.loads(payload)
            
            if not data.get('data') or not data['data'].get(symbol):
                continue
            
            rows = data['data'][symbol].get('qfqday', [])
            
            if not rows:
                continue
            
            df = pd.DataFrame([{
                'date': row[0],
                'open': float(row[1]),
                'close': float(row[2]),
                'high': float(row[3]),
                'low': float(row[4]),
                'volume': float(row[5]) * 100,
            } for row in rows])
            
            df['date'] = pd.to_datetime(df['date'])
            df = df.sort_values('date', ascending=True)
            
            return df
            
        except Exception as e:
            logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            wait_time = 2 ** attempt
            time.sleep(wait_time)
    
    return None


def fetch_index_data(index_symbol: str, max_retries: int = 3) -> Optional[Dict]:
    """获取指数数据"""
    for attempt in range(max_retries):
        try:
            if index_symbol == '^GSPC':
                url = "https://finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/^GSPC?symbol=^GSPC"
            elif index_symbol == '^IXIC':
                url = "https://finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/^IXIC?symbol=^IXIC"
            elif index_symbol == '^DJI':
                url = "https://finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/^DJI?symbol=^DJI"
            else:
                continue
            
            with urlopen(Request(url, headers=HEADERS), timeout=15) as response:
                data = json.loads(response.read().decode('utf-8'))
            
            if not data.get('timeseries') or not data['timeseries'].get('result'):
                logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
                continue
            
            quotes = data['timeseries']['result'][0].get('indicators', {}).get('quote', [])
            
            if not quotes:
                continue
            
            quote = quotes[0]
            close_prices = quote.get('close', [])
            
            if len(close_prices) < 2:
                continue
            
            price = close_prices[-1]
            prev_close = close_prices[-2]
            
            return {
                'price': float(price),
                'prev_close': float(prev_close),
                'change': float(price - prev_close),
                'change_pct': ((price - prev_close) / prev_close) * 100
            }
            
        except Exception as e:
            logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            wait_time = 2 ** attempt
            time.sleep(wait_time)
    
    return None


def analyze_weekly_trend(df: pd.DataFrame) -> str:
    """分析近一周趋势"""
    if len(df) < 5:
        return "数据不足"
    
    recent = df.tail(5)
    first_close = recent.iloc[0]['close']
    last_close = recent.iloc[-1]['close']
    high = recent['high'].max()
    low = recent['low'].min()
    avg_close = recent['close'].mean()
    
    change_pct = (last_close - first_close) / first_close * 100
    volatility = (high - low) / avg_close * 100
    
    if change_pct > 3:
        return "上涨"
    elif change_pct < -3:
        return "下跌"
    elif volatility > 8:
        return "震荡"
    else:
        return "横盘"


def analyze_abnormal_fluctuation(stock_name: str, change_pct: float) -> Optional[str]:
    """分析异常波动原因"""
    abs_change = abs(change_pct)
    if abs_change <= 3:
        return None
    
    analysis = f"⚠️ 异常波动（{change_pct:.2f}%）\n\n可能原因分析：\n"
    
    if stock_name in ["比亚迪"]:
        analysis += "- **行业趋势**：新能源汽车市场竞争加剧，特斯拉降价压力持续\n"
        analysis += "- **产品周期**：近期发布的新款车型市场反馈待观察\n"
        analysis += "- **政策影响**：国内新能源车补贴退坡政策影响利润预期\n"
        
    elif stock_name in ["特斯拉"]:
        analysis += "- **财报影响**：市场关注毛利率变化和FSD进展\n"
        analysis += "- **产品发布**：Cybertruck交付进展及新车型计划\n"
        analysis += "- **行业趋势**：全球电动车市场增速放缓，价格战持续\n"
        
    elif stock_name in ["谷歌"]:
        analysis += "- **AI竞争**：与微软在AI领域的竞争加剧\n"
        analysis += "- **监管压力**：反垄断调查持续影响市场情绪\n"
        analysis += "- **云业务**：云计算业务增速不及预期\n"
        
    else:
        analysis += "- **市场整体情绪**：大盘波动带动个股\n"
        
    return analysis


def generate_report(stocks_data: List[Dict], indices_data: List[Dict], date_str: str) -> str:
    """生成报告文本"""
    report = f"# 股票行情日报 {date_str}\n\n"
    
    for stock in stocks_data:
        report += f"## {stock['name']} ({stock['code']})\n\n"
        
        if stock.get('error'):
            report += f"- **数据获取失败**: {stock['error']}\n\n"
            continue
            
        report += f"- **当前价格**: {stock['current_price']} {stock['currency']}\n"
        report += f"- **昨日涨跌幅**: {stock['yesterday_change_pct']:.2f}%\n"
        report += f"- **近一周趋势**: {stock['weekly_trend']}\n\n"
        
        if stock.get('abnormal_analysis'):
            report += stock['abnormal_analysis'] + "\n\n"
    
    report += "## 📊 今日大盘概况\n\n"
    
    if indices_data:
        for index in indices_data:
            report += f"- **{index['name']}**: {index['price']:.2f} 点，{index['change_pct']:.2f}%\n"
    else:
        report += "- **数据获取失败**: 无法获取美股指数数据\n"
    
    report += "\n---\n"
    report += "*报告生成时间: " + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + "*"
    
    return report


def main():
    date_str = datetime.now().strftime('%Y%m%d')
    report_file = f'/workspace/stock_report_{date_str}.md'
    
    stocks_data = []
    all_failed = True
    
    for name, info in STOCK_MAPPING.items():
        logger.info(f"正在获取 {name} ({info['code']}) 的数据...")
        
        current_price = None
        yesterday_change_pct = None
        weekly_trend = None
        abnormal_analysis = None
        
        if info['type'] == 'cn':
            quote = fetch_tencent_stock(info['code'], max_retries=3)
            df = fetch_tencent_history(info['code'], days=10, max_retries=3)
        else:
            quote = fetch_stooq_data(info['code'], max_retries=3)
            df = fetch_stooq_history(info['code'], days=10, max_retries=3)
        
        if quote:
            current_price = round(quote['price'], 2)
            
            if 'change_pct' in quote:
                yesterday_change_pct = round(quote['change_pct'], 2)
        
        if df is not None and len(df) >= 3:
            day_before_yesterday = float(df.iloc[-3]['close'])
            yesterday_close = float(df.iloc[-2]['close'])
            
            if yesterday_change_pct is None:
                yesterday_change_pct = ((yesterday_close - day_before_yesterday) / day_before_yesterday) * 100
                yesterday_change_pct = round(yesterday_change_pct, 2)
            
            weekly_trend = analyze_weekly_trend(df)
            
            if abs(yesterday_change_pct) > 3:
                abnormal_analysis = analyze_abnormal_fluctuation(name, yesterday_change_pct)
        
        if current_price is None:
            stocks_data.append({
                'name': name,
                'code': info['code'],
                'error': "重试 3 次均失败，无法获取数据（API 限流或网络问题）"
            })
            logger.error(f"{name} 数据获取失败")
            continue
        
        stocks_data.append({
            'name': name,
            'code': info['code'],
            'current_price': current_price,
            'yesterday_change_pct': yesterday_change_pct or 0,
            'weekly_trend': weekly_trend or '数据不足',
            'currency': info['currency'],
            'abnormal_analysis': abnormal_analysis
        })
        
        all_failed = False
        logger.info(f"成功获取 {name} 的数据")
    
    indices_data = []
    for code, (symbol, name) in US_INDICES.items():
        logger.info(f"正在获取 {name} ({symbol}) 的数据...")
        
        data = fetch_index_data(symbol, max_retries=3)
        
        if data:
            indices_data.append({
                'code': code,
                'symbol': symbol,
                'name': name,
                **data
            })
            logger.info(f"成功获取 {name} 的数据")
        else:
            logger.error(f"{name} 数据获取失败")
    
    if all_failed:
        report = f"# 股票行情日报 {date_str}\n\n"
        report += "## 今日数据获取完全失败\n\n"
        report += "错误摘要：\n"
        for stock in stocks_data:
            report += f"- {stock['name']} ({stock['code']}): {stock['error']}\n"
        report += "\n- 美股指数：无法获取\n"
    else:
        report = generate_report(stocks_data, indices_data, date_str)
    
    try:
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report)
        logger.info(f"报告已成功保存到: {report_file}")
    except Exception as e:
        logger.error(f"保存报告失败: {e}")
    
    print("\n" + "="*60)
    print(report)
    print("="*60)


if __name__ == '__main__':
    main()