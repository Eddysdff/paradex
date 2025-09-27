import asyncio
import json
import time
import hmac
import hashlib
import base64
from typing import Dict, List, Optional, Any, Callable
from decimal import Decimal
import aiohttp
import websockets
from config import config
from logger import logger

class ParadexAPI:
    """Paradex API 客户端"""
    
    def __init__(self):
        self.base_url = config.PARADEX_API_URL
        self.ws_url = config.PARADEX_WS_URL
        self.api_key = config.API_KEY
        self.api_secret = config.API_SECRET
        
        self.session: Optional[aiohttp.ClientSession] = None
        self.ws_connection: Optional[websockets.WebSocketServerProtocol] = None
        self.price_callbacks: List[Callable] = []
        
        self._running = False
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.disconnect()
    
    def _generate_signature(self, timestamp: str, method: str, path: str, body: str = '') -> str:
        """生成 API 签名"""
        message = f"{timestamp}{method.upper()}{path}{body}"
        signature = hmac.new(
            self.api_secret.encode(),
            message.encode(),
            hashlib.sha256
        ).digest()
        return base64.b64encode(signature).decode()
    
    def _get_headers(self, method: str, path: str, body: str = '') -> Dict[str, str]:
        """获取请求头"""
        timestamp = str(int(time.time() * 1000))
        signature = self._generate_signature(timestamp, method, path, body)
        
        return {
            'Content-Type': 'application/json',
            'X-API-Key': self.api_key,
            'X-Timestamp': timestamp,
            'X-Signature': signature,
            'User-Agent': 'ParadexGridBot/1.0'
        }
    
    async def connect(self):
        """连接 API"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30)
        )
        logger.info("API 客户端已连接")
    
    async def disconnect(self):
        """断开连接"""
        if self.session:
            await self.session.close()
        
        if self.ws_connection:
            await self.ws_connection.close()
        
        self._running = False
        logger.info("API 客户端已断开连接")
    
    async def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None) -> Dict:
        """发送 HTTP 请求"""
        url = f"{self.base_url}{endpoint}"
        body = json.dumps(data) if data else ''
        headers = self._get_headers(method, endpoint, body)
        
        try:
            async with self.session.request(
                method, url, headers=headers, data=body if data else None
            ) as response:
                response_data = await response.json()
                
                if response.status >= 400:
                    logger.error(f"API 请求失败: {response.status} - {response_data}")
                    raise Exception(f"API Error: {response_data}")
                
                return response_data
        
        except Exception as e:
            logger.error(f"请求 {endpoint} 失败: {str(e)}")
            raise
    
    async def get_market_data(self, symbol: str) -> Dict:
        """获取市场数据"""
        endpoint = f"/market/{symbol}"
        return await self._make_request('GET', endpoint)
    
    async def get_orderbook(self, symbol: str, depth: int = 20) -> Dict:
        """获取订单簿"""
        endpoint = f"/orderbook/{symbol}?depth={depth}"
        return await self._make_request('GET', endpoint)
    
    async def get_balance(self) -> Dict:
        """获取账户余额"""
        endpoint = "/account/balance"
        return await self._make_request('GET', endpoint)
    
    async def place_order(self, order_data: Dict) -> Dict:
        """下单"""
        endpoint = "/orders"
        logger.info(f"下单: {order_data}")
        return await self._make_request('POST', endpoint, order_data)
    
    async def cancel_order(self, order_id: str) -> Dict:
        """取消订单"""
        endpoint = f"/orders/{order_id}"
        logger.info(f"取消订单: {order_id}")
        return await self._make_request('DELETE', endpoint)
    
    async def get_active_orders(self, symbol: Optional[str] = None) -> List[Dict]:
        """获取活跃订单"""
        endpoint = "/orders/active"
        if symbol:
            endpoint += f"?symbol={symbol}"
        
        response = await self._make_request('GET', endpoint)
        return response.get('orders', [])
    
    async def get_order_status(self, order_id: str) -> Dict:
        """获取订单状态"""
        endpoint = f"/orders/{order_id}"
        return await self._make_request('GET', endpoint)
    
    def add_price_callback(self, callback: Callable):
        """添加价格更新回调函数"""
        self.price_callbacks.append(callback)
    
    def remove_price_callback(self, callback: Callable):
        """移除价格更新回调函数"""
        if callback in self.price_callbacks:
            self.price_callbacks.remove(callback)
    
    async def _handle_ws_message(self, message: Dict):
        """处理 WebSocket 消息"""
        try:
            if message.get('type') == 'ticker':
                price_data = message.get('data', {})
                
                # 调用所有价格更新回调函数
                for callback in self.price_callbacks:
                    try:
                        if asyncio.iscoroutinefunction(callback):
                            await callback(price_data)
                        else:
                            callback(price_data)
                    except Exception as e:
                        logger.error(f"价格回调函数执行失败: {str(e)}")
        
        except Exception as e:
            logger.error(f"处理 WebSocket 消息失败: {str(e)}")
    
    async def start_websocket(self, symbol: str):
        """启动 WebSocket 连接"""
        self._running = True
        
        while self._running:
            try:
                logger.info(f"连接 WebSocket: {self.ws_url}")
                
                async with websockets.connect(self.ws_url) as websocket:
                    self.ws_connection = websocket
                    
                    # 订阅市场数据
                    subscribe_msg = {
                        'type': 'subscribe',
                        'channel': 'ticker',
                        'symbol': symbol
                    }
                    await websocket.send(json.dumps(subscribe_msg))
                    logger.info(f"已订阅 {symbol} 价格更新")
                    
                    # 监听消息
                    async for message in websocket:
                        try:
                            data = json.loads(message)
                            await self._handle_ws_message(data)
                        except json.JSONDecodeError as e:
                            logger.error(f"解析 WebSocket 消息失败: {str(e)}")
                        except Exception as e:
                            logger.error(f"处理 WebSocket 消息时出错: {str(e)}")
            
            except websockets.exceptions.ConnectionClosed:
                logger.warning("WebSocket 连接断开，5秒后重连...")
                await asyncio.sleep(5)
            
            except Exception as e:
                logger.error(f"WebSocket 连接错误: {str(e)}")
                await asyncio.sleep(5)
    
    async def stop_websocket(self):
        """停止 WebSocket 连接"""
        self._running = False
        if self.ws_connection:
            await self.ws_connection.close()
        logger.info("WebSocket 连接已停止")
```

```python:grid_strategy.py
import asyncio
from typing import Dict, List, Optional
from decimal import Decimal, ROUND_DOWN, ROUND_UP
from dataclasses import dataclass
from datetime import datetime

from paradex_api import ParadexAPI
from config import config
from logger import logger

@dataclass
class GridOrder:
    """网格订单数据类"""
    id: Optional[str]
    side: str  # 'buy' or 'sell'
    price: Decimal
    size: Decimal
    grid_level: int
    status: str = 'pending'  # pending, active, filled, cancelled

class GridTradingStrategy:
    """网格交易策略"""
    
    def __init__(self, api: ParadexAPI):
        self.api = api
        self.symbol = config.TRADING_PAIR
        self.grid_size = config.GRID_SIZE
        self.grid_spacing = config.GRID_SPACING
        self.base_order_size = config.BASE_ORDER_SIZE
        self.max_position_size = config.MAX_POSITION_SIZE
        
        # 策略状态
        self.grid_orders: Dict[str, GridOrder] = {}
        self.current_price: Decimal = Decimal('0')
        self.base_price: Decimal = Decimal('0')
        self.is_running: bool = False
        self.total_profit: Decimal = Decimal('0')
        
        # 统计信息
        self.stats = {
            'orders_filled': 0,
            'total_trades': 0,
            'start_time': None,
            'last_update': None
        }
    
    async def initialize(self):
        """初始化网格交易策略"""
        try:
            logger.info(f"初始化 {self.symbol} 网格交易策略...")
            
            # 获取当前市场价格
            market_data = await self.api.get_market_data(self.symbol)
            self.current_price = Decimal(str(market_data['price']))
            self.base_price = self.current_price
            
            logger.info(f"当前价格: {self.current_price}")
            logger.info(f"基准价格: {self.base_price}")
            logger.info(f"网格大小: {self.grid_size}")
            logger.info(f"网格间距: {self.grid_spacing * 100}%")
            
            # 检查账户余额
            balance = await self.api.get_balance()
            logger.info(f"账户余额: {balance}")
            
            # 设置网格订单
            await self.setup_grid_orders()
            
            # 添加价格更新回调
            self.api.add_price_callback(self.handle_price_update)
            
            self.is_running = True
            self.stats['start_time'] = datetime.now()
            
            logger.info("网格交易策略已启动")
            
        except Exception as e:
            logger.error(f"初始化网格交易策略失败: {str(e)}")
            raise
    
    async def setup_grid_orders(self):
        """设置网格订单"""
        half_grid_size = self.grid_size // 2
        
        for i in range(-half_grid_size, half_grid_size + 1):
            if i == 0:
                continue  # 跳过当前价格
            
            # 计算网格价格
            price_multiplier = Decimal('1') + (Decimal(str(i)) * self.grid_spacing)
            grid_price = (self.base_price * price_multiplier).quantize(
                Decimal('0.' + '0' * config.PRICE_PRECISION), 
                rounding=ROUND_DOWN if i > 0 else ROUND_UP
            )
            
            side = 'sell' if i > 0 else 'buy'
            
            try:
                grid_order = GridOrder(
                    id=None,
                    side=side,
                    price=grid_price,
                    size=self.base_order_size,
                    grid_level=i
                )
                
                # 下达订单
                order_response = await self.place_grid_order(grid_order)
                grid_order.id = order_response['id']
                grid_order.status = 'active'
                
                self.grid_orders[grid_order.id] = grid_order
                
                logger.info(f"网格订单已下达: {side} {self.base_order_size} @ {grid_price} (Level: {i})")
                
                # 避免请求过于频繁
                await asyncio.sleep(0.1)
                
            except Exception as e:
                logger.error(f"下达网格订单失败 ({side} @ {grid_price}): {str(e)}")
    
    async def place_grid_order(self, grid_order: GridOrder) -> Dict:
        """下达网格订单"""
        order_data = {
            'symbol': self.symbol,
            'side': grid_order.side,
            'type': 'limit',
            'amount': str(grid_order.size),
            'price': str(grid_order.price)
        }
        
        return await self.api.place_order(order_data)
    
    async def handle_price_update(self, price_data: Dict):
        """处理价格更新"""
        if not self.is_running:
            return
        
        try:
            new_price = Decimal(str(price_data['price']))
            
            if new_price != self.current_price:
                self.current_price = new_price
                self.stats['last_update'] = datetime.now()
                
                logger.debug(f"价格更新: {self.current_price}")
                
                # 检查订单状态
                await self.check_order_status()
                
                # 检查是否需要重新平衡网格
                await self.check_rebalance()
        
        except Exception as e:
            logger.error(f"处理价格更新失败: {str(e)}")
    
    async def check_order_status(self):
        """检查订单状态"""
        try:
            active_orders = await self.api.get_active_orders(self.symbol)
            active_order_ids = {order['id'] for order in active_orders}
            
            # 检查哪些订单已成交
            filled_orders = []
            for order_id, grid_order in self.grid_orders.items():
                if order_id not in active_order_ids and grid_order.status == 'active':
                    grid_order.status = 'filled'
                    filled_orders.append(grid_order)
                    logger.info(f"订单已成交: {grid_order.side} {grid_order.size} @ {grid_order.price}")
            
            # 处理成交的订单
            for filled_order in filled_orders:
                await self.handle_filled_order(filled_order)
                del self.grid_orders[filled_order.id]
        
        except Exception as e:
            logger.error(f"检查订单状态失败: {str(e)}")
    
    async def handle_filled_order(self, filled_order: GridOrder):
        """处理成交的订单"""
        try:
            self.stats['orders_filled'] += 1
            self.stats['total_trades'] += 1
            
            # 计算利润（简化计算）
            if filled_order.side == 'sell':
                profit = filled_order.size * filled_order.price * self.grid_spacing
                self.total_profit += profit
                logger.info(f"卖单成交，预估利润: {profit}")
            
            # 在对面价格下新的网格订单
            await self.place_counter_order(filled_order)
        
        except Exception as e:
            logger.error(f"处理成交订单失败: {str(e)}")
    
    async def place_counter_order(self, filled_order: GridOrder):
        """下达对手订单"""
        try:
            # 计算对手订单参数
            counter_side = 'buy' if filled_order.side == 'sell' else 'sell'
            price_adjustment = -self.grid_spacing if counter_side == 'buy' else self.grid_spacing
            counter_price = (filled_order.price * (Decimal('1') + price_adjustment)).quantize(
                Decimal('0.' + '0' * config.PRICE_PRECISION),
                rounding=ROUND_DOWN if counter_side == 'sell' else ROUND_UP
            )
            
            counter_order = GridOrder(
                id=None,
                side=counter_side,
                price=counter_price,
                size=filled_order.size,
                grid_level=-filled_order.grid_level
            )
            
            # 下达对手订单
            order_response = await self.place_grid_order(counter_order)
            counter_order.id = order_response['id']
            counter_order.status = 'active'
            
            self.grid_orders[counter_order.id] = counter_order
            
            logger.info(f"对手订单已下达: {counter_side} {counter_order.size} @ {counter_price}")
        
        except Exception as e:
            logger.error(f"下达对手订单失败: {str(e)}")
    
    async def check_rebalance(self):
        """检查是否需要重新平衡网格"""
        try:
            # 计算价格偏离百分比
            price_deviation = abs(self.current_price - self.base_price) / self.base_price
            
            # 如果价格偏离超过阈值，重新设置网格
            rebalance_threshold = Decimal('0.1')  # 10%
            if price_deviation > rebalance_threshold:
                logger.info(f"价格偏离 {price_deviation * 100:.2f}%，重新平衡网格...")
                await self.rebalance_grid()
        
        except Exception as e:
            logger.error(f"检查网格平衡失败: {str(e)}")
    
    async def rebalance_grid(self):
        """重新平衡网格"""
        try:
            # 取消所有现有订单
            await self.cancel_all_orders()
            
            # 更新基准价格
            self.base_price = self.current_price
            
            # 重新设置网格订单
            await self.setup_grid_orders()
            
            logger.info("网格已重新平衡")
        
        except Exception as e:
            logger.error(f"重新平衡网格失败: {str(e)}")
    
    async def cancel_all_orders(self):
        """取消所有网格订单"""
        cancel_tasks = []
        
        for order_id, grid_order in self.grid_orders.items():
            if grid_order.status == 'active':
                cancel_tasks.append(self.api.cancel_order(order_id))
        
        if cancel_tasks:
            results = await asyncio.gather(*cancel_tasks, return_exceptions=True)
            
            # 检查取消结果
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"取消订单失败: {str(result)}")
        
        self.grid_orders.clear()
        logger.info("所有网格订单已取消")
    
    async def stop(self):
        """停止网格交易策略"""
        logger.info("正在停止网格交易策略...")
        
        self.is_running = False
        
        # 移除价格更新回调
        self.api.remove_price_callback(self.handle_price_update)
        
        # 取消所有订单
        await self.cancel_all_orders()
        
        logger.info("网格交易策略已停止")
    
    def get_stats(self) -> Dict:
        """获取策略统计信息"""
        runtime = None
        if self.stats['start_time']:
            runtime = datetime.now() - self.stats['start_time']
        
        return {
            'symbol': self.symbol,
            'current_price': float(self.current_price),
            'base_price': float(self.base_price),
            'active_orders': len([o for o in self.grid_orders.values() if o.status == 'active']),
            'total_orders': len(self.grid_orders),
            'orders_filled': self.stats['orders_filled'],
            'total_trades': self.stats['total_trades'],
            'total_profit': float(self.total_profit),
            'is_running': self.is_running,
            'runtime': str(runtime) if runtime else None,
            'last_update': self.stats['last_update'].isoformat() if self.stats['last_update'] else None
        }
```

```python:main.py
import asyncio
import signal
import sys
from typing import Optional

from paradex_api import ParadexAPI
from grid_strategy import GridTradingStrategy
from config import config
from logger import logger

class ParadexGridBot:
    """Paradex 网格交易机器人"""
    
    def __init__(self):
        self.api: Optional[ParadexAPI] = None
        self.strategy: Optional[GridTradingStrategy] = None
        self.is_running: bool = False
        self.tasks: list = []
    
    async def start(self):
        """启动机器人"""
        try:
            logger.info("启动 Paradex 网格交易机器人...")
            
            # 验证配置
            config.validate()
            
            # 初始化 API 客户端
            self.api = ParadexAPI()
            await self.api.connect()
            
            # 初始化交易策略
            self.strategy = GridTradingStrategy(self.api)
            await self.strategy.initialize()
            
            # 启动 WebSocket 连接
            ws_task = asyncio.create_task(
                self.api.start_websocket(config.TRADING_PAIR)
            )
            self.tasks.append(ws_task)
            
            # 启动统计信息输出任务
            stats_task = asyncio.create_task(self.stats_loop())
            self.tasks.append(stats_task)
            
            self.is_running = True
            logger.info("网格交易机器人已启动")
            
            # 等待任务完成
            await asyncio.gather(*self.tasks, return_exceptions=True)
            
        except Exception as e:
            logger.error(f"启动机器人失败: {str(e)}")
            await self.stop()
            sys.exit(1)
    
    async def stop(self):
        """停止机器人"""
        try:
            logger.info("正在停止网格交易机器人...")
            
            self.is_running = False
            
            # 取消所有任务
            for task in self.tasks:
                if not task.done():
                    task.cancel()
            
            # 停止交易策略
            if self.strategy:
                await self.strategy.stop()
            
            # 停止 WebSocket
            if self.api:
                await self.api.stop_websocket()
                await self.api.disconnect()
            
            logger.info("网格交易机器人已停止")
            
        except Exception as e:
            logger.error(f"停止机器人失败: {str(e)}")
    
    async def stats_loop(self):
        """统计信息输出循环"""
        while self.is_running:
            try:
                if self.strategy:
                    stats = self.strategy.get_stats()
                    logger.info("交易统计:")
                    for key, value in stats.items():
                        logger.info(f"  {key}: {value}")
                    logger.info("-" * 50)
                
                await asyncio.sleep(60)  # 每分钟输出一次统计信息
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"统计信息输出失败: {str(e)}")
                await asyncio.sleep(60)

def signal_handler(signum, frame):
    """信号处理器"""
    logger.info(f"收到信号 {signum}，准备停止...")
    # 在主循环中处理停止逻辑

async def main():
    """主函数"""
    bot = ParadexGridBot()
    
    # 设置信号处理
    def handle_signal():
        logger.info("收到停止信号，正在优雅关闭...")
        asyncio.create_task(bot.stop())
    
    # 注册信号处理器
    if sys.platform != 'win32':
        loop = asyncio.get_event_loop()
        for sig in [signal.SIGINT, signal.SIGTERM]:
            loop.add_signal_handler(sig, handle_signal)
    
    try:
        await bot.start()
    except KeyboardInterrupt:
        logger.info("收到键盘中断，正在停止...")
        await bot.stop()
    except Exception as e:
        logger.error(f"程序异常: {str(e)}")
        await bot.stop()
        sys.exit(1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        print(f"程序启动失败: {str(e)}")
        sys.exit(1)
