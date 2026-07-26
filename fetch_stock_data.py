import sys
import os
import time
import json
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


def get_us_stock_data(stock_code: str, stock_name: str, max_retries: int = 3) -> Optional[Dict[str, Any]]:
    """获取美股数据"""
    for attempt in range(max_retries):
        try:
            import akshare as ak
            
            df = ak.stock_us_daily(symbol=stock_code, adjust='qfq')
            
            if df.empty:
                raise Exception("无法获取历史数据")
            
            df = df.tail(14)
            
            if len(df) < 2:
                raise Exception("历史数据不足")
            
            today = df.iloc[-1]
            prev = df.iloc[-2]
            
            price = float(today['close'])
            prev_close = float(prev['close'])
            change_pct = ((price - prev_close) / prev_close) * 100
            
            recent_days = df.tail(7)
            if len(recent_days) >= 2:
                first_close = recent_days.iloc[0]['close']
                last_close = recent_days.iloc[-1]['close']
                weekly_change = (last_close - first_close) / first_close * 100
                
                if weekly_change > 2:
                    trend = "上涨"
                elif weekly_change < -2:
                    trend = "下跌"
                else:
                    trend = "震荡"
            else:
                trend = "数据不足"
                weekly_change = 0
            
            return {
                'name': stock_name,
                'code': stock_code,
                'price': price,
                'change_pct': round(change_pct, 2),
                'pre_close': prev_close,
                'trend': trend,
                'weekly_change': round(weekly_change, 2),
                'currency': 'USD',
            }
        except Exception as e:
            print(f"第 {attempt + 1} 次获取 {stock_name} 数据失败: {e}")
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)
    return None


def get_us_index_data(index_code: str, max_retries: int = 3) -> Optional[Dict[str, Any]]:
    """获取美股指数数据（使用ETF代替）"""
    index_mapping = {
        'SPX': ('SPY', '标普500指数'),
        'IXIC': ('QQQ', '纳斯达克综合指数'),
    }
    
    etf_symbol, name = index_mapping.get(index_code, (index_code, index_code))
    
    for attempt in range(max_retries):
        try:
            import akshare as ak
            
            df = ak.stock_us_daily(symbol=etf_symbol, adjust='qfq')
            
            if df.empty:
                raise Exception("无法获取指数数据")
            
            if len(df) < 2:
                raise Exception("历史数据不足")
            
            today = df.iloc[-1]
            prev = df.iloc[-2]
            
            price = float(today['close'])
            prev_close = float(prev['close'])
            change_pct = ((price - prev_close) / prev_close) * 100
            
            return {
                'name': name,
                'code': index_code,
                'price': round(price, 2),
                'change_pct': round(change_pct, 2),
            }
        except Exception as e:
            print(f"第 {attempt + 1} 次获取 {index_code} 数据失败: {e}")
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)
    return None


def analyze_abnormal_movement(stock_data: Dict[str, Any]) -> str:
    """分析异常波动原因"""
    change_pct = abs(stock_data['change_pct'])
    name = stock_data['name']
    
    if change_pct <= 3:
        return ""
    
    analysis = f"⚠️ 异常波动：{name} 单日涨跌幅达到 {stock_data['change_pct']:.2f}%"
    
    if name == "比亚迪":
        analysis += "\n可能原因分析：\n"
        analysis += "- 新能源车销量数据发布或政策变化\n"
        analysis += "- 电池产业链价格变动\n"
        analysis += "- 海外市场扩张进展\n"
        analysis += "- 技术突破或新产品发布"
    elif name == "特斯拉":
        analysis += "\n可能原因分析：\n"
        analysis += "- 季度财报发布，盈利或交付量超预期\n"
        analysis += "- AI/自动驾驶相关进展\n"
        analysis += "- 降价促销或新车型发布\n"
        analysis += "- 宏观经济数据或利率变化影响成长股"
    elif name == "谷歌A":
        analysis += "\n可能原因分析：\n"
        analysis += "- AI相关产品发布或重大更新\n"
        analysis += "- 季度财报中云业务表现\n"
        analysis += "- 反垄断监管进展\n"
        analysis += "- 搜索市场份额变化"
    
    return analysis


