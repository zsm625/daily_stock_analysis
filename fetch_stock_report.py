#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票行情报告生成脚本
获取指定股票的最新价格、昨日表现、近一周趋势，以及大盘概况
使用项目内的 DataFetcherManager 进行多数据源自动 fallback
"""

import os
import sys
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

TODAY = datetime.now().strftime('%Y%m%d')
TODAY_DATE = datetime.now().strftime('%Y-%m-%d')


def determine_weekly_trend(df: pd.DataFrame) -> str:
    """
    根据近一周（约5个交易日）的数据判断趋势
    返回: 上涨/下跌/震荡
    """
    if len(df) < 3:
        return "数据不足"
    
    recent = df.tail(5).copy()
    start_price = float(recent.iloc[0]['close'])
    end_price = float(recent.iloc[-1]['close'])
    pct_change = ((end_price - start_price) / start_price) * 100 if start_price else 0
    
    if 'high' in df.columns and 'low' in df.columns:
        high = float(recent['high'].max())
        low = float(recent['low'].min())
        volatility = ((high - low) / low) * 100 if low > 0 else 0
    else:
        volatility = abs(pct_change) + 2
    
    if abs(pct_change) < 2 and volatility < 5:
        return "震荡"
    elif pct_change >= 2:
        return "上涨"
    elif pct_change <= -2:
        return "下跌"
    elif volatility >= 5:
        return "震荡"
    elif pct_change > 0:
        return "上涨"
    else:
        return "下跌"


def fetch_stock_data_akshare(symbol: str, name: str, currency: str = "USD") -> Dict:
    """
    使用 akshare 获取股票数据（美股用 akshare 的美股接口）
    最多重试3次
    """
    import akshare as ak
    last_error = None
    
    for attempt in range(3):
        try:
            # 尝试使用 akshare 的美股历史数据接口
            if currency == "USD":
                # 美股: 使用 stock_us_hist 接口
                # symbol 格式: TSLA, GOOGL 等
                end_date = datetime.now().strftime('%Y%m%d')
                start_date = (datetime.now() - timedelta(days=30)).strftime('%Y%m%d')
                
                try:
                    df = ak.stock_us_hist(symbol=symbol, period="daily", 
                                          start_date=start_date, end_date=end_date, 
                                          adjust="qfq")
                except Exception:
                    # 尝试备用接口
                    df = ak.stock_us_daily(symbol=symbol)
                
                if df is None or df.empty:
                    raise ValueError("akshare 返回空数据")
                
                # 标准化列名
                col_map = {}
                for col in df.columns:
                    col_lower = col.lower()
                    if '日期' in col or col_lower == 'date':
                        col_map[col] = 'date'
                    elif '开盘' in col or col_lower in ('open', '开盘价'):
                        col_map[col] = 'open'
                    elif '最高' in col or col_lower in ('high', '最高价'):
                        col_map[col] = 'high'
                    elif '最低' in col or col_lower in ('low', '最低价'):
                        col_map[col] = 'low'
                    elif '收盘' in col or col_lower in ('close', '收盘价'):
                        col_map[col] = 'close'
                    elif '成交量' in col or col_lower == 'volume':
                        col_map[col] = 'volume'
                
                df = df.rename(columns=col_map)
                
                if 'date' not in df.columns or 'close' not in df.columns:
                    raise ValueError(f"数据列不完整，可用列: {list(df.columns)}")
                
                df = df.sort_values('date').reset_index(drop=True)
                
                if len(df) < 2:
                    raise ValueError("历史数据不足")
                
                latest = df.iloc[-1]
                prev = df.iloc[-2]
                
                current_price = float(latest['close'])
                prev_close = float(prev['close'])
                change_pct = ((current_price - prev_close) / prev_close) * 100 if prev_close else 0
                
                trend = determine_weekly_trend(df)
                
                latest_date = latest['date']
                if hasattr(latest_date, 'strftime'):
                    latest_date_str = latest_date.strftime('%Y-%m-%d')
                else:
                    latest_date_str = str(latest_date)[:10]
                
                logger.info(f"[akshare] {name}({symbol}) 获取成功: ${current_price} ({change_pct:+.2f}%)")
                return {
                    'name': name,
                    'symbol': symbol,
                    'current_price': round(current_price, 2),
                    'prev_close': round(prev_close, 2),
                    'change_pct': round(change_pct, 2),
                    'weekly_trend': trend,
                    'latest_date': latest_date_str,
                    'currency': currency,
                    'data_source': 'akshare',
                }
            else:
                # A股: 比亚迪 002594
                end_date = datetime.now().strftime('%Y%m%d')
                start_date = (datetime.now() - timedelta(days=30)).strftime('%Y%m%d')
                
                # 使用 akshare 的 A 股历史数据接口
                df = ak.stock_zh_a_hist(symbol=symbol, period="daily", 
                                        start_date=start_date, end_date=end_date, 
                                        adjust="qfq")
                
                if df is None or df.empty:
                    raise ValueError("akshare A股返回空数据")
                
                # 标准化列名
                col_map = {}
                for col in df.columns:
                    col_lower = col.lower()
                    if '日期' in col or col_lower == 'date':
                        col_map[col] = 'date'
                    elif '开盘' in col:
                        col_map[col] = 'open'
                    elif '最高' in col:
                        col_map[col] = 'high'
                    elif '最低' in col:
                        col_map[col] = 'low'
                    elif '收盘' in col:
                        col_map[col] = 'close'
                    elif '成交量' in col:
                        col_map[col] = 'volume'
                
                df = df.rename(columns=col_map)
                
                if 'date' not in df.columns or 'close' not in df.columns:
                    raise ValueError(f"数据列不完整，可用列: {list(df.columns)}")
                
                df = df.sort_values('date').reset_index(drop=True)
                
                if len(df) < 2:
                    raise ValueError("历史数据不足")
                
                latest = df.iloc[-1]
                prev = df.iloc[-2]
                
                current_price = float(latest['close'])
                prev_close = float(prev['close'])
                change_pct = ((current_price - prev_close) / prev_close) * 100 if prev_close else 0
                
                trend = determine_weekly_trend(df)
                
                latest_date = latest['date']
                if hasattr(latest_date, 'strftime'):
                    latest_date_str = latest_date.strftime('%Y-%m-%d')
                else:
                    latest_date_str = str(latest_date)[:10]
                
                logger.info(f"[akshare] {name}({symbol}) 获取成功: ¥{current_price} ({change_pct:+.2f}%)")
                return {
                    'name': name,
                    'symbol': symbol,
                    'current_price': round(current_price, 2),
                    'prev_close': round(prev_close, 2),
                    'change_pct': round(change_pct, 2),
                    'weekly_trend': trend,
                    'latest_date': latest_date_str,
                    'currency': currency,
                    'data_source': 'akshare',
                }
        except Exception as e:
            last_error = str(e)
            if attempt < 2:
                logger.warning(f"[akshare] {name} 第{attempt+1}次获取失败，重试中: {last_error}")
                import time
                time.sleep(2 * (attempt + 1))
            else:
                logger.error(f"[akshare] {name}({symbol}) 3次重试均失败: {last_error}")
    
    return {
        'name': name,
        'symbol': symbol,
        'error': f"akshare 数据源失败: {last_error}",
    }


def fetch_us_indices_akshare() -> Dict:
    """
    使用 akshare 获取美股主要指数数据
    """
    import akshare as ak
    
    indices = {
        '标普500 (S&P 500)': {'symbol': '.INX', 'alt': 'SPX'},
        '纳斯达克综合 (NASDAQ)': {'symbol': '.IXIC', 'alt': 'IXIC'},
    }
    
    results = {}
    
    for name, info in indices.items():
        last_error = None
        
        for attempt in range(3):
            try:
                # 尝试使用美股指数接口
                end_date = datetime.now().strftime('%Y%m%d')
                start_date = (datetime.now() - timedelta(days=10)).strftime('%Y%m%d')
                
                try:
                    df = ak.index_us_stock_sina(symbol=info['alt'])
                except Exception:
                    try:
                        df = ak.stock_us_hist(symbol=info['alt'], period="daily",
                                              start_date=start_date, end_date=end_date)
                    except Exception:
                        raise ValueError(f"无法获取 {name} 数据")
                
                if df is None or df.empty:
                    raise ValueError("返回空数据")
                
                # 标准化列名
                col_map = {}
                for col in df.columns:
                    col_lower = col.lower()
                    if '日期' in col or col_lower == 'date':
                        col_map[col] = 'date'
                    elif '收盘' in col or col_lower in ('close', '收盘价'):
                        col_map[col] = 'close'
                
                df = df.rename(columns=col_map)
                
                if 'date' not in df.columns or 'close' not in df.columns:
                    # 尝试另一种格式
                    if len(df.columns) >= 5:
                        df.columns = ['date', 'open', 'high', 'low', 'close'][:len(df.columns)]
                    else:
                        raise ValueError(f"数据列不完整，可用列: {list(df.columns)}")
                
                df = df.sort_values('date').reset_index(drop=True)
                
                if len(df) < 2:
                    raise ValueError("数据不足")
                
                latest = df.iloc[-1]
                prev = df.iloc[-2]
                
                current = float(latest['close'])
                prev_close = float(prev['close'])
                change_pct = ((current - prev_close) / prev_close) * 100 if prev_close else 0
                
                latest_date = latest['date']
                if hasattr(latest_date, 'strftime'):
                    latest_date_str = latest_date.strftime('%Y-%m-%d')
                else:
                    latest_date_str = str(latest_date)[:10]
                
                logger.info(f"[akshare] {name} 获取成功: {current} ({change_pct:+.2f}%)")
                results[name] = {
                    'name': name,
                    'symbol': info['symbol'],
                    'current': round(current, 2),
                    'change_pct': round(change_pct, 2),
                    'latest_date': latest_date_str,
                    'data_source': 'akshare',
                }
                break
            except Exception as e:
                last_error = str(e)
                if attempt < 2:
                    logger.warning(f"[akshare] {name} 第{attempt+1}次失败，重试中: {last_error}")
                    import time
                    time.sleep(2 * (attempt + 1))
                else:
                    logger.error(f"[akshare] {name} 3次重试均失败: {last_error}")
                    results[name] = {
                        'name': name,
                        'symbol': info.get('symbol', ''),
                        'error': f"akshare 数据源失败: {last_error}",
                    }
    
    return results


def analyze_abnormal_movement(stock_data: Dict) -> Optional[str]:
    """
    对涨跌幅超过3%的股票进行简要分析
    """
    change_pct = stock_data.get('change_pct', 0)
    name = stock_data.get('name', '')
    
    if abs(change_pct) <= 3:
        return None
    
    direction = "上涨" if change_pct > 0 else "下跌"
    
    analysis = f"⚠️ **异常波动提示**：{name} 单日{direction} {change_pct:.2f}%\n\n"
    analysis += "**可能原因分析**（仅供参考，需结合实时新闻验证）：\n"
    
    if name == "比亚迪":
        if change_pct > 0:
            analysis += """1. **财报超预期**：季度销量或盈利数据超出市场预期
