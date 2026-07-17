import os
import time
import requests
from datetime import datetime, timedelta
from typing import Optional, Dict, Any


def get_stock_data_cn_tencent(stock_code: str, display_name: str, max_retries: int = 3) -> Dict[str, Any]:
    """使用腾讯财经API获取A股数据"""
    for retry in range(max_retries):
        try:
            url = f"https://qt.gtimg.cn/q={stock_code}"
            
            response = requests.get(url, timeout=10)
            response.encoding = 'utf-8'
            
            if response.status_code != 200:
                if retry < max_retries - 1:
                    time.sleep(2 ** retry)
                    continue
                return {
                    'code': stock_code,
                    'name': display_name,
                    'current_price': None,
                    'prev_close': None,
                    'change_pct': None,
                    'currency': 'CNY',
                    'daily_data': None,
                    'success': False,
                    'error': f"HTTP {response.status_code}"
                }
            
            data = response.text
            if not data:
                if retry < max_retries - 1:
                    time.sleep(2 ** retry)
                    continue
                return {
                    'code': stock_code,
                    'name': display_name,
                    'current_price': None,
                    'prev_close': None,
                    'change_pct': None,
                    'currency': 'CNY',
                    'daily_data': None,
                    'success': False,
                    'error': "返回空数据"
                }
            
            parts = data.split('~')
            if len(parts) < 44:
                if retry < max_retries - 1:
                    time.sleep(2 ** retry)
                    continue
                return {
                    'code': stock_code,
                    'name': display_name,
                    'current_price': None,
                    'prev_close': None,
                    'change_pct': None,
                    'currency': 'CNY',
                    'daily_data': None,
                    'success': False,
                    'error': "数据格式异常"
                }
            
            current_price = float(parts[3])
            prev_close = float(parts[4])
            change_pct = ((current_price - prev_close) / prev_close) * 100
            
            return {
                'code': stock_code,
                'name': display_name,
                'current_price': round(current_price, 2),
                'prev_close': round(prev_close, 2),
                'change_pct': round(change_pct, 2),
                'currency': 'CNY',
                'daily_data': None,
                'success': True,
                'error': None,
                'source': 'Tencent Finance'
            }
            
        except Exception as e:
            if retry < max_retries - 1:
                time.sleep(2 ** retry)
                continue
            return {
                'code': stock_code,
                'name': display_name,
                'current_price': None,
                'prev_close': None,
                'change_pct': None,
                'currency': 'CNY',
                'daily_data': None,
                'success': False,
                'error': str(e)
            }


def get_stock_data_us_akshare(stock_code: str, display_name: str, max_retries: int = 3) -> Dict[str, Any]:
    """使用 akshare 获取美股数据"""
    old_env = os.environ.copy()
    os.environ['http_proxy'] = 'http://127.0.0.1:18080'
    os.environ['https_proxy'] = 'http://127.0.0.1:18080'
    os.environ['HTTP_PROXY'] = 'http://127.0.0.1:18080'
    os.environ['HTTPS_PROXY'] = 'http://127.0.0.1:18080'
    
    try:
        for retry in range(max_retries):
            try:
                import akshare as ak
                
                df = ak.stock_us_daily(symbol=stock_code, adjust='qfq')
                
                if df is None or df.empty:
                    if retry < max_retries - 1:
                        time.sleep(2 ** retry)
                        continue
                    return {
                        'code': stock_code,
                        'name': display_name,
                        'current_price': None,
                        'prev_close': None,
                        'change_pct': None,
                        'currency': 'USD',
                        'daily_data': None,
                        'success': False,
                        'error': "akshare 返回空数据"
                    }
                
                df = df.sort_values('date', ascending=True)
                
                last_row = df.iloc[-1]
                current_price = float(last_row['close'])
                
                if len(df) >= 2:
                    prev_row = df.iloc[-2]
                    prev_close = float(prev_row['close'])
                    change_pct = ((current_price - prev_close) / prev_close) * 100 if prev_close else 0
                else:
                    prev_close = current_price
                    change_pct = 0
                
                daily_data = []
                for _, row in df.tail(7).iterrows():
                    daily_data.append({
                        'Date': row['date'],
                        'Close': float(row['close'])
                    })
                
                return {
                    'code': stock_code,
                    'name': display_name,
                    'current_price': round(current_price, 2),
                    'prev_close': round(prev_close, 2),
                    'change_pct': round(change_pct, 2),
                    'currency': 'USD',
                    'daily_data': daily_data,
                    'success': True,
                    'error': None,
                    'source': 'akshare'
                }
                
            except Exception as e:
                if retry < max_retries - 1:
                    time.sleep(2 ** retry)
                    continue
                return {
                    'code': stock_code,
                    'name': display_name,
                    'current_price': None,
                    'prev_close': None,
                    'change_pct': None,
                    'currency': 'USD',
                    'daily_data': None,
                    'success': False,
                    'error': f"akshare: {str(e)}"
                }
    finally:
        os.environ.clear()
        os.environ.update(old_env)


