#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import time
import csv
import json
import logging
from io import StringIO
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from datetime import datetime, timedelta
from typing import Dict, Any, Optional

sys.path.insert(0, '/workspace')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

STOCK_NAME_MAP = {
    "002594": "比亚迪",
    "TSLA": "特斯拉",
    "GOOGL": "谷歌A",
}


def retry_with_backoff(func, max_retries=3, backoff_factor=2):
    """带指数退避的重试装饰器"""
    def wrapper(*args, **kwargs):
        last_error = None
        for attempt in range(max_retries):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_error = e
                logger.warning(f"第 {attempt + 1}/{max_retries} 次尝试失败: {e}")
                if attempt < max_retries - 1:
                    wait_time = backoff_factor ** attempt
                    logger.info(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
        logger.error(f"已重试 {max_retries} 次，仍然失败: {last_error}")
        raise last_error
    return wrapper


def get_realtime_quote(stock_code: str) -> Optional[Dict[str, Any]]:
    """获取股票实时行情"""
    from src.services.stock_service import StockService
    service = StockService()
    return service.get_realtime_quote(stock_code)


def get_history_data(stock_code: str, days: int = 10) -> Dict[str, Any]:
    """获取股票历史数据"""
    from src.services.stock_service import StockService
    service = StockService()
    return service.get_history_data(stock_code, days=days)


def get_us_stock_from_sina(stock_code: str) -> Optional[Dict[str, Any]]:
    """从新浪财经获取美股数据"""
    symbol = stock_code.strip().upper()
    url = f"https://hq.sinajs.cn/list=gb_{symbol}"
    
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        },
    )
    
    try:
        with urlopen(request, timeout=30) as response:
            payload = response.read().decode("gbk", "ignore").strip()
        
        if not payload or "hq.sinajs.cn" in payload:
            return None
        
        data_str = payload.split('="')[1].split('";')[0] if '="' in payload else ""
        fields = data_str.split(',')
        
        if len(fields) < 5:
            return None
        
        try:
            current_price = float(fields[3])
            prev_close = float(fields[4])
            change = current_price - prev_close
            change_pct = (change / prev_close) * 100 if prev_close else 0
            
            return {
                'stock_code': symbol,
                'stock_name': fields[0] if fields[0] else STOCK_NAME_MAP.get(symbol, symbol),
                'current_price': current_price,
                'change': change,
                'change_percent': round(change_pct, 2),
                'prev_close': prev_close,
                'update_time': datetime.now().isoformat(),
            }
        except:
            return None
    except (HTTPError, URLError, TimeoutError) as exc:
        logger.warning(f"[新浪财经] 获取美股 {symbol} 失败: {exc}")
        return None


def get_us_stock_from_eastmoney(stock_code: str) -> Optional[Dict[str, Any]]:
    """从东方财富获取美股数据"""
    symbol = stock_code.strip().upper()
    url = f"https://push2.eastmoney.com/api/qt/stock/get?secid=106.{symbol}&fields=f57,f58,f116,f43,f44,f45,f46,f51,f168,f169,f170,f59,f55,f56,f54"
    
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        },
    )
    
    try:
        with urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
        
        if data.get('data'):
            d = data['data']
            current_price = float(d.get('f43', 0))
            prev_close = float(d.get('f57', 0))
            if prev_close == 0:
                prev_close = float(d.get('f116', current_price))
            
            change = current_price - prev_close
            change_pct = (change / prev_close) * 100 if prev_close else 0
            
            return {
                'stock_code': symbol,
                'stock_name': d.get('f58', STOCK_NAME_MAP.get(symbol, symbol)),
                'current_price': current_price,
                'change': change,
                'change_percent': round(change_pct, 2),
                'prev_close': prev_close,
                'update_time': datetime.now().isoformat(),
            }
        return None
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        logger.warning(f"[东方财富] 获取美股 {symbol} 失败: {exc}")
        return None


