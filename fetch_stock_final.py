#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
股票数据查询脚本（最终版）
使用多种数据源获取数据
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
            time.sleep(2 ** attempt)
    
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
            time.sleep(2 ** attempt)
    
    return None


def fetch_sina_us_stock(symbol: str, max_retries: int = 3) -> Optional[Dict]:
    """使用新浪财经 API 获取美股数据"""
    for attempt in range(max_retries):
        try:
            url = f"https://hq.sinajs.cn/list={symbol}"
            
            with urlopen(Request(url, headers=HEADERS), timeout=10) as response:
                payload = response.read().decode("gbk", "ignore").strip()
            
            if not payload or 'var hq_str_' not in payload:
                logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
                continue
            
            data = payload.split('=')[1].strip('"').split(',')
            
            if len(data) < 10:
                continue
            
            return {
                'name': data[0],
                'price': float(data[1]),
                'open': float(data[2]),
                'high': float(data[4]),
                'low': float(data[5]),
                'prev_close': float(data[3]),
                'volume': int(data[8]),
                'change_pct': float(data[10])
            }
            
        except Exception as e:
            logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            time.sleep(2 ** attempt)
    
    return None


def fetch_sina_us_history(symbol: str, days: int = 10, max_retries: int = 3) -> Optional[pd.DataFrame]:
    """使用新浪财经 API 获取美股历史数据"""
    for attempt in range(max_retries):
        try:
            end_date = datetime.now().strftime('%Y-%m-%d')
            start_date = (datetime.now() - timedelta(days=days * 3)).strftime('%Y-%m-%d')
            
            url = f"https://finance.sina.com.cn/stock/usstock/history/{symbol}.json?start={start_date}&end={end_date}"
            
            with urlopen(Request(url, headers=HEADERS), timeout=15) as response:
                payload = response.read().decode("utf-8", "ignore").strip()
            
            if not payload:
                logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
                continue
            
            data = json.loads(payload)
            
            if not data.get('data'):
                continue
            
            rows = data['data']
            
            df = pd.DataFrame([{
                'date': row['date'],
                'open': float(row['open']),
                'close': float(row['close']),
                'high': float(row['high']),
                'low': float(row['low']),
                'volume': float(row['volume']),
            } for row in rows])
            
            df['date'] = pd.to_datetime(df['date'])
            df = df.sort_values('date', ascending=True)
            
            return df
            
        except Exception as e:
            logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            time.sleep(2 ** attempt)
    
    return None


def fetch_sina_index(index_code: str, max_retries: int = 3) -> Optional[Dict]:
    """使用新浪财经获取指数数据"""
    sina_code_map = {
        '^GSPC': 'gb_$gspc',
        '^IXIC': 'gb_$ixic',
        '^DJI': 'gb_$dji',
    }
    
    sina_code = sina_code_map.get(index_code)
    if not sina_code:
        return None
    
    for attempt in range(max_retries):
        try:
            url = f"https://hq.sinajs.cn/list={sina_code}"
            
            with urlopen(Request(url, headers=HEADERS), timeout=10) as response:
                payload = response.read().decode("gbk", "ignore").strip()
            
            if not payload or 'var hq_str_' not in payload:
                logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
                continue
            
            data = payload.split('=')[1].strip('"').split(',')
            
            if len(data) < 6:
                continue
            
            price = float(data[1])
            prev_close = float(data[3])
            
            return {
                'price': price,
                'prev_close': prev_close,
                'change': price - prev_close,
                'change_pct': ((price - prev_close) / prev_close) * 100
            }
            
        except Exception as e:
            logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            time.sleep(2 ** attempt)
    
    return None


def fetch_cninfo_us_stock(symbol: str, max_retries: int = 3) -> Optional[Dict]:
    """使用巨潮资讯 API 获取美股数据"""
    for attempt in range(max_retries):
        try:
            url = f"https://webapi.cninfo.com.cn/api/usstock/p_stock2?symbol={symbol}"
            
            with urlopen(Request(url, headers=HEADERS), timeout=10) as response:
                payload = response.read().decode("utf-8", "ignore").strip()
            
            if not payload:
                logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
                continue
            
            data = json.loads(payload)
            
            if not data.get('data'):
                continue
            
            stock_data = data['data']
            
            return {
                'name': stock_data.get('securityname', ''),
                'price': float(stock_data.get('price', 0)),
                'open': float(stock_data.get('openprice', 0)),
                'high': float(stock_data.get('high', 0)),
                'low': float(stock_data.get('low', 0)),
                'prev_close': float(stock_data.get('lastclose', 0)),
                'volume': int(stock_data.get('volume', 0)),
                'change_pct': float(stock_data.get('change', 0))
            }
            
        except Exception as e:
            logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            time.sleep(2 ** attempt)
    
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
            quote = None
            df = None
            
            for fetcher_name, fetcher_func in [
                ('新浪', fetch_sina_us_stock),
                ('巨潮资讯', fetch_cninfo_us_stock),
            ]:
                logger.info(f"尝试 {fetcher_name} 获取 {name} 数据...")
                quote = fetcher_func(info['code'], max_retries=3)
                if quote:
                    logger.info(f"{fetcher_name} 获取成功")
                    break
            
            df = fetch_sina_us_history(info['code'], days=10, max_retries=3)
        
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
        
        data = fetch_sina_index(symbol, max_retries=3)
        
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