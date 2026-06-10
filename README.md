# 电商商品价格采集与对比工具

支持京东、淘宝、拼多多三大主流电商平台的批量价格采集、数据对比与分析。

**无需安装额外依赖** - 使用Python标准库实现

## 项目结构

```
电商/
├── price_scraper/          # Python爬虫核心模块
│   ├── __init__.py
│   ├── models.py           # 数据模型定义
│   ├── scraper.py          # 爬虫核心逻辑
│   ├── cli.py              # CLI命令行入口
│   └── main.py             # 主入口
├── web/                    # Web可视化界面
│   ├── app.py              # 内置HTTP服务器
│   └── templates/
│       └── index.html      # 前端页面 (ECharts图表)
└── README.md               # 使用说明
```

## 使用方式

### 1. 命令行工具

```bash
# 基本搜索（使用示例数据）
python price_scraper\cli.py --sample "iPhone 15"

# 指定平台
python price_scraper\cli.py "小米手机" -p jd taobao

# 保存结果到JSON
python price_scraper\cli.py -o results.json "耳机"

# 排序方式（price/sales/value）
python price_scraper\cli.py --sort sales "运动鞋"
```

### 2. Web可视化界面

```bash
python web\app.py
```

然后在浏览器打开 http://127.0.0.1:5000

## 功能特性

- **多平台采集**: 京东、淘宝、拼多多
- **数据清洗**: 自动去重、排序
- **统计分析**: 价格分布、平台对比
- **可视化**: ECharts图表展示
- **性价比推荐**: ⭐智能标注高性价比商品

## 数据字段

| 字段 | 说明 |
|------|------|
| name | 商品名称 |
| price | 当前价格 |
| original_price | 原价 |
| sales | 销量 |
| store_name | 店铺名称 |
| store_rating | 店铺评分 |
| platform | 平台 (jd/taobao/pinduoduo) |
| url | 商品链接 |
| discount | 折扣力度 |
| value_score | 性价比评分 |

## 算法说明

**性价比评分** = `(销量 × 0.1 + 店铺评分 × 100) / 价格`

评分越高表示商品的性价比越优秀。
