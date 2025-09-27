import os
from dotenv import load_dotenv
from decimal import Decimal
from typing import Optional

# 加载环境变量
load_dotenv()

class Config:
    """配置管理类"""
    
    # API 配置
    PARADEX_API_URL: str = os.getenv('PARADEX_API_URL', 'https://api.paradex.trade')
    PARADEX_WS_URL: str = os.getenv('PARADEX_WS_URL', 'wss://ws.paradex.trade')
    API_KEY: Optional[str] = os.getenv('API_KEY')
    API_SECRET: Optional[str] = os.getenv('API_SECRET')
    
    # StarkNet 配置
    PRIVATE_KEY: Optional[str] = os.getenv('PRIVATE_KEY')
    WALLET_ADDRESS: Optional[str] = os.getenv('WALLET_ADDRESS')
    NETWORK: str = os.getenv('NETWORK', 'mainnet')
    
    # 交易配置
    TRADING_PAIR: str = os.getenv('TRADING_PAIR', 'ETH-USD')
    GRID_SIZE: int = int(os.getenv('GRID_SIZE', 10))
    GRID_SPACING: Decimal = Decimal(os.getenv('GRID_SPACING', '0.01'))
    BASE_ORDER_SIZE: Decimal = Decimal(os.getenv('BASE_ORDER_SIZE', '0.1'))
    MAX_POSITION_SIZE: Decimal = Decimal(os.getenv('MAX_POSITION_SIZE', '1.0'))
    
    # 风险管理
    STOP_LOSS_PERCENTAGE: Decimal = Decimal(os.getenv('STOP_LOSS_PERCENTAGE', '5.0'))
    TAKE_PROFIT_PERCENTAGE: Decimal = Decimal(os.getenv('TAKE_PROFIT_PERCENTAGE', '10.0'))
    MAX_DRAWDOWN: Decimal = Decimal(os.getenv('MAX_DRAWDOWN', '20.0'))
    
    # 运行配置
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')
    UPDATE_INTERVAL: int = int(os.getenv('UPDATE_INTERVAL', 1))
    PRICE_PRECISION: int = int(os.getenv('PRICE_PRECISION', 4))
    SIZE_PRECISION: int = int(os.getenv('SIZE_PRECISION', 3))
    
    @classmethod
    def validate(cls) -> bool:
        """验证必需的配置项"""
        required_fields = [
            'API_KEY', 'API_SECRET', 'PRIVATE_KEY', 'WALLET_ADDRESS'
        ]
        
        missing_fields = []
        for field in required_fields:
            if not getattr(cls, field):
                missing_fields.append(field)
        
        if missing_fields:
            raise ValueError(f"缺少必需的配置项: {', '.join(missing_fields)}")
        
        return True

# 创建全局配置实例
config = Config()
```

