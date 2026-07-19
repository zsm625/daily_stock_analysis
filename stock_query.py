#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票数据查询脚本
"""

import logging
import sys
import os
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List

sys.path.insert(0, '/workspace')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class StockQuery:
    def __init__(self):
        from data_provider.base import DataFetcherManager
        self.manager = DataFetcherManager()

    def get_realtime_quote_with_retry(self, stock_code: str, max_retries: int = 3) -> Optional[Dict[str, Any]]:
        for attempt in range(max_retries):
            try:
                quote = self.manager.get_realtime_quote(stock_code)
                if quote is not None:
                    return {
                        'stock_code': stock_code,
                        'stock_name': getattr(quote, 'name', ''),
                        'current_price': getattr(quote, 'price', 0.0),
                        'change': getattr(quote, 'change_amount', None),
                        'change_percent': getattr(quote, 'change_pct', None),
                        'prev_close': getattr(quote, 'pre_close', None),
                        'open': getattr(quote, 'open_price', None),
                        'high': getattr(quote, 'high', None),
                        'low': getattr(quote, 'low', None),
                        'volume': getattr(quote, 'volume', None),
                        'currency': getattr(quote, 'currency', 'USD'),
                    }
            except Exception as e:
                logger.warning(f"获取 {stock_code} 实时行情失败 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    import time
                    time.sleep(2 ** attempt)
        return None

    def get_daily_data_with_retry(self, stock_code: str, days: int = 10, max_retries: int = 3) -> Optional[Dict[str, Any]]:
        for attempt in range(max_retries):
            try:
                df, source = self.manager.get_daily_data(stock_code, days=days)
                if df is not None and not df.empty:
                    data = []
                    for _, row in df.iterrows():
                        date_val = row.get("date")
                        if hasattr(date_val, "strftime"):
                            date_str = date_val.strftime("%Y-%m-%d")
                        else:
                            date_str = str(date_val)
                        data.append({
                            'date': date_str,
                            'close': float(row.get('close', 0)),
                            'pct_chg': float(row.get('pct_chg', 0)) if row.get('pct_chg') else None,
                        })
                    return {
                        'stock_code': stock_code,
                        'data': data,
                        'source': source,
                    }
            except Exception as e:
                logger.warning(f"获取 {stock_code} 历史数据失败 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    import time
                    time.sleep(2 ** attempt)
        return None

    def get_main_indices(self, region: str = "us") -> Optional[List[Dict[str, Any]]]:
        from data_provider.yfinance_fetcher import YfinanceFetcher
        fetcher = YfinanceFetcher()
        try:
            indices = fetcher.get_main_indices(region)
            return indices
        except Exception as e:
            logger.warning(f"获取 {region} 指数失败: {e}")
            return None

    def analyze_weekly_trend(self, daily_data: List[Dict]) -> str:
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

    def analyze_abnormal_fluctuation(self, stock_name: str, change_percent: float) -> Optional[str]:
        if abs(change_percent) <= 3:
            return None

        if change_percent > 0:
            direction = "上涨"
        else:
            direction = "下跌"

        analysis = f"⚠️ 异常波动：{stock_name} 单日{direction}{abs(change_percent):.2f}%\n\n"

        if stock_name in ["比亚迪", "BYD"]:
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

        elif stock_name in ["特斯拉", "Tesla", "TSLA"]:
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

        elif stock_name in ["谷歌", "Google", "GOOGL", "Alphabet"]:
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

    def generate_report(self, stocks: List[Dict], indices: Optional[List[Dict]], failures: List[Dict]) -> str:
        today = datetime.now().strftime("%Y年%m月%d日")
        report = f"# 股票行情日报\n\n**日期**: {today}\n\n"

        report += "---\n\n"
        report += "## 个股行情\n\n"

        for stock in stocks:
            report += f"### {stock['name']} ({stock['code']})\n\n"
            report += f"- **当前价格**: {stock['currency']} {stock['current_price']:.2f}\n"
            report += f"- **昨日涨跌幅**: {stock['change_percent']:+.2f}%\n"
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
    query = StockQuery()

    stocks_config = [
        {'name': '比亚迪', 'code': 'HK01211', 'currency': 'HKD'},
        {'name': '特斯拉', 'code': 'TSLA', 'currency': 'USD'},
        {'name': '谷歌', 'code': 'GOOGL', 'currency': 'USD'},
    ]

    stocks_result = []
    failures = []

    for config in stocks_config:
        logger.info(f"正在获取 {config['name']} ({config['code']}) 的数据...")

        quote = query.get_realtime_quote_with_retry(config['code'])

        if quote is None:
            failures.append({
                'name': config['name'],
                'code': config['code'],
                'reason': '实时行情获取失败（已重试3次）',
            })
            continue

        daily_data = query.get_daily_data_with_retry(config['code'], days=10)

        if daily_data is None:
            weekly_trend = "历史数据获取失败"
        else:
            weekly_trend = query.analyze_weekly_trend(daily_data['data'])

        abnormal_analysis = None
        if quote.get('change_percent') is not None:
            abnormal_analysis = query.analyze_abnormal_fluctuation(
                config['name'], quote['change_percent']
            )

        stocks_result.append({
            'name': config['name'],
            'code': config['code'],
            'current_price': quote['current_price'],
            'change_percent': quote['change_percent'],
            'weekly_trend': weekly_trend,
            'currency': quote.get('currency', config['currency']),
            'abnormal_analysis': abnormal_analysis,
        })

    logger.info("正在获取大盘指数数据...")
    indices = query.get_main_indices("us")

    report = query.generate_report(stocks_result, indices, failures)

    today_str = datetime.now().strftime("%Y%m%d")
    report_path = f"/workspace/stock_report_{today_str}.md"

    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)

    print(f"报告已保存到: {report_path}")
    print("\n" + "="*60)
    print(report)


if __name__ == "__main__":
    main()