def get_us_indices_from_eastmoney() -> Optional[Dict[str, Any]]:
    """从东方财富获取美股指数"""
    indices = {
        'SPX': {'secid': '100.SPX', 'name': '标普500'},
        'IXIC': {'secid': '100.NDX', 'name': '纳斯达克'},
        'DJI': {'secid': '100.DJI', 'name': '道琼斯'},
    }
    
    result = {}
    url = f"https://push2.eastmoney.com/api/qt/stock/get?secid={','.join([v['secid'] for v in indices.values()])}&fields=f57,f58,f116,f43,f44,f45,f46,f51,f168,f169,f170,f59,f55,f56,f54"
    
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        },
    )
    
    try:
        with urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
        
        if data.get('data'):
            for code, info in indices.items():
                d = data['data'].get(info['secid'])
                if d:
                    current_price = float(d.get('f43', 0))
                    prev_close = float(d.get('f57', 0))
                    if prev_close == 0:
                        prev_close = float(d.get('f116', current_price))
                    
                    change = current_price - prev_close
                    change_pct = (change / prev_close) * 100 if prev_close else 0
                    
                    result[code] = {
                        'code': code,
                        'name': info['name'],
                        'current': current_price,
                        'change': change,
                        'change_pct': round(change_pct, 2),
                        'prev_close': prev_close,
                    }
                    logger.info(f"[东方财富] 获取 {info['name']} 成功: {current_price} 点")
        
        return result if result else None
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        logger.warning(f"[东方财富] 获取美股指数失败: {exc}")
        return None


def get_us_stock_with_fallback(stock_code: str) -> Optional[Dict[str, Any]]:
    """获取美股数据（带多个备用方案）"""
    logger.info(f"尝试从东方财富获取 {stock_code}...")
    try:
        data = retry_with_backoff(get_us_stock_from_eastmoney)(stock_code)
        if data:
            return data
    except Exception as e:
        logger.error(f"东方财富获取 {stock_code} 失败: {e}")
    
    logger.info(f"东方财富失败，尝试从新浪财经获取 {stock_code}...")
    try:
        data = retry_with_backoff(get_us_stock_from_sina)(stock_code)
        if data:
            return data
    except Exception as e:
        logger.error(f"新浪财经获取 {stock_code} 失败: {e}")
    
    logger.info(f"尝试从 yfinance 获取 {stock_code}...")
    try:
        import yfinance as yf
        ticker = yf.Ticker(stock_code)
        hist = ticker.history(period='2d')
        
        if hist.empty:
            logger.warning(f"yfinance 未获取到 {stock_code} 的历史数据")
        else:
            today_row = hist.iloc[-1]
            prev_row = hist.iloc[-2] if len(hist) > 1 else today_row
            
            price = float(today_row['Close'])
            prev_close = float(prev_row['Close'])
            change = price - prev_close
            change_pct = (change / prev_close) * 100 if prev_close else 0
            
            return {
                'stock_code': stock_code,
                'stock_name': STOCK_NAME_MAP.get(stock_code, stock_code),
                'current_price': price,
                'change': change,
                'change_percent': round(change_pct, 2),
                'prev_close': prev_close,
                'update_time': datetime.now().isoformat(),
            }
    except Exception as e:
        logger.error(f"yfinance 获取 {stock_code} 失败: {e}")
    
    return None


def get_us_stock_history_with_fallback(stock_code: str, days: int = 14) -> Dict[str, Any]:
    """获取美股历史数据（带备用方案）"""
    logger.info(f"尝试从 yfinance 获取 {stock_code} 历史数据...")
    try:
        import yfinance as yf
        ticker = yf.Ticker(stock_code)
        hist = ticker.history(period=f'{days}d')
        
        if hist.empty:
            return {'stock_code': stock_code, 'data': []}
        
        data = []
        for _, row in hist.iterrows():
            date_val = row.name
            if hasattr(date_val, 'strftime'):
                date_str = date_val.strftime("%Y-%m-%d")
            else:
                date_str = str(date_val)
            
            data.append({
                'date': date_str,
                'open': float(row.get('Open', 0)),
                'high': float(row.get('High', 0)),
                'low': float(row.get('Low', 0)),
                'close': float(row.get('Close', 0)),
                'volume': float(row.get('Volume', 0)) if row.get('Volume') else None,
            })
        
        return {'stock_code': stock_code, 'data': data}
    except Exception as e:
        logger.error(f"yfinance 获取 {stock_code} 历史数据失败: {e}")
        return {'stock_code': stock_code, 'data': []}


