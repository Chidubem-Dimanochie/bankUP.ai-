from random import random
def ai_monthly_growth(date_key: str) -> float:
    return round((random() * 0.10) - 0.02, 4)  # -2%..+8%
def market_monthly_growth(date_key: str) -> float:
    return round((random() * 0.06) - 0.02, 4)  # -2%..+4%
