import sys
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

STOCKS_TO_QUERY = {
    '比亚迪': {'code': '002594', 'market': 'cn'},
    '特斯拉': {'code': 'TSLA', 'market': 'us'},
    '谷歌': {'code': 'GOOGL', 'market': 'us'},
}

INDICES_TO_QUERY = [
    {'code': '^GSPC', 'name': '标普500'},
    {'code': '^IXIC', 'name': '纳斯达克'},
]


def retry_with_backoff(func, max_retries=3, initial_delay=3, backoff_factor=2, **kwargs):
    for attempt in range(max_retries):
        try:
            result = func(**kwargs)
            if result is not None:
                return result
        except Exception as e:
            logger.warning(f"第 {attempt + 1}/{max_retries} 次尝试失败: {e}")
        
        if attempt < max_retries - 1:
            delay = initial_delay * (backoff_factor ** attempt)
            logger.info(f"等待 {delay} 秒后重试...")
            time.sleep(delay)
    
    return None


def get_cn_stock_realtime_quote(stock_code: str) -> Optional[Dict[str, Any]]:
    try:
        import akshare as ak
        
        df = ak.stock_zh_a_spot_em()
        if df is None or df.empty:
            logger.warning(f"akshare 获取 A 股实时行情失败")
            return None
        
        stock_data = df[df['代码'] == stock_code]
        if stock_data.empty:
            logger.warning(f"未找到股票 {stock_code}")
            return None
        
        row = stock_data.iloc[0]
        return {
            'code': stock_code,
            'name': row.get('名称', ''),
            'price': float(row.get('最新价', 0)),
            'change_pct': float(row.get('涨跌幅', 0)),
            'change_amount': float(row.get('涨跌额', 0)),
            'prev_close': float(row.get('昨收', 0)),
            'open': float(row.get('今开', 0)),
            'high': float(row.get('最高', 0)),
            'low': float(row.get('最低', 0)),
            'volume': int(float(row.get('成交量', 0))),
            'currency': 'CNY',
        }
    
    except Exception as e:
        logger.error(f"获取 A 股实时行情异常 {stock_code}: {e}")
        return None


def get_us_stock_realtime_quote(stock_code: str) -> Optional[Dict[str, Any]]:
    try:
        import akshare as ak
        
        df = ak.stock_us_spot_em()
        if df is None or df.empty:
            logger.warning(f"akshare 获取美股实时行情失败")
            return None
        
        stock_data = df[df['代码'] == stock_code]
        if stock_data.empty:
            logger.warning(f"未找到股票 {stock_code}")
            return None
        
        row = stock_data.iloc[0]
        return {
            'code': stock_code,
            'name': row.get('名称', ''),
            'price': float(row.get('最新价', 0)),
            'change_pct': float(row.get('涨跌幅', 0)),
            'change_amount': float(row.get('涨跌额', 0)),
            'prev_close': float(row.get('昨收', 0)),
            'open': float(row.get('今开', 0)),
            'high': float(row.get('最高', 0)),
            'low': float(row.get('最低', 0)),
            'volume': int(float(row.get('成交量', 0))),
            'currency': 'USD',
        }
    
    except Exception as e:
        logger.error(f"获取美股实时行情异常 {stock_code}: {e}")
        return None


def get_stock_realtime_quote(stock_code: str, market: str) -> Optional[Dict[str, Any]]:
    if market == 'cn':
        return retry_with_backoff(get_cn_stock_realtime_quote, stock_code=stock_code)
    elif market == 'us':
        return retry_with_backoff(get_us_stock_realtime_quote, stock_code=stock_code)
    else:
        return None


def get_cn_stock_history(stock_code: str, days: int = 10) -> Optional[List[Dict[str, Any]]]:
    try:
        import akshare as ak
        
        end_date = datetime.now().strftime('%Y%m%d')
        start_date = (datetime.now() - timedelta(days=days * 2)).strftime('%Y%m%d')
        
        df = ak.stock_zh_a_hist(
            symbol=stock_code,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust="qfq"
        )
        
        if df is None or df.empty:
            logger.warning(f"获取 {stock_code} 历史数据失败")
            return None
        
        result = []
        for _, row in df.iterrows():
            date_val = row.get('日期')
            if hasattr(date_val, 'strftime'):
                date_str = date_val.strftime('%Y-%m-%d')
            else:
                date_str = str(date_val)
            
            result.append({
                'date': date_str,
                'close': float(row.get('收盘', 0)),
                'pct_chg': float(row.get('涨跌幅', 0)),
            })
        
        return result[-days:]
    
    except Exception as e:
        logger.error(f"获取 A 股历史数据异常 {stock_code}: {e}")
        return None


