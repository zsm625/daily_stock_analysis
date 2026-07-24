# 股票行情日报

**日期**: 2026年07月24日

---

## 比亚迪 (002594)

- **当前价格**: 92.65
- **昨日涨跌幅**: 1.18%
- **近一周趋势**: 震荡

---

## 特斯拉 (TSLA)

- **获取失败**: API 限流与网络连接错误
- **失败详情**: 
  - 东方财富接口：连接超时（Errno 99: Cannot assign requested address）
  - 新浪财经接口：HTTP 403 Forbidden
  - yfinance：Too Many Requests（API 限流）

---

## 谷歌A (GOOGL)

- **获取失败**: API 限流与网络连接错误
- **失败详情**:
  - 东方财富接口：连接超时（Errno 99: Cannot assign requested address）
  - 新浪财经接口：HTTP 403 Forbidden
  - yfinance：Too Many Requests（API 限流）

---

## 今日大盘概况（美股）

- **获取失败**: 无法获取美股指数数据
- **失败详情**:
  - 东方财富接口：连接超时（Errno 99: Cannot assign requested address）
  - yfinance：Too Many Requests（API 限流）

---

## 错误汇总

| 数据源 | 状态 | 错误类型 |
|--------|------|----------|
| 东方财富美股接口 | 不可用 | 网络连接超时 |
| 新浪财经美股接口 | 不可用 | 403 Forbidden |
| Yahoo Finance (yfinance) | 不可用 | API 限流 |
| Yahoo Finance CSV API | 不可用 | 403 Forbidden |
| Stooq | 不可用 | 404 Not Found |
| 腾讯财经（A股） | 可用 | 正常 |

**备注**: 本次数据获取中，仅 A 股数据（比亚迪）成功获取。所有美股数据源（东方财富、新浪财经、yfinance、Stooq）均出现访问问题，可能是由于网络环境限制或 API 限流导致。建议稍后重试或检查网络连接。
