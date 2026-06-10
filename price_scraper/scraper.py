"""
电商平台爬虫核心模块
Core scraping logic for e-commerce platforms
"""

import re
import time
import random
import asyncio
from typing import List, Optional, Dict, Any
from abc import ABC, abstractmethod
from urllib.parse import quote, urlencode
from urllib.request import urlopen, Request
import json

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from price_scraper.models import Product, Platform, ScrapeResult, PriceHistory


class BaseScraper(ABC):
    """爬虫基类"""

    def __init__(self, platform: Platform, timeout: int = 30):
        self.platform = platform
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }

    @abstractmethod
    async def search(self, keyword: str, page: int = 1, page_size: int = 20) -> List[Product]:
        """搜索商品 - 子类必须实现"""
        pass

    def fetch_url(self, url: str, params: dict = None) -> Optional[str]:
        """同步获取URL内容"""
        try:
            if params:
                url = url + "?" + urlencode(params)
            req = Request(url, headers=self.headers)
            with urlopen(req, timeout=self.timeout) as response:
                return response.read().decode('utf-8', errors='ignore')
        except Exception as e:
            print(f"Fetch error: {e}")
            return None

    async def batch_search(self, keyword: str, pages: int = 3, delay: float = 1.0) -> ScrapeResult:
        """批量搜索"""
        result = ScrapeResult(keyword=keyword, platforms=[self.platform])
        start_time = time.time()

        try:
            for page in range(1, pages + 1):
                try:
                    products = await self.search(keyword, page)
                    for product in products:
                        result.add_product(product)

                    if page < pages:
                        await asyncio.sleep(delay + random.uniform(0.5, 1.5))
                except Exception as e:
                    result.add_error(f"Page {page} error: {str(e)}")

        except Exception as e:
            result.add_error(f"Batch search error: {str(e)}")
        finally:
            result.duration = time.time() - start_time

        return result


class JDScraper(BaseScraper):
    """京东爬虫"""

    def __init__(self, timeout: int = 30):
        super().__init__(Platform.JD, timeout)
        self.base_url = "https://search.jd.com/Search"

    async def search(self, keyword: str, page: int = 1, page_size: int = 20) -> List[Product]:
        """京东搜索"""
        products = []
        params = {
            "keyword": keyword,
            "enc": "utf-8",
            "page": page,
            "s": (page - 1) * page_size + 1,
            "click": 0,
        }

        try:
            html = self.fetch_url(self.base_url, params)
            if not html:
                print(f"JD: No HTML response for keyword '{keyword}'")
                return products

            # 简单的HTML解析
            items = self._extract_items(html, '.gl-item')
            if not items:
                print(f"JD: No items found in HTML (keyword: {keyword}, page: {page})")
            
            for item_html in items:
                try:
                    product = self._parse_item(item_html)
                    if product:
                        products.append(product)
                except Exception as e:
                    print(f"JD: Failed to parse item: {e}")
                    continue

        except Exception as e:
            print(f"JD search error: {e}")

        return products

    def _extract_items(self, html: str, selector: str) -> List[str]:
        """简单的HTML解析 - 提取商品块"""
        # 这里简化处理，实际项目建议用BeautifulSoup
        items = []
        pattern = re.compile(r'<li class="gl-item"(.*?)</li>', re.DOTALL)
        matches = pattern.findall(html)
        for match in matches:
            items.append('<li class="gl-item">' + match + '</li>')
        return items

    def _parse_item(self, item_html: str) -> Optional[Product]:
        """解析京东商品条目"""
        try:
            # 提取商品名称
            name_match = re.search(r'<em>(.*?)</em>', item_html, re.DOTALL)
            name = name_match.group(1) if name_match else ""
            name = re.sub(r'<[^>]+>', '', name).strip()

            # 提取价格
            price_match = re.search(r'<i class="J_${price_}">(.*?)</i>', item_html) or \
                          re.search(r'<strong class="J_${price_}">(.*?)</strong>', item_html)
            price_text = price_match.group(1) if price_match else "0"
            price = float(re.sub(r'[^\d.]', '', price_text)) if price_text else 0

            # 提取销量
            sales_match = re.search(r'<a class="deal-cnt".*?>([\d.]+)</a>', item_html)
            sales_text = sales_match.group(1) if sales_match else "0"
            sales = self._parse_sales(sales_text)

            # 提取店铺
            shop_match = re.search(r'<a class="p-shop".*?>(.*?)</a>', item_html, re.DOTALL)
            shop_name = shop_match.group(1) if shop_match else ""
            shop_name = re.sub(r'<[^>]+>', '', shop_name).strip()

            # 提取链接
            link_match = re.search(r'<a class="p-name".*?href="(.*?)"', item_html)
            url = "https:" + link_match.group(1) if link_match else ""

            if not name:
                return None

            return Product(
                name=name,
                price=price,
                sales=sales,
                store_name=shop_name,
                store_rating=4.5,
                platform=Platform.JD,
                url=url
            )
        except Exception:
            return None

    def _parse_sales(self, text: str) -> int:
        """解析销量"""
        if not text:
            return 0
        text = text.replace("+", "").replace("万", "0000").replace("件", "")
        match = re.search(r'([\d.]+)', text)
        return int(float(match.group(1))) if match else 0