def get_us_stock_history(stock_code: str, days: int = 10) -> Optional[List[Dict[str, Any]]]:
    try:
        import akshare as ak
        
        df = ak.stock_us_hist(
            symbol=stock_code,
            period="daily",
            start_date=(datetime.now() - timedelta(days=days * 2)).strftime('%Y-%m-%d'),
            end_date=datetime.now().strftime('%Y-%m-%d'),
            adjust="qfq"
        )
        
        if df is None or df.empty:
            logger.warning(f"获取 {stock_code} 历史数据失败")
            return None
        
        result = []
        for _, row in df.iterrows():
            date_val = row.get('日期')
            if hasattr(date_val, 'strftime'):
                date_str = date_val.strftime('%Y-%m-%d')
            else:
                date_str = str(date_val)
            
            result.append({
                'date': date_str,
                'close': float(row.get('收盘', 0)),
                'pct_chg': float(row.get('涨跌幅', 0)),
            })
        
        return result[-days:]
    
    except Exception as e:
        logger.error(f"获取美股历史数据异常 {stock_code}: {e}")
        return None


def get_stock_history(stock_code: str, market: str, days: int = 10) -> Optional[List[Dict[str, Any]]]:
    if market == 'cn':
        return retry_with_backoff(get_cn_stock_history, stock_code=stock_code, days=days)
    elif market == 'us':
        return retry_with_backoff(get_us_stock_history, stock_code=stock_code, days=days)
    else:
        return None


def analyze_weekly_trend(history_data: List[Dict[str, Any]]) -> str:
    if not history_data or len(history_data) < 5:
        return '数据不足'
    
    recent_data = history_data[-5:]
    
    closes = [d['close'] for d in recent_data if d['close'] > 0]
    if len(closes) < 2:
        return '数据不足'
    
    first_close = closes[0]
    last_close = closes[-1]
    
    total_change = (last_close - first_close) / first_close * 100
    
    high_price = max(closes)
    low_price = min(closes)
    volatility = (high_price - low_price) / first_close * 100
    
    if abs(total_change) > volatility * 0.5:
        if total_change > 0:
            return '上涨'
        else:
            return '下跌'
    else:
        return '震荡'


def get_index_data(index_code: str) -> Optional[Dict[str, Any]]:
    try:
        import akshare as ak
        
        if index_code == '^GSPC':
            df = ak.stock_us_index_spot()
            idx = df[df['代码'] == 'S&P 500']
            if idx.empty:
                idx = df[df['名称'].str.contains('标普')]
        elif index_code == '^IXIC':
            df = ak.stock_us_index_spot()
            idx = df[df['代码'] == 'NASDAQ']
            if idx.empty:
                idx = df[df['名称'].str.contains('纳斯达克')]
        else:
            return None
        
        if idx.empty:
            logger.warning(f"未找到指数 {index_code}")
            return None
        
        row = idx.iloc[0]
        return {
            'code': index_code,
            'price': float(row.get('最新价', 0)),
            'change_pct': float(row.get('涨跌幅', 0)),
            'change_amount': float(row.get('涨跌额', 0)),
            'prev_close': float(row.get('昨收', 0)),
        }
        
    except Exception as e:
        logger.error(f"获取指数数据异常 {index_code}: {e}")
        return None


def analyze_abnormal_movement(stock_name: str, change_pct: float) -> str:
    analysis = ""
    
    if abs(change_pct) > 3:
        analysis = "⚠️ 异常波动\n\n"
        
        if change_pct > 3:
            analysis += f"**{stock_name} 单日涨幅超过 3%，可能原因分析：**\n"
        else:
            analysis += f"**{stock_name} 单日跌幅超过 3%，可能原因分析：**\n"
        
        if stock_name == '比亚迪':
            if change_pct > 3:
                analysis += "- 新能源汽车销量数据超预期\n- 电池技术突破或产业链利好\n- 政策补贴或支持政策出台\n- 海外市场拓展进展\n"
            else:
                analysis += "- 新能源汽车销量不及预期\n- 原材料价格上涨挤压利润\n- 行业竞争加剧\n- 电池产能过剩担忧\n"
        
        elif stock_name == '特斯拉':
            if change_pct > 3:
                analysis += "- 新车发布或技术创新\n- 季度交付数据超预期\n- AI/自动驾驶业务进展\n- 能源业务（太阳能、储能）增长\n"
            else:
                analysis += "- 交付数据不及预期\n- 价格战影响利润\n- 监管压力或召回事件\n- 马斯克个人事件影响\n"
        
        elif stock_name == '谷歌':
            if change_pct > 3:
                analysis += "- AI产品发布或重大更新\n- 云业务增长超预期\n- 搜索广告复苏\n- 季度财报超预期\n"
            else:
                analysis += "- AI竞争加剧（微软、OpenAI等）\n- 云业务增长放缓\n- 广告收入不及预期\n- 反垄断监管压力\n"
    
    return analysis


