"""
命令行工具入口
Command Line Interface for Price Scraper
"""

import asyncio
import argparse
import json
import sys
import os
from pathlib import Path
from typing import List, Optional
from datetime import datetime

# 添加父目录到路径以支持相对导入
sys.path.insert(0, str(Path(__file__).parent.parent))

from price_scraper.models import Platform, ScrapeResult
from price_scraper.scraper import scrape_all_platforms, generate_sample_data, ScraperFactory


def print_banner():
    """打印横幅"""
    banner = """
╔═══════════════════════════════════════════════════════════╗
║     电商商品价格采集与对比工具 v1.0                         ║
║     E-commerce Price Scraper & Comparator                 ║
╠═══════════════════════════════════════════════════════════╣
║  支持平台: 京东 | 淘宝 | 拼多多                            ║
║  功能: 批量采集 | 价格排序 | 横向对比 | 性价比推荐           ║
╚═══════════════════════════════════════════════════════════╝
    """
    print(banner)


def print_result_summary(result: ScrapeResult):
    """打印结果摘要"""
    print("\n" + "=" * 60)
    print(f"📊 采集结果摘要")
    print("=" * 60)
    print(f"关键词: {result.keyword}")
    print(f"商品总数: {result.total_count}")
    print(f"采集耗时: {result.duration:.2f}秒")
    print(f"采集平台: {', '.join(p.value for p in result.platforms)}")

    if result.errors:
        print(f"错误信息: {len(result.errors)}条")
        for err in result.errors[:3]:
            print(f"  - {err}")

    stats = result.get_statistics()
    if stats:
        print("\n📈 价格统计:")
        print(f"  最低价: ¥{stats['price_range']['min']:.2f}")
        print(f"  最高价: ¥{stats['price_range']['max']:.2f}")
        print(f"  平均价: ¥{stats['price_range']['avg']:.2f}")
        print(f"  中位数: ¥{stats['price_range']['median']:.2f}")
        print(f"  总销量: {stats['total_sales']:,}")

    print("\n🏷️  平台分布:")
    for platform, count in stats.get('platforms', {}).items():
        print(f"  {platform}: {count}件")


def print_product_list(result: ScrapeResult, limit: int = 20, sort_by: str = "price"):
    """打印商品列表"""
    if sort_by == "price":
        result.sort_by_price()
    elif sort_by == "sales":
        result.sort_by_sales()
    elif sort_by == "value":
        result.sort_by_value()

    print("\n" + "=" * 100)
    print(f"{'排名':^4} | {'商品名称':^30} | {'价格':^10} | {'销量':^10} | {'店铺':^15} | {'平台':^8}")
    print("-" * 100)

    for i, product in enumerate(result.products[:limit], 1):
        name = product.name[:28] + ".." if len(product.name) > 30 else product.name
        store = product.store_name[:13] + ".." if len(product.store_name) > 15 else product.store_name

        value_tag = "⭐" if product.value_score > 100 else ""
        price_str = f"¥{product.price:.2f}"
        sales_str = f"{product.sales:,}" if product.sales else "N/A"

        print(f"{i:^4} | {name:<30} | {price_str:>10} | {sales_str:>10} | {store:<15} | {product.platform.value:^8} {value_tag}")

    if result.total_count > limit:
        print(f"\n... 还有 {result.total_count - limit} 件商品")


async def scrape_keyword(
    keyword: str,
    platforms: Optional[List[str]] = None,
    pages: int = 2,
    output: Optional[str] = None,
    sample: bool = False
):
    """执行采集"""
    print(f"\n🔍 正在采集关键词: {keyword}")

    if sample:
        print("📦 使用示例数据模式...")
        result = generate_sample_data(keyword)
    else:
        platform_list = None
        if platforms:
            platform_list = [Platform(p) for p in platforms]

        result = await scrape_all_platforms(
            keyword,
            pages=pages,
            platforms=platform_list
        )

    # 数据处理
    result.deduplicate()

    # 打印摘要
    print_result_summary(result)

    # 打印商品列表
    print_product_list(result, limit=20, sort_by="price")

    # 保存结果
    if output:
        output_path = Path(output)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(result.to_json())
        print(f"\n💾 结果已保存到: {output_path}")

    # 打印JSON格式结果
    print("\n📋 JSON格式结果:")
    print(result.to_json()[:500] + "..." if len(result.to_json()) > 500 else result.to_json())

    return result


def main():
    """主入口"""
    parser = argparse.ArgumentParser(
        description="电商商品价格采集与对比工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s iPhone 15                    # 采集iPhone 15
  %(prog)s 小米手机 -p jd taobao         # 只采集京东和淘宝
  %(prog)s --sample 华为                 # 使用示例数据
  %(prog)s -o results.json 耳机         # 保存结果到JSON
        """
    )

    parser.add_argument('keyword', nargs='?', help='搜索关键词')
    parser.add_argument('-p', '--platforms', nargs='+', choices=['jd', 'taobao', 'pinduoduo'],
                        help='指定采集平台')
    parser.add_argument('--pages', type=int, default=2, help='每平台采集页数(默认2)')
    parser.add_argument('-o', '--output', help='结果输出文件路径(JSON格式)')
    parser.add_argument('--sample', action='store_true', help='使用内置示例数据')
    parser.add_argument('--limit', type=int, default=20, help='显示商品数量(默认20)')
    parser.add_argument('--sort', choices=['price', 'sales', 'value'], default='price',
                        help='排序方式(默认价格)')

    args = parser.parse_args()

    print_banner()

    if not args.keyword and not args.sample:
        parser.print_help()
        print("\n💡 使用示例:")
        print("  price-scraper iPhone 15")
        print("  price-scraper --sample 小米手机")
        sys.exit(1)

    keyword = args.keyword or "iPhone 15"

    try:
        result = asyncio.run(scrape_keyword(
            keyword=keyword,
            platforms=args.platforms,
            pages=args.pages,
            output=args.output,
            sample=args.sample
        ))

        # 按指定方式排序显示
        print_product_list(result, limit=args.limit, sort_by=args.sort)

        sys.exit(0)

    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断采集")
        sys.exit(130)
    except Exception as e:
        print(f"\n\n❌ 错误: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
