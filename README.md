# FinLens · 财报分析引擎

面向**二级市场投资者、PEVC 从业者与未上市企业管理层**的财务分析辅助工具。一套分析引擎，两个数据入口：

1. **股票代码入口**：输入 A股 / 港股代码，自动拉取多期年度报告，归一化后进入分析引擎。
2. **上传报表入口**：按标准模板填写三大报表 Excel（适用于未上市企业或非公开数据），使用同一引擎分析。

> 定位：**财务研究与辅助分析工具**。所有输出仅供研究参考，不构成投资建议。

---

## 演示视频

一段 57 秒的端到端演示，依次展示股票代码入口（A股贵州茅台 / 港股腾讯控股）与上传报表入口：

- 在线观看 / 下载：[`demo_video/FinLens_Demo.mp4`](demo_video/FinLens_Demo.mp4)（H.264，1280×800，英文字幕）
- 录制与复现脚本见 [`demo_video/`](demo_video/)：`fetch_fixtures.py` 抓取真实数据 → `record.py` 驱动浏览器录制 → ffmpeg 转码。录制时对分析接口做本地 fixture 拦截，画面展示真实结果但不依赖录制时的网络状态。

---

## 快速开始

```bash
pip install -r requirements.txt
python run.py
```

浏览器打开 `http://127.0.0.1:8000`。无需 Node、无需前端构建步骤。

运行离线测试：

```bash
python tests/test_engine.py
```

---

## 功能

| 模块 | 内容 |
|---|---|
| 数据归一化 | 两种数据源统一映射到 25 个标准财务科目；缺失科目以 `None` 降级处理 |
| 比率计算 | 营收/利润同比、毛利率、净利率、ROE、ROA、流动/速动比率、资产负债率、利息保障倍数、应收/存货/总资产周转率 |
| 杜邦分解 | ROE = 净利率 × 总资产周转率 × 权益乘数 |
| 现金质量 | 经营现金流/归母净利润、自由现金流 |
| 红旗检测 | 存贷双高、应收激增、存货激增、利润与现金流背离、商誉占比、毛利率异常波动、高杠杆、短期偿债压力、增收不增现金（9 类规则） |
| 五维评分 | 盈利能力 / 成长能力 / 偿债安全 / 营运效率 / 现金质量，分段打分后加权平均 |
| 可视化 | 趋势图、利润率走势、杠杆与现金含量、雷达图、比率明细表 |
| 导出 | 浏览器打印为 PDF |

---

## 技术架构

```
finlens/
├── run.py                      # 一条命令启动
├── backend/
│   ├── app.py                  # FastAPI 接口 + 静态页面托管
│   ├── models.py               # CompanyData 标准数据模型
│   ├── datasource/
│   │   ├── a_share.py          # A股：东方财富财报接口（akshare）
│   │   ├── hk_share.py         # 港股：东方财富港股财报，长表转宽表
│   │   └── upload.py           # Excel 模板生成与解析
│   └── engine/
│       ├── ratios.py           # 纯函数比率计算
│       ├── redflags.py         # 可解释规则库
│       └── report.py           # 报告组装与中文摘要
├── frontend/                   # 原生 HTML/CSS/JS + 本地 ECharts
└── tests/                      # 离线单测与测试数据生成器
```

**API**：`GET /api/health`、`GET /api/template`、`POST /api/analyze/stock`、`POST /api/analyze/upload`

---

## 设计取舍

- **规则引擎而非黑箱模型**：每条红旗都给出触发依据与核查建议，可复核、可讲解。
- **标准化中间层**：数据接入与分析解耦，新增数据源只需实现归一化适配器。
- **数据缺失降级**：任何科目缺失都不会中断分析，相关指标显示「—」并在摘要中提示。
- **前端零构建**：避免复杂工程链，便于本地演示与代码走读。
- **年报口径**：股票代码模式仅取年度报告，避免季度累计数据造成的同比口径混乱。

---

## 使用与申请文书表述建议

- 可写：「开发了一款面向投资者与管理层的财报辅助分析工具，设计双入口数据架构，将公开接口数据与用户上传数据归一化为统一模型，并通过可解释规则引擎输出财务比率、杜邦分解与异常信号。」
- 避免写：「自动给出投资建议」「AI 智能荐股」等表述。
- GitHub 建议**分阶段提交**（数据层 → 引擎层 → 前端 → 测试文档），保留自然的开发轨迹。
- 面试前请阅读 `CODE_WALKTHROUGH.md`，确保能逐模块讲解。

---

## Data Source & Disclaimer

- 股票代码模式的财务数据来自上市公司**公开披露的定期报告**，通过开源库 `akshare` 获取（底层为东方财富公开数据接口），并在报告中标注来源。
- 本项目定位为**本地研究与教学工具**：出于对第三方数据使用条款的谨慎考虑，**未对外公开部署**，仅用于本地演示与学习。
- 所有输出为规则引擎基于公开数据的计算结果，**不构成任何投资建议**。
- 若未来产品化，将改用官方披露平台（如巨潮资讯）数据源或取得相应数据授权。

英文版（便于国际招生官阅读）：

> Financial data is sourced from public periodic reports disclosed by listed companies, retrieved via the open-source `akshare` library. This project is a local research and educational tool only — it is not publicly deployed and does not provide investment advice. For production use, replace the data layer with official disclosure sources (e.g. CNINFO) or obtain proper licensing.

---

## 局限性

- 公开接口依赖第三方数据商，字段名称可能随上游调整；港股报表科目名称以数据商披露为准。
- 未比较公告日期，因此不做严格意义上的前视偏差控制；如需事件研究应加入公告日字段。
- 评分阈值为经验分段，不构成行业中性或统计检验结果。
- 全部输出仅供研究与辅助分析，不构成投资建议。
