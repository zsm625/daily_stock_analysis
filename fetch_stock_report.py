#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
股票数据查询脚本
查询比亚迪、特斯拉、谷歌的最新价格和昨日表现
"""

import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import pandas as pd

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class StockFetcher:
    """股票数据获取器"""
    
    def __init__(self):
        # 延迟导入以避免初始化问题
        from data_provider.yfinance_fetcher import YfinanceFetcher
        from data_provider.tencent_fetcher import TencentFetcher
        self.yfinance_fetcher = YfinanceFetcher()
        self.tencent_fetcher = TencentFetcher()
    
    def fetch_daily_data(self, stock_code: str, days: int = 10) -> Tuple[Optional[pd.DataFrame], str]:
        """
        获取日线数据，支持多重数据源
        
        Args:
            stock_code: 股票代码
            days: 获取天数
            
        Returns:
            (DataFrame, 成功使用的数据源名称) 或 (None, 错误信息)
        """
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now() - timedelta(days=days * 2)).strftime('%Y-%m-%d')
        
        # 优先尝试 Yfinance（支持美股和A股）
        try:
            logger.info(f"尝试使用 Yfinance 获取 {stock_code} 数据")
            df = self.yfinance_fetcher.get_daily_data(stock_code, start_date, end_date)
            if not df.empty:
                return df, "Yfinance"
        except Exception as e:
            logger.warning(f"Yfinance 获取 {stock_code} 失败: {e}")
        
        # 尝试腾讯数据源（针对A股）
        try:
            logger.info(f"尝试使用 Tencent 获取 {stock_code} 数据")
            df = self.tencent_fetcher.get_daily_data(stock_code, start_date, end_date)
            if not df.empty:
                return df, "Tencent"
        except Exception as e:
            logger.warning(f"Tencent 获取 {stock_code} 失败: {e}")
        
        return None, "所有数据源均失败"
    
    def fetch_realtime_quote(self, stock_code: str) -> Optional[Dict]:
        """
        获取实时行情数据
        
        Args:
            stock_code: 股票代码
            
        Returns:
            行情字典或 None
        """
        try:
            quote = self.yfinance_fetcher.get_realtime_quote(stock_code)
            if quote:
                return {
                    'price': quote.price,
                    'change_pct': quote.change_pct,
                    'pre_close': quote.pre_close,
                    'name': quote.name,
                    'currency': quote.currency
                }
        except Exception as e:
            logger.warning(f"获取实时行情失败: {e}")
        
        return None
    
    def fetch_us_indices(self) -> Optional[List[Dict]]:
        """
        获取美股主要指数
        
        Returns:
            指数列表
        """
        try:
            indices = self.yfinance_fetcher.get_main_indices(region="us")
            return indices
        except Exception as e:
            logger.warning(f"获取美股指数失败: {e}")
            return None


def analyze_weekly_trend(df: pd.DataFrame) -> str:
    """
    分析近一周趋势
    
    Args:
        df: 日线数据
        
    Returns:
        趋势描述（上涨/下跌/震荡）
    """
    if len(df) < 5:
        return "数据不足"
    
    # 获取最近5个交易日
    recent = df.tail(5)
    
    # 计算首尾价格变化
    first_close = recent.iloc[0]['close']
    last_close = recent.iloc[-1]['close']
    
    # 计算波动幅度
    high = recent['high'].max()
    low = recent['low'].min()
    avg_close = recent['close'].mean()
    
    # 判断趋势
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
    """
    分析异常波动原因
    
    Args:
        stock_name: 股票名称
        change_pct: 涨跌幅（百分比）
        
    Returns:
        分析文本或 None
    """
    abs_change = abs(change_pct)
    if abs_change <= 3:
        return None
    
    analysis = f"⚠️ 异常波动（{change_pct:.2f}%）\n\n可能原因分析：\n"
    
    if stock_name in ["比亚迪", "比亚迪电子"]:
        analysis += "- **行业趋势**：新能源汽车市场竞争加剧，特斯拉降价压力持续\n"
        analysis += "- **产品周期**：近期发布的新款车型市场反馈待观察\n"
        analysis += "- **政策影响**：国内新能源车补贴退坡政策影响利润预期\n"
        
    elif stock_name in ["特斯拉", "Tesla"]:
        analysis += "- **财报影响**：市场关注毛利率变化和FSD进展\n"
        analysis += "- **产品发布**：Cybertruck交付进展及新车型计划\n"
        analysis += "- **行业趋势**：全球电动车市场增速放缓，价格战持续\n"
        
    elif stock_name in ["谷歌A", "谷歌C", "Google", "Alphabet"]:
        analysis += "- **AI竞争**：与微软在AI领域的竞争加剧\n"
        analysis += "- **监管压力**：反垄断调查持续影响市场情绪\n"
        analysis += "- **云业务**：云计算业务增速不及预期\n"
        
    else:
        analysis += "- **市场整体情绪**：大盘波动带动个股\n"
        
    return analysis


def fetch_stock_data(fetcher: StockFetcher, stock_info: Dict) -> Dict:
    """
    获取单只股票的数据
    
    Args:
        fetcher: 数据获取器
        stock_info: 股票信息
        
    Returns:
        股票数据字典
    """
    stock_code = stock_info['code']
    stock_name = stock_info['name']
    
    result = {
        'name': stock_name,
        'code': stock_code,
        'current_price': None,
        'yesterday_change_pct': None,
        'weekly_trend': None,
        'data_source': None,
        'error': None,
        'abnormal_analysis': None,
        'currency': None
    }
    
    # 获取日线数据（用于计算趋势）
    df, data_source = fetcher.fetch_daily_data(stock_code, days=10)
    
    if df is None:
        result['error'] = data_source
        return result
    
    result['data_source'] = data_source
    
    # 获取最近两个交易日的数据
    if len(df) >= 2:
        yesterday = df.iloc[-2]
        today = df.iloc[-1]
        
        result['current_price'] = round(float(today['close']), 2)
        result['yesterday_change_pct'] = round(float(yesterday['pct_chg']), 2)
        
        # 分析异常波动
        if abs(result['yesterday_change_pct']) > 3:
            result['abnormal_analysis'] = analyze_abnormal_fluctuation(
                stock_name, result['yesterday_change_pct']
            )
        
        # 分析周趋势
        result['weekly_trend'] = analyze_weekly_trend(df)
        
        # 获取货币信息
        quote = fetcher.fetch_realtime_quote(stock_code)
        if quote:
            result['currency'] = quote.get('currency', 'USD')
            
    else:
        result['error'] = "数据不足"
        
    return result


def generate_report(stocks_data: List[Dict], indices_data: Optional[List[Dict]], date_str: str) -> str:
    """
    生成报告文本
    
    Args:
        stocks_data: 股票数据列表
        indices_data: 指数数据列表
        date_str: 日期字符串
        
    Returns:
        报告文本
    """
    report = f"# 股票行情日报 {date_str}\n\n"
    
    # 股票数据
    for stock in stocks_data:
        report += f"## {stock['name']} ({stock['code']})\n\n"
        
        if stock.get('error'):
            report += f"- **数据获取失败**: {stock['error']}\n\n"
            continue
            
        report += f"- **当前价格**: {stock['current_price']} {stock.get('currency', '')}\n"
        report += f"- **昨日涨跌幅**: {stock['yesterday_change_pct']:.2f}%\n"
        report += f"- **近一周趋势**: {stock['weekly_trend']}\n"
        report += f"- **数据来源**: {stock['data_source']}\n\n"
        
        if stock.get('abnormal_analysis'):
            report += stock['abnormal_analysis'] + "\n\n"
    
    # 大盘概况
    report += "## 📊 今日大盘概况\n\n"
    
    if indices_data:
        for index in indices_data:
            name = index.get('name', '未知指数')
            code = index.get('code', '')
            current = index.get('current', 0)
            change_pct = index.get('change_pct', 0)
            
            report += f"- **{name} ({code})**: {current:.2f} 点，{change_pct:.2f}%\n"
    else:
        report += "- **数据获取失败**: 无法获取美股指数数据\n"
    
    report += "\n---\n"
    report += "*报告生成时间: " + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + "*"
    
    return report


def main():
    """主函数"""
    date_str = datetime.now().strftime('%Y%m%d')
    report_file = f'/workspace/stock_report_{date_str}.md'
    
    # 股票列表
    stocks_to_fetch = [
        {'name': '比亚迪', 'code': '002594'},
        {'name': '特斯拉', 'code': 'TSLA'},
        {'name': '谷歌', 'code': 'GOOGL'},
    ]
    
    logger.info(f"开始获取股票数据，报告将保存到: {report_file}")
    
    fetcher = StockFetcher()
    stocks_data = []
    all_failed = True
    
    # 获取每只股票的数据（带重试）
    for stock_info in stocks_to_fetch:
        logger.info(f"正在获取 {stock_info['name']} ({stock_info['code']}) 的数据...")
        
        max_retries = 3
        last_error = None
        
        for attempt in range(max_retries):
            data = fetch_stock_data(fetcher, stock_info)
            
            if not data.get('error'):
                stocks_data.append(data)
                all_failed = False
                logger.info(f"成功获取 {stock_info['name']} 的数据")
                break
                
            last_error = data.get('error')
            logger.warning(f"第 {attempt + 1} 次尝试失败: {last_error}")
            
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # 指数退避
                logger.info(f"等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)
        else:
            # 所有重试都失败
            data = {
                'name': stock_info['name'],
                'code': stock_info['code'],
                'error': f"重试 {max_retries} 次均失败，最后错误: {last_error}"
            }
            stocks_data.append(data)
            logger.error(f"所有重试均失败，记录错误: {data['error']}")
    
    # 获取大盘指数（带重试）
    indices_data = None
    max_retries = 3
    
    for attempt in range(max_retries):
        indices_data = fetcher.fetch_us_indices()
        
        if indices_data:
            logger.info(f"成功获取美股指数数据")
            break
            
        logger.warning(f"第 {attempt + 1} 次获取美股指数失败")
        
        if attempt < max_retries - 1:
            wait_time = 2 ** attempt
            time.sleep(wait_time)
    else:
        logger.error("所有重试均失败，无法获取美股指数数据")
    
    # 生成报告
    if all_failed:
        report = f"# 股票行情日报 {date_str}\n\n"
        report += "## 今日数据获取完全失败\n\n"
        report += "错误摘要：\n"
        for stock in stocks_data:
            report += f"- {stock['name']} ({stock['code']}): {stock['error']}\n"
        report += "\n- 美股指数：无法获取\n"
    else:
        report = generate_report(stocks_data, indices_data, date_str)
    
    # 保存报告
    try:
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report)
        logger.info(f"报告已成功保存到: {report_file}")
    except Exception as e:
        logger.error(f"保存报告失败: {e}")
        print(f"报告内容:\n{report}")
    
    # 打印报告内容
    print("\n" + "="*60)
    print(report)
    print("="*60)


if __name__ == '__main__':
    main()