def main():
    results = {}
    failed_stocks = []
    
    for stock_name, info in STOCKS_TO_QUERY.items():
        logger.info(f"正在查询 {stock_name} ({info['code']})...")
        
        quote = get_stock_realtime_quote(info['code'], info['market'])
        history = get_stock_history(info['code'], info['market'], days=10)
        
        if quote is None:
            failed_stocks.append({
                'name': stock_name,
                'code': info['code'],
                'reason': '实时行情获取失败（重试3次后仍失败）'
            })
            results[stock_name] = {
                'success': False,
                'reason': '实时行情获取失败'
            }
            continue
        
        weekly_trend = '数据不足'
        if history:
            weekly_trend = analyze_weekly_trend(history)
        
        abnormal_analysis = ""
        if quote.get('change_pct') is not None:
            abnormal_analysis = analyze_abnormal_movement(stock_name, quote['change_pct'])
        
        results[stock_name] = {
            'success': True,
            'quote': quote,
            'weekly_trend': weekly_trend,
            'abnormal_analysis': abnormal_analysis,
        }
    
    index_results = {}
    for index in INDICES_TO_QUERY:
        logger.info(f"正在查询 {index['name']} ({index['code']})...")
        data = retry_with_backoff(
            get_index_data,
            index_code=index['code']
        )
        index_results[index['name']] = data
    
    today_date = datetime.now().strftime('%Y%m%d')
    report_file = f'/workspace/stock_report_{today_date}.md'
    
    all_failed = all(not r.get('success') for r in results.values())
    
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write(f"# 股票行情日报\n\n")
        f.write(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"---\n\n")
        
        if all_failed:
            f.write("## 今日数据获取完全失败\n\n")
            f.write("所有股票数据获取均失败，具体错误如下：\n\n")
            for stock in failed_stocks:
                f.write(f"- **{stock['name']}** ({stock['code']}): {stock['reason']}\n")
        else:
            for stock_name, data in results.items():
                if not data.get('success'):
                    f.write(f"## {stock_name}\n\n")
                    f.write(f"获取失败: {data.get('reason', '未知错误')}\n\n")
                    f.write("---\n\n")
                    continue
                
                quote = data['quote']
                f.write(f"## {stock_name}\n\n")
                f.write(f"| 指标 | 值 |\n")
                f.write(f"|------|----|\n")
                f.write(f"| 当前价格 | {quote.get('price', 'N/A')} {quote.get('currency', '')} |\n")
                f.write(f"| 昨日涨跌幅 | {quote.get('change_pct', 'N/A')}% |\n")
                f.write(f"| 涨跌额 | {quote.get('change_amount', 'N/A')} |\n")
                f.write(f"| 昨收价 | {quote.get('prev_close', 'N/A')} |\n")
                f.write(f"| 近一周趋势 | {data['weekly_trend']} |\n")
                f.write(f"\n")
                
                if data['abnormal_analysis']:
                    f.write(data['abnormal_analysis'])
                    f.write("\n")
                
                f.write("---\n\n")
            
            f.write("## 今日大盘概况\n\n")
            f.write("### 美股市场\n\n")
            
            sp500_data = index_results.get('标普500')
            nasdaq_data = index_results.get('纳斯达克')
            
            if sp500_data:
                f.write(f"**标普500**\n")
                f.write(f"- 当前点位: {sp500_data.get('price', 'N/A')}\n")
                f.write(f"- 涨跌幅: {sp500_data.get('change_pct', 'N/A')}%\n")
                f.write(f"- 涨跌额: {sp500_data.get('change_amount', 'N/A')}\n\n")
            else:
                f.write(f"**标普500**: 获取失败\n\n")
            
            if nasdaq_data:
                f.write(f"**纳斯达克**\n")
                f.write(f"- 当前点位: {nasdaq_data.get('price', 'N/A')}\n")
                f.write(f"- 涨跌幅: {nasdaq_data.get('change_pct', 'N/A')}%\n")
                f.write(f"- 涨跌额: {nasdaq_data.get('change_amount', 'N/A')}\n\n")
            else:
                f.write(f"**纳斯达克**: 获取失败\n\n")
            
            f.write("---\n\n")
            f.write("*报告自动生成，仅供参考*\n")
    
    logger.info(f"报告已保存到: {report_file}")
    
    if failed_stocks:
        logger.warning(f"以下股票数据获取失败: {', '.join([s['name'] for s in failed_stocks])}")
    
    return results, index_results, failed_stocks


if __name__ == '__main__':
    main()