2. **新产品发布**：新车型发布或技术突破获得积极反馈
3. **行业政策利好**：新能源汽车补贴、购置税减免等政策利好
4. **订单数据强劲**：月度销量或在手订单创新高
5. **合作伙伴进展**：与海外车企或科技公司合作取得新进展"""
        else:
            analysis += """1. **销量不及预期**：月度交付量低于市场预期
2. **价格战影响**：行业价格竞争加剧，挤压利润空间
3. **原材料成本上升**：锂、镍等电池原材料价格波动
4. **政策风险**：补贴退坡或行业监管趋严
5. **行业需求疲软**：整体汽车消费市场需求放缓"""
    
    elif name == "特斯拉":
        if change_pct > 0:
            analysis += """1. **交付数据强劲**：季度交付量超出华尔街预期
2. **FSD 进展**：全自动驾驶技术突破或监管获批
3. **Robotaxi 进展**：无人驾驶出租车业务取得里程碑
4. **能源业务增长**：储能和太阳能业务超预期增长
5. **新产品发布**：新车型、Cybertruck 交付或新一代产品预告"""
        else:
            analysis += """1. **交付不及预期**：季度交付量低于市场预期
2. **降价影响利润**：频繁降价导致毛利率承压
3. **监管风险**：自动驾驶安全调查或召回事件
4. **竞争加剧**：传统车企和新势力电动车竞争加剧
5. **需求担忧**：高利率环境下消费者购买力下降"""
    
    elif name == "谷歌":
        if change_pct > 0:
            analysis += """1. **财报超预期**：广告收入或云业务增长超预期