class TaobaoScraper(BaseScraper):
    """淘宝爬虫"""

    def __init__(self, timeout: int = 30):
        super().__init__(Platform.TAOBAO, timeout)
        self.base_url = "https://s.taobao.com/search"

    async def search(self, keyword: str, page: int = 1, page_size: int = 20) -> List[Product]:
        """淘宝搜索"""
        products = []
        params = {
            "q": keyword,
            "sort": "sale-desc",
            "pageSize": page_size,
            "page": page,
        }

        try:
            html = self.fetch_url(self.base_url, params)
            if not html:
                return products

            # 提取商品列表
            items = self._extract_items(html)
            for item_html in items:
                try:
                    product = self._parse_item(item_html)
                    if product:
                        products.append(product)
                except Exception:
                    continue

        except Exception as e:
            print(f"Taobao search error: {e}")

        return products

    def _extract_items(self, html: str) -> List[str]:
        """提取商品块"""
        items = []
        pattern = re.compile(r'<div class="item"(.*?)</div>\s*</div>', re.DOTALL)
        matches = pattern.findall(html)
        for match in matches:
            items.append('<div class="item">' + match + '</div></div>')
        return items

    def _parse_item(self, item_html: str) -> Optional[Product]:
        """解析淘宝商品条目"""
        try:
            # 提取标题
            title_match = re.search(r'<a class="item-title.*?>(.*?)</a>', item_html, re.DOTALL)
            name = title_match.group(1) if title_match else ""
            name = re.sub(r'<[^>]+>', '', name).strip()

            # 提取价格
            price_match = re.search(r'<span class="price">(.*?)</span>', item_html)
            price_text = price_match.group(1) if price_match else "0"
            price = float(re.sub(r'[^\d.]', '', price_text)) if price_text else 0

            # 提取销量
            sales_match = re.search(r'<span class="deal-cnt".*?>([\d.]+)</span>', item_html)
            sales_text = sales_match.group(1) if sales_match else "0"
            sales = self._parse_sales(sales_text)

            # 提取店铺
            shop_match = re.search(r'<a class="shop".*?>(.*?)</a>', item_html, re.DOTALL)
            shop_name = shop_match.group(1) if shop_match else ""
            shop_name = re.sub(r'<[^>]+>', '', shop_name).strip()

            # 提取链接
            link_match = re.search(r'href="(.*?)"', item_html)
            url = link_match.group(1) if link_match else ""
            if url and not url.startswith("http"):
                url = "https:" + url

            if not name:
                return None

            return Product(
                name=name,
                price=price,
                sales=sales,
                store_name=shop_name,
                store_rating=4.8,
                platform=Platform.TAOBAO,
                url=url
            )
        except Exception:
            return None

    def _parse_sales(self, text: str) -> int:
        """解析销量"""
        if not text:
            return 0
        text = text.replace("已售", "").replace("+", "").replace("万", "0000")
        match = re.search(r'([\d.]+)', text)
        return int(float(match.group(1))) if match else 0