def get_stock_data(stock_code: str, display_name: str) -> Dict[str, Any]:
    """获取股票数据"""
    if '.SZ' in stock_code or '.SS' in stock_code or stock_code.startswith(('6', '0', '3', '9')):
        market_code = 'sz' if '.SZ' in stock_code or stock_code.startswith(('0', '3')) else 'sh'
        pure_code = stock_code.replace('.SZ', '').replace('.SS', '')
        return get_stock_data_cn_tencent(f"{market_code}{pure_code}", display_name)
    else:
        return get_stock_data_us_akshare(stock_code, display_name)


def get_us_index(symbol: str, name: str, max_retries: int = 3) -> Dict[str, Any]:
    """获取单个美股指数数据"""
    old_env = os.environ.copy()
    os.environ['http_proxy'] = 'http://127.0.0.1:18080'
    os.environ['https_proxy'] = 'http://127.0.0.1:18080'
    os.environ['HTTP_PROXY'] = 'http://127.0.0.1:18080'
    os.environ['HTTPS_PROXY'] = 'http://127.0.0.1:18080'
    
    try:
        for retry in range(max_retries):
            try:
                import akshare as ak
                
                df = ak.index_us_stock_sina(symbol=symbol)
                
                if df is None or df.empty:
                    if retry < max_retries - 1:
                        time.sleep(2 ** retry)
                        continue
                    return {
                        'name': name,
                        'current': None,
                        'change_pct': None,
                        'success': False,
                        'error': "akshare 返回空数据"
                    }
                
                df = df.sort_values('date', ascending=True)
                
                last_row = df.iloc[-1]
                current = float(last_row['close'])
                
                if len(df) >= 2:
                    prev_row = df.iloc[-2]
                    prev_close = float(prev_row['close'])
                    change_pct = ((current - prev_close) / prev_close) * 100 if prev_close else 0
                else:
                    change_pct = None
                
                return {
                    'name': name,
                    'current': round(current, 2),
                    'change_pct': round(change_pct, 2) if change_pct is not None else None,
                    'success': True,
                    'error': None
                }
                
            except Exception as e:
                if retry < max_retries - 1:
                    time.sleep(2 ** retry)
                    continue
                return {
                    'name': name,
                    'current': None,
                    'change_pct': None,
                    'success': False,
                    'error': f"akshare: {str(e)}"
                }
    finally:
        os.environ.clear()
        os.environ.update(old_env)


def get_us_indices() -> Dict[str, Any]:
    """获取美股主要指数数据"""
    return {
        'SPX': get_us_index('.INX', '标普500'),
        'IXIC': get_us_index('.IXIC', '纳斯达克')
    }


def analyze_weekly_trend(daily_data) -> str:
    """分析近一周趋势"""
    if not daily_data or len(daily_data) < 5:
        return "数据不足"
    
    prices = [float(d['Close']) for d in daily_data]
    start_price = prices[0]
    end_price = prices[-1]
    high_price = max(prices)
    low_price = min(prices)
    
    change_pct = ((end_price - start_price) / start_price) * 100
    volatility_pct = ((high_price - low_price) / start_price) * 100
    
    if change_pct > 2:
        return "上涨"
    elif change_pct < -2:
        return "下跌"
    elif volatility_pct > 5:
        return "震荡"
    else:
        return "横盘"


def analyze_abnormal_fluctuation(change_pct: float, stock_name: str) -> Optional[str]:
    """分析异常波动可能原因"""
    if change_pct is None or abs(change_pct) < 3:
        return None
    
    reasons = []
    
    if stock_name == '比亚迪':
        if change_pct > 3:
            reasons.append("新能源车销量超预期")
            reasons.append("电池技术突破或产能扩张")
            reasons.append("政策利好新能源汽车产业")
        else:
            reasons.append("新能源车补贴退坡影响")
            reasons.append("原材料价格上涨挤压利润")
            reasons.append("市场竞争加剧")
    
    elif stock_name == '特斯拉':
        if change_pct > 3:
            reasons.append("新款车型发布或交付量超预期")
            reasons.append("AI芯片/自动驾驶技术突破")
            reasons.append("电池成本下降")
        else:
            reasons.append("交付量不及预期")
            reasons.append("安全事故或召回事件")
            reasons.append("价格战影响毛利率")
    
    elif stock_name == '谷歌':
        if change_pct > 3:
            reasons.append("AI产品发布或云业务增长超预期")
            reasons.append("搜索广告收入回升")
            reasons.append("YouTube业务表现强劲")
        else:
            reasons.append("广告市场疲软")
            reasons.append("AI竞争加剧")
            reasons.append("反垄断监管压力")
    
    if reasons:
        return "、".join(reasons[:3])
    return None


