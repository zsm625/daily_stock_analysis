#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
股票数据查询脚本（简化版）
查询比亚迪、特斯拉、谷歌的最新价格和昨日表现
"""

import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import pandas as pd
import yfinance as yf
import requests

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


STOCK_MAPPING = {
    '比亚迪': {'code': '002594.SZ', 'name': '比亚迪', 'currency': 'CNY'},
    '特斯拉': {'code': 'TSLA', 'name': '特斯拉', 'currency': 'USD'},
    '谷歌': {'code': 'GOOGL', 'name': '谷歌', 'currency': 'USD'},
}


US_INDICES = {
    'SPX': ('^GSPC', '标普500指数'),
    'IXIC': ('^IXIC', '纳斯达克综合指数'),
    'DJI': ('^DJI', '道琼斯工业指数'),
}


def fetch_stock_data_with_retry(stock_code: str, max_retries: int = 3) -> Optional[pd.DataFrame]:
    """获取股票日线数据，带重试机制"""
    end_date = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=20)).strftime('%Y-%m-%d')
    
    for attempt in range(max_retries):
        try:
            df = yf.download(
                tickers=stock_code,
                start=start_date,
                end=end_date,
                progress=False,
                auto_adjust=True
            )
            
            if not df.empty:
                return df
            
            logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
            
        except Exception as e:
            logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
            
        if attempt < max_retries - 1:
            wait_time = 2 ** attempt
            logger.info(f"等待 {wait_time} 秒后重试...")
            time.sleep(wait_time)
    
    return None


def fetch_index_data(index_symbol: str, max_retries: int = 3) -> Optional[Dict]:
    """获取指数数据"""
    for attempt in range(max_retries):
        try:
            ticker = yf.Ticker(index_symbol)
            hist = ticker.history(period='2d')
            
            if hist.empty:
                logger.warning(f"第 {attempt + 1} 次尝试返回空数据")
                continue
            
            today = hist.iloc[-1]
            prev = hist.iloc[-2] if len(hist) > 1 else today
            
            return {
                'price': float(today['Close']),
                'prev_close': float(prev['Close']),
                'change': float(today['Close'] - prev['Close']),
                'change_pct': (float(today['Close'] - prev['Close']) / float(prev['Close'])) * 100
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
    first_close = recent.iloc[0]['Close']
    last_close = recent.iloc[-1]['Close']
    high = recent['High'].max()
    low = recent['Low'].min()
    avg_close = recent['Close'].mean()
    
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
        
        df = fetch_stock_data_with_retry(info['code'], max_retries=3)
        
        if df is None:
            stocks_data.append({
                'name': name,
                'code': info['code'],
                'error': "重试 3 次均失败，无法获取数据"
            })
            logger.error(f"{name} 数据获取失败")
            continue
        
        if len(df) < 2:
            stocks_data.append({
                'name': name,
                'code': info['code'],
                'error': "数据不足（少于2个交易日）"
            })
            logger.error(f"{name} 数据不足")
            continue
        
        yesterday = df.iloc[-2]
        today = df.iloc[-1]
        
        current_price = round(float(today['Close']), 2)
        
        prev_close = float(yesterday['Close'])
        yesterday_close = float(yesterday['Close'])
        day_before_yesterday = float(df.iloc[-3]['Close']) if len(df) > 2 else prev_close
        yesterday_change_pct = ((yesterday_close - day_before_yesterday) / day_before_yesterday) * 100
        yesterday_change_pct = round(yesterday_change_pct, 2)
        
        weekly_trend = analyze_weekly_trend(df)
        
        abnormal_analysis = None
        if abs(yesterday_change_pct) > 3:
            abnormal_analysis = analyze_abnormal_fluctuation(name, yesterday_change_pct)
        
        stocks_data.append({
            'name': name,
            'code': info['code'],
            'current_price': current_price,
            'yesterday_change_pct': yesterday_change_pct,
            'weekly_trend': weekly_trend,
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