class PinduoduoScraper(BaseScraper):
    """拼多多爬虫"""

    def __init__(self, timeout: int = 30):
        super().__init__(Platform.PINDUODUO, timeout)
        self.base_url = "https://mobile.pinduoduo.com/search_result.html"

    async def search(self, keyword: str, page: int = 1, page_size: int = 20) -> List[Product]:
        """拼多多搜索"""
        products = []
        params = {
            "keyword": keyword,
            "page": page,
            "size": page_size,
        }

        try:
            html = self.fetch_url(self.base_url, params)
            if not html:
                return products

            items = self._extract_items(html)
            for item_html in items:
                try:
                    product = self._parse_item(item_html)
                    if product:
                        products.append(product)
                except Exception:
                    continue

        except Exception as e:
            print(f"Pinduoduo search error: {e}")

        return products

    def _extract_items(self, html: str) -> List[str]:
        """提取商品块"""
        items = []
        pattern = re.compile(r'<div class="goods-item"(.*?)</div>\s*</div>', re.DOTALL)
        matches = pattern.findall(html)
        for match in matches:
            items.append('<div class="goods-item">' + match + '</div></div>')
        return items

    def _parse_item(self, item_html: str) -> Optional[Product]:
        """解析拼多多商品条目"""
        try:
            # 提取名称
            name_match = re.search(r'<span class="goods-name">(.*?)</span>', item_html)
            name = name_match.group(1) if name_match else ""
            name = re.sub(r'<[^>]+>', '', name).strip()

            # 提取价格
            price_match = re.search(r'<span class="price".*?>([\d.]+)</span>', item_html)
            price_text = price_match.group(1) if price_match else "0"
            price = float(re.sub(r'[^\d.]', '', price_text)) if price_text else 0

            # 提取销量
            sales_match = re.search(r'<span class="sales".*?>([\d.]+)</span>', item_html)
            sales_text = sales_match.group(1) if sales_match else "0"
            sales = self._parse_sales(sales_text)

            # 提取店铺
            shop_match = re.search(r'<span class="mall-name">(.*?)</span>', item_html)
            shop_name = shop_match.group(1) if shop_match else ""

            if not name:
                return None

            return Product(
                name=name,
                price=price,
                sales=sales,
                store_name=shop_name,
                store_rating=4.6,
                platform=Platform.PINDUODUO,
                url=""
            )
        except Exception:
            return None

    def _parse_sales(self, text: str) -> int:
        """解析销量"""
        if not text:
            return 0
        text = text.replace("已拼", "").replace("件", "").replace("+", "").replace("万", "0000")
        match = re.search(r'([\d.]+)', text)
        return int(float(match.group(1))) if match else 0


class ScraperFactory:
    """爬虫工厂"""

    _scrapers = {
        Platform.JD: JDScraper,
        Platform.TAOBAO: TaobaoScraper,
        Platform.PINDUODUO: PinduoduoScraper,
    }

    @classmethod
    def create(cls, platform: Platform) -> BaseScraper:
        """创建爬虫实例"""
        scraper_class = cls._scrapers.get(platform)
        if scraper_class:
            return scraper_class()
        raise ValueError(f"Unsupported platform: {platform}")

    @classmethod
    def create_all(cls) -> Dict[Platform, BaseScraper]:
        """创建所有平台的爬虫"""
        return {platform: cls.create(platform) for platform in cls._scrapers.keys()}


