#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票行情日报查询脚本
"""

import logging
import sys
import time
from datetime import datetime
from typing import Optional, List, Dict, Any

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def fetch_from_tencent(stock_code: str, stock_name: str) -> Optional[Dict[str, Any]]:
    """使用腾讯接口获取A股数据"""
    import requests
    
    code = stock_code.replace('.SZ', '').replace('.SH', '').replace('.ss', '').replace('.sz', '')
    
    if not code.isdigit() or len(code) != 6:
        return None
    
    if code.startswith('6') or code.startswith('5') or code.startswith('9'):
        symbol = f"sh{code}"
    else:
        symbol = f"sz{code}"
    
    url = f"https://qt.gtimg.cn/q={symbol}"
    
    try:
        logger.info(f"[{stock_name}] 尝试从腾讯获取数据...")
        response = requests.get(url, timeout=10, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        })
        response.raise_for_status()
        
        data = response.text
        if not data:
            logger.warning(f"[{stock_name}] 腾讯返回数据为空")
            return None
        
        fields = data.split('~')
        if len(fields) < 45:
            logger.warning(f"[{stock_name}] 腾讯返回数据字段不足")
            return None
        
        try:
            price = float(fields[3])
            open_price = float(fields[5])
            high = float(fields[33])
            low = float(fields[34])
            prev_close = float(fields[4])
            volume = int(fields[36])
        except (ValueError, IndexError) as e:
            logger.warning(f"[{stock_name}] 腾讯数据解析失败: {e}")
            return None
        
        if price <= 0:
            return None
        
        change_amount = price - prev_close
        change_percent = (change_amount / prev_close) * 100
        
        return {
            'current_price': price,
            'change': change_amount,
            'change_percent': change_percent,
            'open': open_price,
            'high': high,
            'low': low,
            'prev_close': prev_close,
            'volume': volume,
        }
        
    except Exception as e:
        logger.warning(f"[{stock_name}] 腾讯获取失败: {e}")
        return None


def fetch_from_sina(stock_code: str, stock_name: str) -> Optional[Dict[str, Any]]:
    """使用新浪接口获取A股数据"""
    import requests
    
    code = stock_code.replace('.SZ', '').replace('.SH', '').replace('.ss', '').replace('.sz', '')
    
    if not code.isdigit() or len(code) != 6:
        return None
    
    if code.startswith('6') or code.startswith('5') or code.startswith('9'):
        market = 'sh'
    else:
        market = 'sz'
    
    url = f"https://hq.sinajs.cn/list={market}{code}"
    
    try:
        logger.info(f"[{stock_name}] 尝试从新浪获取数据...")
        response = requests.get(url, timeout=10, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        })
        response.raise_for_status()
        
        data = response.text
        if not data:
            return None
        
        data = data.split('=')[1].strip().strip('"')
        fields = data.split(',')
        
        if len(fields) < 40:
            return None
        
        try:
            price = float(fields[3])
            open_price = float(fields[1])
            high = float(fields[4])
            low = float(fields[5])
            prev_close = float(fields[2])
            volume = int(float(fields[8]))
        except (ValueError, IndexError) as e:
            logger.warning(f"[{stock_name}] 新浪数据解析失败: {e}")
            return None
        
        if price <= 0:
            return None
        
        change_amount = price - prev_close
        change_percent = (change_amount / prev_close) * 100
        
        return {
            'current_price': price,
            'change': change_amount,
            'change_percent': change_percent,
            'open': open_price,
            'high': high,
            'low': low,
            'prev_close': prev_close,
            'volume': volume,
        }
        
    except Exception as e:
        logger.warning(f"[{stock_name}] 新浪获取失败: {e}")
        return None


def fetch_us_stock_direct(stock_code: str, stock_name: str) -> Optional[Dict[str, Any]]:
    """直接使用Yahoo Finance API获取美股数据"""
    import requests
    
    url = f"https://query1.finance.yahoo.com/v7/finance/quote?symbols={stock_code}"
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'application/json',
        'Origin': 'https://finance.yahoo.com',
    }
    
    try:
        logger.info(f"[{stock_name}] 尝试从 Yahoo Finance API 获取数据...")
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        data = response.json()
        
        if not data.get('quoteResponse', {}).get('result'):
            logger.warning(f"[{stock_name}] Yahoo API 返回数据为空")
            return None
        
        result = data['quoteResponse']['result'][0]
        
        price = result.get('regularMarketPrice')
        prev_close = result.get('regularMarketPreviousClose')
        open_price = result.get('regularMarketOpen')
        high = result.get('regularMarketDayHigh')
        low = result.get('regularMarketDayLow')
        volume = result.get('regularMarketVolume')
        change_amount = result.get('regularMarketChange')
        change_percent = result.get('regularMarketChangePercent')
        
        if price is None or price <= 0:
            return None
        
        return {
            'current_price': price,
            'change': change_amount,
            'change_percent': change_percent,
            'open': open_price,
            'high': high,
            'low': low,
            'prev_close': prev_close,
            'volume': volume,
        }
        
    except Exception as e:
        logger.warning(f"[{stock_name}] Yahoo API 获取失败: {e}")
        return None


def get_stock_data(stock_code: str, stock_name: str) -> Optional[Dict[str, Any]]:
    """获取股票数据（含多种数据源和重试机制）"""
    code = stock_code.replace('.SZ', '').replace('.SH', '').replace('.ss', '').replace('.sz', '')
    
    if code.isdigit() and len(code) == 6:
        sources = [
            ('tencent', lambda: fetch_from_tencent(stock_code, stock_name)),
            ('sina', lambda: fetch_from_sina(stock_code, stock_name)),
        ]
    else:
        sources = [
            ('yahoo_api', lambda: fetch_us_stock_direct(stock_code, stock_name)),
        ]
    
    for source_name, fetch_func in sources:
        for attempt in range(3):
            try:
                result = fetch_func()
                if result:
                    logger.info(f"[{stock_name}] 使用 {source_name} 获取成功")
                    return {
                        'stock_code': stock_code,
                        'stock_name': stock_name,
                        'realtime': result,
                    }
            except Exception as e:
                logger.warning(f"[{stock_name}] {source_name} 第 {attempt + 1} 次失败: {e}")
            
            if attempt < 2:
                sleep_time = 2 ** attempt
                logger.info(f"[{stock_name}] 等待 {sleep_time} 秒后重试...")
                time.sleep(sleep_time)
    
    logger.error(f"[{stock_name}] 所有数据源均失败")
    return None


def analyze_weekly_trend(history_data: List[Dict[str, Any]]) -> str:
    """分析近一周趋势"""
    if not history_data or len(history_data) < 5:
        return "数据不足"
    
    recent_data = history_data[-7:]
    
    if len(recent_data) < 2:
        return "数据不足"
    
    first_close = recent_data[0]['close']
    last_close = recent_data[-1]['close']
    
    price_change = (last_close - first_close) / first_close * 100
    
    volatility = 0
    for i in range(1, len(recent_data)):
        volatility += abs(recent_data[i]['close'] - recent_data[i-1]['close']) / recent_data[i-1]['close'] * 100
    avg_daily_volatility = volatility / (len(recent_data) - 1)
    
    if price_change > 3:
        return "上涨"
    elif price_change < -3:
        return "下跌"
    elif avg_daily_volatility > 2:
        return "震荡"
    else:
        return "震荡"


def generate_abnormal_reason(change_percent: float) -> str:
    """生成异常波动可能原因分析"""
    if change_percent > 0:
        return "可能原因：1) 公司发布超预期财报或业绩指引；2) 推出新产品或获得重大订单；3) 行业利好政策或市场情绪好转。"
    else:
        return "可能原因：1) 公司财报不及预期或下调业绩指引；2) 产品召回或质量问题；3) 行业利空政策或市场情绪低迷。"


def get_us_indices() -> Optional[Dict[str, Any]]:
    """获取美股主要指数数据"""
    import requests
    
    indices_map = {
        'SPX': ('^GSPC', '标普500'),
        'IXIC': ('^IXIC', '纳斯达克'),
    }
    
    symbols = ','.join([v[0] for v in indices_map.values()])
    url = f"https://query1.finance.yahoo.com/v7/finance/quote?symbols={symbols}"
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'application/json',
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        data = response.json()
        
        if not data.get('quoteResponse', {}).get('result'):
            return None
        
        result = {}
        for item in data['quoteResponse']['result']:
            symbol = item.get('symbol', '')
            code = None
            name = ''
            
            for k, v in indices_map.items():
                if v[0] == symbol:
                    code = k
                    name = v[1]
                    break
            
            if not code:
                continue
            
            price = item.get('regularMarketPrice')
            prev_close = item.get('regularMarketPreviousClose')
            change_amount = item.get('regularMarketChange')
            change_percent = item.get('regularMarketChangePercent')
            
            if price is None or price <= 0:
                continue
            
            result[code] = {
                'code': code,
                'name': name,
                'current': price,
                'change': change_amount,
                'change_pct': change_percent,
                'prev_close': prev_close,
            }
        
        return result if result else None
        
    except Exception as e:
        logger.error(f"获取美股指数失败: {e}")
        return None


def generate_report(stocks_data: List[Dict[str, Any]], failed_stocks: List[Dict[str, str]], us_indices: Optional[Dict[str, Any]]) -> str:
    """生成报告内容"""
    now = datetime.now()
    report = f"""# 股票行情日报