def get_us_indices() -> Optional[Dict[str, Any]]:
    """获取美股指数行情（带重试和备用方案）"""
    logger.info("尝试从东方财富获取美股指数...")
    try:
        data = retry_with_backoff(get_us_indices_from_eastmoney)()
        if data:
            return data
    except Exception as e:
        logger.error(f"从东方财富获取美股指数失败: {e}")
    
    logger.info("东方财富失败，尝试从 yfinance 获取美股指数...")
    try:
        import yfinance as yf
        
        indices_map = {
            'SPX': ('^GSPC', '标普500'),
            'IXIC': ('^IXIC', '纳斯达克'),
            'DJI': ('^DJI', '道琼斯'),
        }
        
        result = {}
        for code, (yf_symbol, name) in indices_map.items():
            try:
                ticker = yf.Ticker(yf_symbol)
                hist = ticker.history(period='2d')
                
                if hist.empty:
                    logger.warning(f"yfinance 未获取到 {name} 的数据")
                    continue
                
                today_row = hist.iloc[-1]
                prev_row = hist.iloc[-2] if len(hist) > 1 else today_row
                
                price = float(today_row['Close'])
                prev_close = float(prev_row['Close'])
                change = price - prev_close
                change_pct = (change / prev_close) * 100 if prev_close else 0
                
                result[code] = {
                    'code': code,
                    'name': name,
                    'current': price,
                    'change': change,
                    'change_pct': round(change_pct, 2),
                    'prev_close': prev_close,
                }
                logger.info(f"获取 {name} 成功: {price} 点")
            except Exception as e:
                logger.warning(f"获取 {name} 失败: {e}")
        
        return result if result else None
    except Exception as e:
        logger.error(f"从 yfinance 获取美股指数失败: {e}")
        return None


def analyze_weekly_trend(history_data: Dict[str, Any]) -> str:
    """分析近一周趋势"""
    data = history_data.get('data', [])
    if len(data) < 2:
        return "数据不足"
    
    weekly_data = data[-7:] if len(data) >= 7 else data
    
    prices = [d['close'] for d in weekly_data]
    if len(prices) < 2:
        return "数据不足"
    
    first_price = prices[0]
    last_price = prices[-1]
    
    changes = []
    for i in range(1, len(prices)):
        changes.append((prices[i] - prices[i-1]) / prices[i-1] * 100)
    
    volatility = max(changes) - min(changes) if changes else 0
    
    if last_price > first_price * 1.02:
        return "上涨"
    elif last_price < first_price * 0.98:
        return "下跌"
    elif volatility > 5:
        return "震荡"
    else:
        return "震荡"


def analyze_abnormal_fluctuation(stock_name: str, change_pct: float) -> str:
    """分析异常波动原因"""
    analysis = ""
    
    if abs(change_pct) > 3:
        analysis = f"⚠️ 异常波动（涨跌幅 {change_pct:.2f}%）\n"
        
        if stock_name == "比亚迪":
            if change_pct > 3:
                analysis += "可能原因：新能源汽车销量超预期、电池技术突破、政策利好、竞争对手动态等。"
            else:
                analysis += "可能原因：销量不及预期、原材料价格上涨、行业竞争加剧、盈利预警等。"
        
        elif stock_name == "特斯拉":
            if change_pct > 3:
                analysis += "可能原因：新车型发布、销量数据亮眼、AI业务进展、自动驾驶技术突破、马斯克相关利好消息等。"
            else:
                analysis += "可能原因：召回事件、安全事故、销量下滑、盈利不及预期、马斯克负面言论等。"
        
        elif stock_name == "谷歌A":
            if change_pct > 3:
                analysis += "可能原因：AI业务进展、云服务增长超预期、搜索市场份额提升、季度财报超预期等。"
            else:
                analysis += "可能原因：反垄断调查、AI竞争加剧、广告收入下滑、云业务增长不及预期等。"
    
    return analysis


