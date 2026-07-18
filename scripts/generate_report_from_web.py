import json
from datetime import datetime


def generate_report():
    today = datetime.now().strftime("%Y-%m-%d")
    date_str = datetime.now().strftime("%Y%m%d")
    
    stocks_data = [
        {
            "name": "比亚迪",
            "code": "002594",
            "market": "A股",
            "price": 93.47,
            "change_pct": -0.71,
            "currency": "CNY",
            "price_source": "新浪财经",
            "week_trend": "震荡",
            "trend_reason": "近一周股价在91-96元区间波动，整体幅度约5%",
            "abnormal": False
        },
        {
            "name": "特斯拉",
            "code": "TSLA",
            "market": "美股",
            "price": 379.92,
            "change_pct": -2.85,
            "currency": "USD",
            "price_source": "FX168",
            "week_trend": "下跌",
            "trend_reason": "近一周从约$395下跌至$379.92，跌幅约3.8%",
            "abnormal": False
        },
        {
            "name": "谷歌",
            "code": "GOOGL",
            "market": "美股",
            "price": 345.80,
            "change_pct": -2.27,
            "currency": "USD",
            "price_source": "FX168",
            "week_trend": "下跌",
            "trend_reason": "近一周从约$353.81下跌至$345.80，跌幅约2.3%",
            "abnormal": False
        }
    ]
    
    indices_data = [
        {
            "name": "标普500指数",
            "code": "^GSPC",
            "price": 7467.97,
            "change_pct": -0.87,
            "week_change": -1.42,
            "source": "InteractiveCrypto"
        },
        {
            "name": "纳斯达克综合指数",
            "code": "^IXIC",
            "price": 25578.24,
            "change_pct": -1.17,
            "week_change": -2.9,
            "source": "InteractiveCrypto"
        }
    ]
    
    errors = []
    
    report = f"""# 股票行情日报

**生成时间**: {today}

---

## 个股行情

"""
    
    for stock in stocks_data:
        report += f"""### {stock['name']} ({stock['code']})

| 项目 | 数值 |
|---|---|
| 当前价格 | {stock['price']} {stock['currency']} |
| 昨日涨跌幅 | {stock['change_pct']:+.2f}% |
| 近一周趋势 | {stock['week_trend']} |
| 数据来源 | {stock['price_source']} |

**趋势说明**: {stock['trend_reason']}

"""
    
    report += """---

## 大盘概况（美股）

| 指数 | 当前点数 | 当日涨跌幅 | 近一周涨跌幅 |
|---|---|---|---|
"""
    
    for index in indices_data:
        report += f"| {index['name']} | {index['price']} | {index['change_pct']:+.2f}% | {index['week_change']:+.2f}% |\n"
    
    report += """
**今日概况**: 美股三大指数全线收跌，科技股集体承压。标普500指数下跌0.87%，纳斯达克综合指数下跌1.17%。本周纳指累计下跌约2.9%，市场担忧AI股估值过高以及地缘政治紧张局势。

---

## 错误汇总

"""
    
    if errors:
        for error in errors:
            report += f"- {error}\n"
    else:
        report += "无\n"
    
    report_path = f"/workspace/stock_report_{date_str}.md"
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"报告已保存到: {report_path}")
    print("=" * 50)
    print(report)
    print("=" * 50)


if __name__ == "__main__":
    generate_report()