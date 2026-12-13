from dataclasses import dataclass


@dataclass
class Order:
    sku: str
    price_cents: int
