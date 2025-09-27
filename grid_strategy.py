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
```

```