2. **AI 产品突破**：Gemini 等 AI 产品获得市场积极反馈
3. **云业务增长**：Google Cloud 营收增速加快
4. **回购/分红**：宣布大规模股票回购或增加股息
5. **监管利好**：反垄断诉讼出现有利进展"""
        else:
            analysis += """1. **广告收入放缓**：数字广告市场需求疲软
2. **AI 竞争压力**：微软/OpenAI 在 AI 搜索领域竞争加剧
3. **云业务不及预期**：Google Cloud 增速低于市场预期
4. **监管风险**：反垄断罚款或业务拆分风险
5. **成本担忧**：AI 研发投入大幅增加影响利润率"""
    
    else:
        analysis += f"""1. **公司基本面变化**：财报、产品发布或管理层变动
2. **行业因素**：所处行业整体{direction}或政策变化
3. **市场情绪**：大盘波动或板块轮动影响
4. **资金流向**：机构投资者大额买入或卖出"""
    
    return analysis


def generate_report(stocks: List[Dict], indices: Dict, failures: List[Dict]) -> str:
    """
    生成 Markdown 格式的报告
    """
    data_sources = set()
    for s in stocks:
        if s.get('data_source'):
            data_sources.add(s['data_source'])
    for name, data in indices.items():
        if data.get('data_source'):
            data_sources.add(data['data_source'])
    source_str = ', '.join(data_sources) if data_sources else '多数据源'
    
    report = f"""# 股票行情日报 - {TODAY_DATE}

