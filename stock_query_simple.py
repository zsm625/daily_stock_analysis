#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票数据查询脚本 - 使用 Stooq 作为数据源
"""

import logging
import sys
import csv
from io import StringIO
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; DSA/1.0)",
    "Accept": "text/plain,text/csv,*/*",
}


def fetch_from_stooq(symbol: str, market: str = "us") -> Optional[Dict[str, Any]]:
    if market == "hk":
        stooq_symbol = f"{symbol.lower()}.hk"
    else:
        stooq_symbol = f"{symbol.lower()}.{market}"
    
    url = f"https://stooq.com/q/l/?s={stooq_symbol}&f=sd2t2ohlcvn"
    
    try:
        request = Request(url, headers=HEADERS)
        with urlopen(request, timeout=30) as response:
            payload = response.read().decode("utf-8", "ignore").strip()
    except (HTTPError, URLError, TimeoutError) as exc:
        logger.warning(f"Stooq 获取 {symbol} 失败: {exc}")
        return None
    
    if not payload or payload.upper().startswith("NO DATA"):
        logger.warning(f"Stooq 无法获取 {symbol} 的行情数据")
        return None
    
    try:
        reader = csv.reader(StringIO(payload))
        header = next(reader, None)
        if header is None:
            return None
        
        row = next(reader, None)
        if row is None:
            return None
        
        header_map = {h.strip().lower(): i for i, h in enumerate(header)}
        
        date = row[header_map['date']] if 'date' in header_map else ''
        time = row[header_map['time']] if 'time' in header_map else ''
        open_price = float(row[header_map['open']]) if 'open' in header_map else 0
        high = float(row[header_map['high']]) if 'high' in header_map else 0
        low = float(row[header_map['low']]) if 'low' in header_map else 0
        price = float(row[header_map['last']]) if 'last' in header_map else 0
        volume = int(float(row[header_map['volume']])) if 'volume' in header_map else 0
        name = row[header_map['name']] if 'name' in header_map else symbol
        
        return {
            'symbol': symbol,
            'name': name,
            'date': date,
            'time': time,
            'price': price,
            'open': open_price,
            'high': high,
            'low': low,
            'volume': volume,
        }
    except Exception as e:
        logger.warning(f"解析 Stooq 数据失败: {e}")
        return None


def fetch_history_from_stooq(symbol: str, market: str = "us", days: int = 10) -> Optional[List[Dict]]:
    if market == "hk":
        stooq_symbol = f"{symbol.lower()}.hk"
    else:
        stooq_symbol = f"{symbol.lower()}.{market}"
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days * 2)
    
    url = f"https://stooq.com/q/d/l/?s={stooq_symbol}&d1={start_date:%Y%m%d}&d2={end_date:%Y%m%d}&i=d"
    
    try:
        request = Request(url, headers=HEADERS)
        with urlopen(request, timeout=30) as response:
            payload = response.read().decode("utf-8", "ignore").strip()
    except (HTTPError, URLError, TimeoutError) as exc:
        logger.warning(f"Stooq 获取历史数据失败: {exc}")
        return None
    
    if not payload or payload.upper().startswith("NO DATA"):
        logger.warning(f"Stooq 无法获取 {symbol} 的历史数据")
        return None
    
    try:
        reader = csv.reader(StringIO(payload))
        header = next(reader, None)
        if header is None:
            return None
        
        header_tokens = [cell.strip().lower() for cell in header]
        if 'date' not in header_tokens or 'close' not in header_tokens:
            return None
        
        date_index = header_tokens.index("date")
        close_index = header_tokens.index("close")
        
        data = []
        prev_close = None
        for row in reader:
            if not row:
                continue
            date_text = row[date_index].strip() if len(row) > date_index else ""
            close_text = row[close_index].strip() if len(row) > close_index else ""
            if not date_text or not close_text:
                continue
            try:
                dt = datetime.strptime(date_text, "%Y-%m-%d")
                close_val = float(close_text)
            except Exception:
                continue
            
            pct_chg = None
            if prev_close is not None:
                pct_chg = ((close_val - prev_close) / prev_close) * 100
            
            data.append({
                'date': date_text,
                'close': close_val,
                'pct_chg': pct_chg,
            })
            prev_close = close_val
        
        return data
    except Exception as e:
        logger.warning(f"解析 Stooq 历史数据失败: {e}")
        return None


def fetch_stock_data(symbol: str, market: str = "us", max_retries: int = 3) -> Optional[Dict[str, Any]]:
    for attempt in range(max_retries):
        try:
            logger.info(f"正在获取 {symbol} ({market}) 数据 (尝试 {attempt + 1}/{max_retries})")
            
            realtime = fetch_from_stooq(symbol, market)
            history = fetch_history_from_stooq(symbol, market, days=10)
            
            if realtime is None and history is None:
                if attempt < max_retries - 1:
                    import time
                    time.sleep(3)
                    continue
                return None
            
            prev_close = None
            if history and len(history) >= 2:
                prev_close = history[-2]['close']
            
            change = None
            change_percent = None
            if realtime and prev_close and prev_close > 0:
                change = realtime['price'] - prev_close
                change_percent = (change / prev_close) * 100
            
            currency = "HKD" if market == "hk" else "USD"
            
            return {
                'ticker': symbol,
                'name': realtime['name'] if realtime else symbol,
                'currency': currency,
                'current_price': realtime['price'] if realtime else (history[-1]['close'] if history else 0),
                'prev_close': prev_close,
                'change': change,
                'change_percent': change_percent,
                'open': realtime['open'] if realtime else None,
                'high': realtime['high'] if realtime else None,
                'low': realtime['low'] if realtime else None,
                'volume': realtime['volume'] if realtime else None,
                'daily_data': history or [],
            }
        except Exception as e:
            logger.warning(f"获取 {symbol} 数据失败 (尝试 {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                import time
                time.sleep(3)
    return None


def fetch_index_data(index_code: str, index_name: str, max_retries: int = 3) -> Optional[Dict[str, Any]]:
    for attempt in range(max_retries):
        try:
            logger.info(f"正在获取 {index_name} ({index_code}) 数据 (尝试 {attempt + 1}/{max_retries})")
            
            stooq_symbol = index_code.lstrip('^').lower() + ".us"
            url = f"https://stooq.com/q/l/?s={stooq_symbol}&f=sd2t2ohlcvn"
            
            request = Request(url, headers=HEADERS)
            with urlopen(request, timeout=30) as response:
                payload = response.read().decode("utf-8", "ignore").strip()
            
            if not payload or payload.upper().startswith("NO DATA"):
                if attempt < max_retries - 1:
                    import time
                    time.sleep(3)
                    continue
                return None
            
            reader = csv.reader(StringIO(payload))
            header = next(reader, None)
            if header is None:
                if attempt < max_retries - 1:
                    import time
                    time.sleep(3)
                    continue
                return None
            
            row = next(reader, None)
            if row is None:
                if attempt < max_retries - 1:
                    import time
                    time.sleep(3)
                    continue
                return None
            
            header_map = {h.strip().lower(): i for i, h in enumerate(header)}
            price = float(row[header_map['last']]) if 'last' in header_map else 0
            
            history_url = f"https://stooq.com/q/d/l/?s={stooq_symbol}&i=d"
            request2 = Request(history_url, headers=HEADERS)
            with urlopen(request2, timeout=30) as response2:
                history_payload = response2.read().decode("utf-8", "ignore").strip()
            
            prev_close = price
            if history_payload and not history_payload.upper().startswith("NO DATA"):
                history_reader = csv.reader(StringIO(history_payload))
                history_header = next(history_reader, None)
                if history_header:
                    hh_tokens = [cell.strip().lower() for cell in history_header]
                    if 'date' in hh_tokens and 'close' in hh_tokens:
                        date_idx = hh_tokens.index("date")
                        close_idx = hh_tokens.index("close")
                        rows = []
                        for r in history_reader:
                            if len(r) > close_idx:
                                try:
                                    rows.append(float(r[close_idx]))
                                except ValueError:
                                    pass
                        if len(rows) >= 2:
                            prev_close = rows[-2]
            
            change = price - prev_close
            change_pct = (change / prev_close) * 100 if prev_close > 0 else 0
            
            return {
                'code': index_code,
                'name': index_name,
                'current': price,
                'prev_close': prev_close,
                'change': change,
                'change_pct': change_pct,
            }
        except Exception as e:
            logger.warning(f"获取 {index_name} 数据失败 (尝试 {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                import time
                time.sleep(3)
    return None


def analyze_weekly_trend(daily_data: List[Dict]) -> str:
    if len(daily_data) < 5:
        return "数据不足"
    
    recent_data = daily_data[-5:]
    prices = [d['close'] for d in recent_data]
    changes = [d['pct_chg'] for d in recent_data if d['pct_chg'] is not None]
    
    if not prices or len(prices) < 2:
        return "数据不足"
    
    start_price = prices[0]
    end_price = prices[-1]
    trend_pct = ((end_price - start_price) / start_price) * 100
    
    volatility = sum(abs(c) for c in changes) / len(changes) if changes else 0
    
    if trend_pct > 3:
        return "上涨"
    elif trend_pct < -3:
        return "下跌"
    elif volatility > 2:
        return "震荡"
    else:
        return "震荡"


def analyze_abnormal_fluctuation(stock_name: str, change_percent: float) -> Optional[str]:
    if change_percent is None or abs(change_percent) <= 3:
        return None
    
    if change_percent > 0:
        direction = "上涨"
    else:
        direction = "下跌"
    
    analysis = f"⚠️ 异常波动：{stock_name} 单日{direction}{abs(change_percent):.2f}%\n\n"
    
    if stock_name in ["比亚迪", "BYD"] or "BYD" in stock_name.upper():
        if change_percent > 3:
            analysis += "可能原因分析：\n"
            analysis += "- 新能源汽车销量数据超预期\n"
            analysis += "- 电池技术突破或产业链利好\n"
            analysis += "- 海外市场拓展进展\n"
            analysis += "- 政策支持新能源汽车发展\n"
        else:
            analysis += "可能原因分析：\n"
            analysis += "- 新能源汽车补贴退坡担忧\n"
            analysis += "- 市场竞争加剧，价格战影响\n"
            analysis += "- 原材料价格波动\n"
            analysis += "- 宏观经济环境影响消费需求\n"
    
    elif stock_name in ["特斯拉", "Tesla", "TSLA"] or "TSLA" in stock_name.upper():
        if change_percent > 3:
            analysis += "可能原因分析：\n"
            analysis += "- 新车交付量超预期\n"
            analysis += "- 人工智能/自动驾驶技术突破\n"
            analysis += "- 储能业务增长强劲\n"
            analysis += "- 降价促销刺激需求\n"
        else:
            analysis += "可能原因分析：\n"
            analysis += "- 交付量不及预期\n"
            analysis += "- 安全事故或召回事件\n"
            analysis += "- 利率上升影响高成长股估值\n"
            analysis += "- 竞争对手推出竞品车型\n"
    
    elif stock_name in ["谷歌", "Google", "GOOGL", "Alphabet"] or "GOOGL" in stock_name.upper():
        if change_percent > 3:
            analysis += "可能原因分析：\n"
            analysis += "- AI业务收入增长超预期\n"
            analysis += "- 云服务(GCP)业绩强劲\n"
            analysis += "- YouTube广告收入回升\n"
            analysis += "- 搜索市场份额保持领先\n"
        else:
            analysis += "可能原因分析：\n"
            analysis += "- AI竞争加剧(Bing、ChatGPT等)\n"
            analysis += "- 广告市场疲软\n"
            analysis += "- 反垄断监管压力\n"
            analysis += "- 云业务增速放缓\n"
    
    else:
        if change_percent > 3:
            analysis += "可能原因分析：\n"
            analysis += "- 公司发布超预期财报\n"
            analysis += "- 重大利好消息（并购、合作等）\n"
            analysis += "- 行业整体上涨带动\n"
            analysis += "- 资金流入推动股价\n"
        else:
            analysis += "可能原因分析：\n"
            analysis += "- 公司财报不及预期\n"
            analysis += "- 重大利空消息\n"
            analysis += "- 行业整体下跌拖累\n"
            analysis += "- 获利盘抛售\n"
    
    return analysis


def generate_report(stocks: List[Dict], indices: Optional[List[Dict]], failures: List[Dict]) -> str:
    today = datetime.now().strftime("%Y年%m月%d日")
    report = f"# 股票行情日报\n\n**日期**: {today}\n\n"
    
    report += "---\n\n"
    report += "## 个股行情\n\n"
    
    for stock in stocks:
        report += f"### {stock['name']} ({stock['ticker']})\n\n"
        report += f"- **当前价格**: {stock['currency']} {stock['current_price']:.2f}\n"
        if stock['change_percent'] is not None:
            report += f"- **昨日涨跌幅**: {stock['change_percent']:+.2f}%\n"
        else:
            report += f"- **昨日涨跌幅**: 数据不足\n"
        report += f"- **近一周趋势**: {stock['weekly_trend']}\n"
        
        if stock.get('abnormal_analysis'):
            report += f"\n{stock['abnormal_analysis']}\n"
        
        report += "\n---\n\n"
    
    if indices:
        report += "## 今日大盘概况\n\n"
        for idx in indices:
            report += f"### {idx['name']}\n\n"
            report += f"- **当前点位**: {idx['current']:.2f}\n"
            report += f"- **涨跌幅**: {idx['change_pct']:+.2f}%\n"
            report += f"- **涨跌点数**: {idx['change']:+.2f}\n"
            report += "\n"
    
    if failures:
        report += "## 获取失败的标的\n\n"
        for fail in failures:
            report += f"- **{fail['name']} ({fail['code']})**: {fail['reason']}\n"
    
    if not stocks and not indices:
        report += "## 今日数据获取完全失败\n\n"
        if failures:
            report += "**错误摘要**:\n"
            for fail in failures:
                report += f"- {fail['name']} ({fail['code']}): {fail['reason']}\n"
    
    return report


def main():
    stocks_config = [
        {'name': '比亚迪', 'symbol': '01211', 'market': 'hk', 'currency': 'HKD'},
        {'name': '特斯拉', 'symbol': 'TSLA', 'market': 'us', 'currency': 'USD'},
        {'name': '谷歌', 'symbol': 'GOOGL', 'market': 'us', 'currency': 'USD'},
    ]
    
    indices_config = [
        {'code': '^GSPC', 'name': '标普500指数'},
        {'code': '^IXIC', 'name': '纳斯达克综合指数'},
    ]
    
    stocks_result = []
    failures = []
    
    for config in stocks_config:
        logger.info(f"正在获取 {config['name']} ({config['symbol']}) 的数据...")
        
        data = fetch_stock_data(config['symbol'], config['market'])
        
        if data is None:
            failures.append({
                'name': config['name'],
                'code': config['symbol'],
                'reason': '数据获取失败（已重试3次）',
            })
            continue
        
        weekly_trend = analyze_weekly_trend(data['daily_data'])
        
        abnormal_analysis = None
        if data.get('change_percent') is not None:
            abnormal_analysis = analyze_abnormal_fluctuation(
                config['name'], data['change_percent']
            )
        
        stocks_result.append({
            'name': config['name'],
            'ticker': config['symbol'],
            'current_price': data['current_price'],
            'change_percent': data['change_percent'],
            'weekly_trend': weekly_trend,
            'currency': data.get('currency', config['currency']),
            'abnormal_analysis': abnormal_analysis,
        })
    
    logger.info("正在获取大盘指数数据...")
    indices_result = []
    for config in indices_config:
        data = fetch_index_data(config['code'], config['name'])
        if data is not None:
            indices_result.append(data)
    
    report = generate_report(stocks_result, indices_result, failures)
    
    today_str = datetime.now().strftime("%Y%m%d")
    report_path = f"/workspace/stock_report_{today_str}.md"
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"报告已保存到: {report_path}")
    print("\n" + "="*60)
    print(report)


if __name__ == "__main__":
    main()