def generate_report(stocks_data: list, indices_data: dict, date_str: str) -> str:
    """生成Markdown报告"""
    report = f"# 股票行情报告 - {date_str}\n\n"
    report += "## 个股行情\n\n"
    
    all_failed = True
    
    for stock in stocks_data:
        report += f"### {stock['name']} ({stock['code']})\n\n"
        
        if stock['success']:
            all_failed = False
            report += f"- **当前价格**: {stock['currency']} {stock['current_price']:.2f}\n"
            report += f"- **昨日涨跌幅**: {'+' if stock['change_pct'] > 0 else ''}{stock['change_pct']:.2f}%\n"
            report += f"- **近一周趋势**: {analyze_weekly_trend(stock['daily_data'])}\n"
            
            if stock['change_pct'] and abs(stock['change_pct']) >= 3:
                report += f"- ⚠️ **异常波动**: 单日涨跌幅超过3%\n"
                reason = analyze_abnormal_fluctuation(stock['change_pct'], stock['name'])
                if reason:
                    report += f"  - **可能原因**: {reason}\n"
            
            report += "\n"
        else:
            report += f"- ❌ **获取失败**: {stock['error']}\n\n"
    
    report += "## 今日大盘概况\n\n"
    
    if indices_data.get('SPX', {}).get('success'):
        spx = indices_data['SPX']
        change_str = f"({'+' if spx['change_pct'] > 0 else ''}{spx['change_pct']:.2f}%)" if spx['change_pct'] is not None else ""
        report += f"- **标普500**: {spx['current']:.2f}点 {change_str}\n"
    else:
        report += f"- ❌ **标普500**: {indices_data.get('SPX', {}).get('error', '获取失败')}\n"
    
    if indices_data.get('IXIC', {}).get('success'):
        ixic = indices_data['IXIC']
        change_str = f"({'+' if ixic['change_pct'] > 0 else ''}{ixic['change_pct']:.2f}%)" if ixic['change_pct'] is not None else ""
        report += f"- **纳斯达克**: {ixic['current']:.2f}点 {change_str}\n"
    else:
        report += f"- ❌ **纳斯达克**: {indices_data.get('IXIC', {}).get('error', '获取失败')}\n"
    
    if all_failed:
        report = f"# 股票行情报告 - {date_str}\n\n"
        report += "## 今日数据获取完全失败\n\n"
        report += "### 错误摘要\n\n"
        for stock in stocks_data:
            report += f"- {stock['name']} ({stock['code']}): {stock['error']}\n"
        report += f"- 标普500: {indices_data.get('SPX', {}).get('error', '获取失败')}\n"
        report += f"- 纳斯达克: {indices_data.get('IXIC', {}).get('error', '获取失败')}\n"
    
    return report


def main():
    """主函数"""
    today = datetime.now()
    date_str = today.strftime('%Y%m%d')
    
    stocks = [
        {'code': '002594.SZ', 'name': '比亚迪'},
        {'code': 'TSLA', 'name': '特斯拉'},
        {'code': 'GOOGL', 'name': '谷歌'}
    ]
    
    print(f"正在查询股票数据 ({date_str})...")
    
    stocks_data = []
    for stock in stocks:
        print(f"\n查询 {stock['name']} ({stock['code']})...")
        data = get_stock_data(stock['code'], stock['name'])
        stocks_data.append(data)
        if data['success']:
            source = data.get('source', '')
            print(f"  成功 [{source}]: 当前价格 {data['currency']} {data['current_price']:.2f}, 涨跌幅 {data['change_pct']:.2f}%")
        else:
            print(f"  失败: {data['error']}")
    
    print("\n正在获取大盘数据...")
    indices_data = get_us_indices()
    
    if indices_data.get('SPX', {}).get('success'):
        spx = indices_data['SPX']
        change_str = f"({spx['change_pct']:.2f}%)" if spx['change_pct'] is not None else ""
        print(f"  标普500: {spx['current']:.2f}点 {change_str}")
    else:
        print(f"  标普500获取失败: {indices_data.get('SPX', {}).get('error')}")
    
    if indices_data.get('IXIC', {}).get('success'):
        ixic = indices_data['IXIC']
        change_str = f"({ixic['change_pct']:.2f}%)" if ixic['change_pct'] is not None else ""
        print(f"  纳斯达克: {ixic['current']:.2f}点 {change_str}")
    else:
        print(f"  纳斯达克获取失败: {indices_data.get('IXIC', {}).get('error')}")
    
    report = generate_report(stocks_data, indices_data, date_str)
    
    report_path = f"/workspace/stock_report_{date_str}.md"
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"\n报告已保存到: {report_path}")
    print("\n--- 报告内容 ---")
    print(report)


if __name__ == "__main__":
    main()