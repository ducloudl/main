"""
数据模型定义
Data Models for Product Information
"""

from dataclasses import dataclass, field, asdict
from typing import Optional, List
from datetime import datetime
from enum import Enum
import json


class Platform(Enum):
    """电商平台枚举"""
    JD = "jd"
    TAOBAO = "taobao"
    PINDUODUO = "pinduoduo"
    UNKNOWN = "unknown"


class PriceTrend(Enum):
    """价格趋势枚举"""
    RISING = "rising"
    FALLING = "falling"
    STABLE = "stable"
    UNKNOWN = "unknown"


@dataclass
class Product:
    """商品数据模型"""
    name: str                          # 商品名称
    price: float                       # 当前价格
    original_price: Optional[float] = None  # 原价
    sales: int = 0                     # 销量
    store_name: str = ""               # 店铺名称
    store_rating: float = 0.0         # 店铺评分 (0-5)
    platform: Platform = Platform.UNKNOWN  # 平台
    url: str = ""                      # 商品链接
    image_url: str = ""                # 商品图片
    category: str = ""                 # 商品类目
    sku_id: str = ""                   # 商品SKU
    scrape_time: datetime = field(default_factory=datetime.now)  # 采集时间

    # 计算字段
    discount: float = 0.0              # 折扣力度
    value_score: float = 0.0          # 性价比评分
    price_trend: PriceTrend = PriceTrend.UNKNOWN  # 价格趋势

    def __post_init__(self):
        """初始化计算字段"""
        if self.original_price and self.original_price > 0:
            self.discount = round((self.original_price - self.price) / self.original_price, 2)

        # 计算性价比评分: 销量 * 店铺评分 / 价格
        if self.price > 0:
            self.value_score = round((self.sales * 0.1 + self.store_rating * 100) / self.price, 2)

    def to_dict(self) -> dict:
        """转换为字典"""
        data = asdict(self)
        data['platform'] = self.platform.value
        data['price_trend'] = self.price_trend.value
        data['scrape_time'] = self.scrape_time.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: dict) -> 'Product':
        """从字典创建"""
        if isinstance(data.get('platform'), str):
            data['platform'] = Platform(data['platform'])
        if isinstance(data.get('price_trend'), str):
            data['price_trend'] = PriceTrend(data['price_trend'])
        if isinstance(data.get('scrape_time'), str):
            data['scrape_time'] = datetime.fromisoformat(data['scrape_time'])
        return cls(**data)

    def to_json(self) -> str:
        """序列化为JSON"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> 'Product':
        """从JSON反序列化"""
        return cls.from_dict(json.loads(json_str))


@dataclass
class ScrapeResult:
    """采集结果汇总"""
    keyword: str                       # 搜索关键词
    total_count: int = 0               # 总商品数
    products: List[Product] = field(default_factory=list)  # 商品列表
    platforms: List[Platform] = field(default_factory=list)  # 采集的平台
    scrape_time: datetime = field(default_factory=datetime.now)  # 采集时间
    duration: float = 0.0              # 采集耗时(秒)
    errors: List[str] = field(default_factory=list)  # 错误信息

    def add_product(self, product: Product):
        """添加商品"""
        self.products.append(product)
        self.total_count = len(self.products)

    def add_error(self, error: str):
        """添加错误信息"""
        self.errors.append(error)

    def sort_by_price(self, reverse: bool = False):
        """按价格排序"""
        self.products.sort(key=lambda p: p.price, reverse=reverse)

    def sort_by_sales(self, reverse: bool = True):
        """按销量排序"""
        self.products.sort(key=lambda p: p.sales, reverse=reverse)

    def sort_by_value(self, reverse: bool = True):
        """按性价比排序"""
        self.products.sort(key=lambda p: p.value_score, reverse=reverse)

    def deduplicate(self):
        """去重 - 基于商品名称和价格"""
        seen = set()
        unique_products = []
        for p in self.products:
            key = (p.name.strip(), round(p.price, 2))
            if key not in seen:
                seen.add(key)
                unique_products.append(p)
        self.products = unique_products
        self.total_count = len(self.products)

    def get_statistics(self) -> dict:
        """获取统计信息"""
        if not self.products:
            return {}

        prices = [p.price for p in self.products]
        return {
            "total_products": self.total_count,
            "price_range": {
                "min": min(prices),
                "max": max(prices),
                "avg": round(sum(prices) / len(prices), 2),
                "median": sorted(prices)[len(prices) // 2]
            },
            "platforms": {p.value: sum(1 for prod in self.products if prod.platform == p) for p in self.platforms},
            "total_sales": sum(p.sales for p in self.products),
            "avg_store_rating": round(sum(p.store_rating for p in self.products) / self.total_count, 2) if self.total_count > 0 else 0
        }

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "keyword": self.keyword,
            "total_count": self.total_count,
            "products": [p.to_dict() for p in self.products],
            "platforms": [p.value for p in self.platforms],
            "scrape_time": self.scrape_time.isoformat(),
            "duration": self.duration,
            "errors": self.errors,
            "statistics": self.get_statistics()
        }

    def to_json(self) -> str:
        """序列化为JSON"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


@dataclass
class PriceHistory:
    """价格历史记录"""
    sku_id: str
    platform: Platform
    records: List[dict] = field(default_factory=list)  # [{time, price}, ...]

    def add_record(self, price: float, time: datetime = None):
        """添加价格记录"""
        if time is None:
            time = datetime.now()
        self.records.append({
            "time": time.isoformat(),
            "price": price
        })

    def get_trend(self) -> PriceTrend:
        """计算价格趋势"""
        if len(self.records) < 2:
            return PriceTrend.UNKNOWN

        prices = [r['price'] for r in self.records]
        first_half_avg = sum(prices[:len(prices)//2]) / (len(prices)//2)
        second_half_avg = sum(prices[len(prices)//2:]) / (len(prices) - len(prices)//2)

        if second_half_avg > first_half_avg * 1.05:
            return PriceTrend.RISING
        elif second_half_avg < first_half_avg * 0.95:
            return PriceTrend.FALLING
        return PriceTrend.STABLE

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "sku_id": self.sku_id,
            "platform": self.platform.value,
            "records": self.records,
            "trend": self.get_trend().value
        }