> 数据获取时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
> 数据源：{source_str}

---

## 个股行情

"""
    
    for stock in stocks:
        if 'error' in stock:
            report += f"### ❌ {stock['name']} ({stock['symbol']})\n\n"
            report += f"**数据获取失败**\n\n"
            report += f"- 失败原因：{stock['error']}\n\n"
            continue
        
        report += f"### {stock['name']} ({stock['symbol']})\n\n"
        
        currency_symbol = '$' if stock.get('currency') == 'USD' else '¥'
        
        report += f"- **当前价格**：{currency_symbol}{stock['current_price']:,} "
        report += f"（数据日期：{stock['latest_date']}）\n"
        
        change_pct = stock['change_pct']
        change_symbol = '+' if change_pct >= 0 else ''
        report += f"- **昨日涨跌幅**：{change_symbol}{change_pct:.2f}%\n"
        
        if abs(change_pct) > 3:
            report += f"- ⚠️ **异常波动**：单日涨跌幅超过 3%\n"
        
        report += f"- **近一周趋势**：{stock['weekly_trend']}\n\n"
        
        abnormal_analysis = analyze_abnormal_movement(stock)
        if abnormal_analysis:
            report += f"{abnormal_analysis}\n\n"
    
    report += "---\n\n"
    report += "## 今日大盘概况（美股）\n\n"
    
    for name, data in indices.items():
        if 'error' in data:
            report += f"### ❌ {data['name']}\n\n"
            report += f"**数据获取失败**：{data['error']}\n\n"
            continue
        
        report += f"### {data['name']}\n\n"
        report += f"- **当前点位**：{data['current']:,}（数据日期：{data['latest_date']}）\n"
        change_pct = data['change_pct']
        change_symbol = '+' if change_pct >= 0 else ''
        report += f"- **涨跌幅**：{change_symbol}{change_pct:.2f}%\n\n"
    
    if failures:
        report += "---\n\n"
        report += "## ❗ 数据获取失败清单\n\n"
        report += "| 股票名称 | 代码 | 失败原因 |\n"
        report += "|---------|------|---------|\n"
        for f in failures:
            report += f"| {f.get('name', 'N/A')} | {f.get('symbol', 'N/A')} | {f.get('error', '未知错误')} |\n"
        report += "\n"
    
    all_failed = len([s for s in stocks if 'error' in s]) == len(stocks) and len(stocks) > 0
    if all_failed:
        report = f"# 股票行情日报 - {TODAY_DATE}\n\n"
        report += "## 今日数据获取完全失败\n\n"
        report += "所有股票数据均未能成功获取。具体错误如下：\n\n"
        for f in failures:
            report += f"- **{f.get('name', 'N/A')}** ({f.get('symbol', 'N/A')})：{f.get('error', '未知错误')}\n"
        report += "\n请检查网络连接或数据源可用性。\n"
    
    report += "\n---\n"
    report += "*本报告由自动化脚本生成，数据仅供参考，不构成投资建议。*\n"
    
    return report


def main():
    """主函数"""
    print(f"开始获取股票行情数据，日期：{TODAY_DATE}")
    print("=" * 60)
    
    stock_list = [
        {'symbol': '002594', 'name': '比亚迪', 'currency': 'CNY'},
        {'symbol': 'TSLA', 'name': '特斯拉', 'currency': 'USD'},
        {'symbol': 'GOOGL', 'name': '谷歌', 'currency': 'USD'},
    ]
    
    stocks = []
    failures = []
    
    for stock_info in stock_list:
        print(f"正在获取 {stock_info['name']} ({stock_info['symbol']})...")
        result = fetch_stock_data_akshare(
            stock_info['symbol'],
            stock_info['name'],
            stock_info['currency']
        )
        stocks.append(result)
        if 'error' in result:
            failures.append(result)
            print(f"  ❌ 失败: {result['error']}")
        else:
            curr_sym = '$' if stock_info['currency'] == 'USD' else '¥'
            print(f"  ✅ 成功: {curr_sym}{result['current_price']:,} ({result['change_pct']:+.2f}%)")
    
    print("\n正在获取美股大盘指数...")
    indices = fetch_us_indices_akshare()
    for name, data in indices.items():
        if 'error' in data:
            print(f"  ❌ {name}: {data['error']}")
            failures.append({'name': name, 'symbol': data.get('symbol', ''), 'error': data['error']})
        else:
            print(f"  ✅ {name}: {data['current']:,} ({data['change_pct']:+.2f}%)")
    
    print("\n" + "=" * 60)
    print("正在生成报告...")
    
    report_content = generate_report(stocks, indices, failures)
    
    output_file = f"/workspace/stock_report_{TODAY}.md"
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(report_content)
    
    print(f"报告已保存到: {output_file}")
    success_count = len([s for s in stocks if 'error' not in s])
    print(f"成功获取: {success_count}/{len(stocks)} 只股票")
    if failures:
        print(f"失败数量: {len(failures)}")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