async def scrape_all_platforms(
    keyword: str,
    pages: int = 2,
    delay: float = 1.0,
    platforms: Optional[List[Platform]] = None
) -> ScrapeResult:
    """并行采集所有平台"""

    if platforms is None:
        platforms = [Platform.JD, Platform.TAOBAO, Platform.PINDUODUO]

    result = ScrapeResult(keyword=keyword, platforms=platforms)
    start_time = time.time()

    scrapers = ScraperFactory.create_all()
    tasks = []

    for platform in platforms:
        if platform in scrapers:
            scraper = scrapers[platform]
            tasks.append(scraper.batch_search(keyword, pages, delay))

    try:
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for r in results:
            if isinstance(r, ScrapeResult):
                for product in r.products:
                    result.add_product(product)
                result.errors.extend(r.errors)

    except Exception as e:
        result.add_error(f"Parallel scraping error: {str(e)}")
    finally:
        result.duration = time.time() - start_time

    return result


# 示例数据生成器 - 用于演示
def generate_sample_data(keyword: str = "iPhone 15") -> ScrapeResult:
    """生成示例数据用于演示"""

    result = ScrapeResult(keyword=keyword, platforms=[Platform.JD, Platform.TAOBAO, Platform.PINDUODUO])
    result.duration = 1.5

    sample_products = [
        Product(
            name="Apple iPhone 15 256GB 蓝色 5G全网通",
            price=6299.0,
            original_price=6999.0,
            sales=25800,
            store_name="Apple官方旗舰店",
            store_rating=4.9,
            platform=Platform.JD,
            url="https://item.jd.com/1000456789.html",
            discount=0.10
        ),
        Product(
            name="Apple iPhone 15 128GB 黑色 支持移动联通电信5G",
            price=5899.0,
            original_price=5999.0,
            sales=18600,
            store_name="京东自营专区",
            store_rating=4.8,
            platform=Platform.JD,
            url="https://item.jd.com/1000456790.html",
            discount=0.02
        ),
        Product(
            name="iPhone 15 Pro Max 256GB 原色钛金属 全网通",
            price=9999.0,
            original_price=10999.0,
            sales=12500,
            store_name="Apple Store官方旗舰店",
            store_rating=4.9,
            platform=Platform.TAOBAO,
            url="https://item.taobao.com/item.htm?id=123456789",
            discount=0.09
        ),
        Product(
            name="Apple iPhone 15 Plus 128GB 粉色 全新正品",
            price=5499.0,
            original_price=5999.0,
            sales=9800,
            store_name="数码全球购",
            store_rating=4.7,
            platform=Platform.TAOBAO,
            url="https://item.taobao.com/item.htm?id=123456790",
            discount=0.08
        ),
        Product(
            name="iPhone 15 256GB 绿色 拼多多百亿补贴",
            price=5299.0,
            original_price=6999.0,
            sales=45600,
            store_name="Apple授权店",
            store_rating=4.6,
            platform=Platform.PINDUODUO,
            url="https://mobile.pinduoduo.com/goods.html?goods_id=987654321",
            discount=0.24
        ),
        Product(
            name="Apple iPhone 15 Pro 128GB 蓝色钛金属 旗舰手机",
            price=7999.0,
            original_price=8999.0,
            sales=15800,
            store_name="潮流数码馆",
            store_rating=4.8,
            platform=Platform.PINDUODUO,
            url="https://mobile.pinduoduo.com/goods.html?goods_id=987654322",
            discount=0.11
        ),
        Product(
            name="iPhone 15 512GB 黄色 全新未拆封",
            price=7499.0,
            original_price=7999.0,
            sales=5600,
            store_name="正品保障数码店",
            store_rating=4.5,
            platform=Platform.JD,
            url="https://item.jd.com/1000456791.html",
            discount=0.06
        ),
        Product(
            name="Apple/苹果 iPhone 15 全系列 官方正品",
            price=5199.0,
            original_price=5999.0,
            sales=32000,
            store_name="品牌手机专营店",
            store_rating=4.7,
            platform=Platform.TAOBAO,
            url="https://item.taobao.com/item.htm?id=123456791",
            discount=0.13
        ),
    ]

    for product in sample_products:
        result.add_product(product)

    return result