def generate_report(stocks_data: Dict[str, Any], us_indices: Optional[Dict[str, Any]]) -> str:
    """生成报告"""
    today = datetime.now().strftime("%Y年%m月%d日")
    report = f"# 股票行情日报\n\n**日期**: {today}\n\n---\n\n"
    
    for stock_code, data in stocks_data.items():
        stock_name = STOCK_NAME_MAP.get(stock_code, stock_code)
        report += f"## {stock_name} ({stock_code})\n\n"
        
        if data.get('success'):
            quote = data['quote']
            history = data.get('history')
            
            report += f"- **当前价格**: {quote.get('current_price', 'N/A')}\n"
            report += f"- **昨日涨跌幅**: {quote.get('change_percent', 'N/A')}%\n"
            report += f"- **近一周趋势**: {data.get('weekly_trend', '数据不足')}\n"
            
            if data.get('abnormal_analysis'):
                report += f"\n{data['abnormal_analysis']}\n"
        else:
            report += f"- **获取失败**: {data.get('error', '未知错误')}\n"
        
        report += "\n---\n\n"
    
    report += "## 今日大盘概况（美股）\n\n"
    if us_indices:
        spx = us_indices.get('SPX')
        ndx = us_indices.get('IXIC')
        
        if spx:
            report += f"- **标普500**: {spx.get('current', 'N/A')} 点，涨跌 {spx.get('change_pct', 'N/A')}%\n"
        
        if ndx:
            report += f"- **纳斯达克**: {ndx.get('current', 'N/A')} 点，涨跌 {ndx.get('change_pct', 'N/A')}%\n"
        
        report += "\n**大盘走势分析**:\n"
        spx_change = spx.get('change_pct', 0) if spx else 0
        ndx_change = ndx.get('change_pct', 0) if ndx else 0
        
        if spx_change > 0.5 and ndx_change > 0.5:
            report += "今日美股市场整体上涨，风险偏好较高。科技股表现强劲，纳指涨幅领先。"
        elif spx_change < -0.5 and ndx_change < -0.5:
            report += "今日美股市场整体下跌，市场情绪偏谨慎。宏观经济数据或政策消息可能对市场造成压力。"
        else:
            report += "今日美股市场窄幅震荡，多空力量均衡。投资者等待更多经济数据指引。"
    else:
        report += "- **获取失败**: 无法获取美股指数数据\n"
    
    return report


def fetch_stock_data(stock_code: str) -> Dict[str, Any]:
    """获取单只股票数据（带重试和备用方案）"""
    result = {
        'success': False,
        'quote': None,
        'history': None,
        'weekly_trend': None,
        'abnormal_analysis': None,
        'error': None,
    }
    
    try:
        quote = None
        history = None
        
        if stock_code in ['TSLA', 'GOOGL']:
            quote = get_us_stock_with_fallback(stock_code)
            if quote:
                history = get_us_stock_history_with_fallback(stock_code, days=14)
        else:
            quote = retry_with_backoff(get_realtime_quote)(stock_code)
            if quote:
                history = retry_with_backoff(get_history_data)(stock_code, days=14)
        
        if quote:
            result['quote'] = quote
            result['success'] = True
            
            if history:
                result['history'] = history
                weekly_trend = analyze_weekly_trend(history)
                result['weekly_trend'] = weekly_trend
            
            change_pct = quote.get('change_percent')
            if change_pct is not None:
                abnormal_analysis = analyze_abnormal_fluctuation(
                    STOCK_NAME_MAP.get(stock_code, stock_code), 
                    change_pct
                )
                result['abnormal_analysis'] = abnormal_analysis
        else:
            result['error'] = "实时行情获取失败"
    except Exception as e:
        result['error'] = str(e)
        logger.error(f"获取 {stock_code} 数据失败: {e}")
    
    return result


def main():
    stocks = ["002594", "TSLA", "GOOGL"]
    stocks_data = {}
    
    for stock_code in stocks:
        logger.info(f"获取 {STOCK_NAME_MAP.get(stock_code, stock_code)} 数据...")
        stocks_data[stock_code] = fetch_stock_data(stock_code)
    
    logger.info("获取美股指数数据...")
    us_indices = get_us_indices()
    
    report = generate_report(stocks_data, us_indices)
    
    date_str = datetime.now().strftime("%Y%m%d")
    file_path = f"/workspace/stock_report_{date_str}.md"
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    logger.info(f"报告已保存到 {file_path}")
    
    all_failed = all(not d['success'] for d in stocks_data.values()) and us_indices is None
    if all_failed:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write("# 股票行情日报\n\n**日期**: " + datetime.now().strftime("%Y年%m月%d日") + "\n\n")
            f.write("## 今日数据获取完全失败\n\n")
            f.write("**错误摘要**:\n")
            for stock_code, data in stocks_data.items():
                f.write(f"- {STOCK_NAME_MAP.get(stock_code, stock_code)}: {data.get('error', '未知错误')}\n")
            f.write("- 美股指数: 获取失败\n")
        
        logger.warning("今日数据获取完全失败")
    
    return report


if __name__ == "__main__":
    report = main()
    print(report)