def generate_report(stocks_data: Dict[str, Any], failed_stocks: list, index_data: Dict[str, Any], date_str: str) -> str:
    """生成报告内容"""
    report = f"# 股票行情日报 {date_str}\n\n"
    
    report += "## 个股行情\n\n"
    for code, data in stocks_data.items():
        report += f"### {data['name']} ({code})\n\n"
        report += f"- **当前价格**: {data['price']:.2f} {data['currency']}\n"
        report += f"- **昨日涨跌幅**: {data['change_pct']:.2f}%\n"
        report += f"- **近一周趋势**: {data['trend']} ({data['weekly_change']:.2f}%)\n"
        
        abnormal_analysis = analyze_abnormal_movement(data)
        if abnormal_analysis:
            report += f"\n{abnormal_analysis}\n"
        
        report += "\n---\n\n"
    
    if failed_stocks:
        report += "## 获取失败的标的\n\n"
        for stock in failed_stocks:
            report += f"- {stock['name']} ({stock['code']}): {stock['reason']}\n"
        report += "\n"
    
    if not stocks_data and failed_stocks:
        report += "## 今日数据获取完全失败\n\n"
        error_summary = "\n".join([f"{s['name']} ({s['code']}): {s['reason']}" for s in failed_stocks])
        report += f"错误摘要:\n{error_summary}\n\n"
    
    report += "## 今日大盘概况\n\n"
    report += "### 美股\n\n"
    if index_data.get('SPX'):
        spx = index_data['SPX']
        report += f"- **标普500指数**: {spx['price']:.2f}点 ({spx['change_pct']:+.2f}%)\n"
    else:
        report += "- **标普500指数**: 获取失败\n"
    
    if index_data.get('IXIC'):
        ndx = index_data['IXIC']
        report += f"- **纳斯达克综合指数**: {ndx['price']:.2f}点 ({ndx['change_pct']:+.2f}%)\n"
    else:
        report += "- **纳斯达克综合指数**: 获取失败\n"
    
    report += "\n---\n\n"
    report += "*报告生成时间: " + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + "*"
    
    return report


def main():
    date_str = datetime.now().strftime('%Y%m%d')
    report_file = f"/workspace/stock_report_{date_str}.md"
    
    stocks = [
        {'code': 'BYDDY', 'name': '比亚迪(ADR)'},
        {'code': 'TSLA', 'name': '特斯拉'},
        {'code': 'GOOGL', 'name': '谷歌A'},
    ]
    
    indices = ['SPX', 'IXIC']
    
    stocks_data = {}
    failed_stocks = []
    
    print("开始获取个股数据...")
    for stock in stocks:
        print(f"正在获取 {stock['name']} ({stock['code']}) ...")
        data = get_us_stock_data(stock['code'], stock['name'])
        if data:
            stocks_data[stock['code']] = data
            print(f"  成功: {data['name']} - {data['price']:.2f}")
        else:
            failed_stocks.append({
                'name': stock['name'],
                'code': stock['code'],
                'reason': '重试3次后仍无法获取数据'
            })
            print(f"  失败: {stock['name']}")
        time.sleep(2)
    
    print("\n开始获取大盘指数数据...")
    index_data = {}
    for idx in indices:
        print(f"正在获取 {idx} ...")
        data = get_us_index_data(idx)
        if data:
            index_data[idx] = data
            print(f"  成功: {data['name']} - {data['price']:.2f}")
        else:
            print(f"  失败: {idx}")
        time.sleep(2)
    
    print("\n生成报告...")
    report = generate_report(stocks_data, failed_stocks, index_data, date_str)
    
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"报告已保存到: {report_file}")
    print("\n" + "="*60)
    print(report)
    print("="*60)


if __name__ == "__main__":
    main()