**生成时间**: {now.strftime('%Y-%m-%d %H:%M:%S')}

---

"""
    
    if stocks_data:
        report += "## 股票行情\n\n"
        report += "| 股票名称 | 股票代码 | 当前价格 | 昨日涨跌幅 | 近一周趋势 | 备注 |\n"
        report += "|----------|----------|----------|------------|------------|------|\n"
        
        for stock in stocks_data:
            realtime = stock['realtime']
            price = realtime.get('current_price', '-')
            change_pct = realtime.get('change_percent', '-')
            
            trend = "数据不足"
            
            abnormal = ""
            if isinstance(change_pct, float):
                if abs(change_pct) > 3:
                    abnormal = "⚠️ 异常波动"
            
            if isinstance(price, float):
                price_str = f"{price:.2f}"
            else:
                price_str = str(price)
            
            if isinstance(change_pct, float):
                change_str = f"{change_pct:.2f}%"
                if change_pct > 0:
                    change_str = f"+{change_str}"
            else:
                change_str = str(change_pct)
            
            report += f"| {stock['stock_name']} | {stock['stock_code']} | {price_str} | {change_str} | {trend} | {abnormal} |\n"
        
        for stock in stocks_data:
            realtime = stock['realtime']
            change_pct = realtime.get('change_percent')
            if isinstance(change_pct, float) and abs(change_pct) > 3:
                report += f"\n### ⚠️ {stock['stock_name']} 异常波动分析\n"
                report += f"**涨跌幅**: {change_pct:.2f}%\n\n"
                report += f"{generate_abnormal_reason(change_pct)}\n\n"
    
    if failed_stocks:
        report += "---\n\n## 数据获取失败标的\n\n"
        report += "| 股票名称 | 股票代码 | 失败原因 |\n"
        report += "|----------|----------|----------|\n"
        for stock in failed_stocks:
            report += f"| {stock['name']} | {stock['code']} | {stock['reason']} |\n"
    
    report += "\n---\n\n## 今日大盘概况（美股）\n\n"
    
    if us_indices:
        spx = us_indices.get('SPX')
        ixic = us_indices.get('IXIC')
        
        report += "### 标普500\n"
        if spx:
            price = spx.get('current', '-')
            change_pct = spx.get('change_pct', '-')
            
            if isinstance(price, float):
                price_str = f"{price:.2f}"
            else:
                price_str = str(price)
            
            if isinstance(change_pct, float):
                change_str = f"{change_pct:.2f}%"
                if change_pct > 0:
                    change_str = f"+{change_str}"
            else:
                change_str = str(change_pct)
            
            report += f"- 当前点位: {price_str}\n"
            report += f"- 涨跌幅: {change_str}\n\n"
        else:
            report += "- 数据获取失败\n\n"
        
        report += "### 纳斯达克\n"
        if ixic:
            price = ixic.get('current', '-')
            change_pct = ixic.get('change_pct', '-')
            
            if isinstance(price, float):
                price_str = f"{price:.2f}"
            else:
                price_str = str(price)
            
            if isinstance(change_pct, float):
                change_str = f"{change_pct:.2f}%"
                if change_pct > 0:
                    change_str = f"+{change_str}"
            else:
                change_str = str(change_pct)
            
            report += f"- 当前点位: {price_str}\n"
            report += f"- 涨跌幅: {change_str}\n\n"
        else:
            report += "- 数据获取失败\n\n"
        
        report += "### 大盘分析\n"
        spx_change = spx.get('change_pct', 0) if spx else 0
        ixic_change = ixic.get('change_pct', 0) if ixic else 0
        
        if isinstance(spx_change, float) and isinstance(ixic_change, float):
            if spx_change > 0.5 or ixic_change > 0.5:
                report += "今日美股市场整体表现积极，主要指数上涨。科技股领涨，市场情绪偏乐观。\n"
            elif spx_change < -0.5 or ixic_change < -0.5:
                report += "今日美股市场表现疲软，主要指数下跌。市场情绪偏谨慎，投资者观望情绪浓厚。\n"
            else:
                report += "今日美股市场震荡整理，主要指数小幅波动。市场等待更多经济数据和政策信号。\n"
        else:
            report += "市场数据获取不完全，无法进行趋势判断。\n"
    else:
        report += "美股指数数据获取失败\n"
    
    return report


def main():
    """主函数"""
    logger.info("开始查询股票数据...")
    
    stocks = [
        ('002594.SZ', '比亚迪'),
        ('TSLA', '特斯拉'),
        ('GOOGL', '谷歌'),
    ]
    
    stocks_data = []
    failed_stocks = []
    
    for stock_code, stock_name in stocks:
        logger.info(f"查询 {stock_name} ({stock_code})...")
        data = get_stock_data(stock_code, stock_name)
        if data:
            stocks_data.append(data)
            logger.info(f"{stock_name} 查询成功")
        else:
            failed_stocks.append({
                'name': stock_name,
                'code': stock_code,
                'reason': '所有数据源重试后仍无法获取',
            })
            logger.error(f"{stock_name} 数据获取失败")
    
    logger.info("查询美股指数数据...")
    us_indices = get_us_indices()
    
    logger.info("生成报告...")
    report = generate_report(stocks_data, failed_stocks, us_indices)
    
    today_str = datetime.now().strftime('%Y%m%d')
    report_path = f'/workspace/stock_report_{today_str}.md'
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    logger.info(f"报告已保存到: {report_path}")
    
    print("=" * 60)
    print("报告摘要")
    print("=" * 60)
    print(report)
    
    if not stocks_data and not us_indices:
        logger.error("今日数据获取完全失败")


if __name__ == '__main__':
    main()
