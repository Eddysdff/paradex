# Paradex 网格交易机器人 (Python 版本)

基于 Python 异步编程的 Paradex 网格交易机器人，支持在 StarkNet 网络上进行自动化永续合约网格交易。

## 功能特性

- 🐍 **Python 异步编程**: 使用 asyncio 实现高性能异步交易
- 🔄 **智能网格策略**: 自动在价格区间内执行买低卖高
- 📊 **实时市场监控**: WebSocket 实时价格更新
- ⚡ **快速订单执行**: 异步 HTTP 请求，支持并发操作
- 🛡️ **风险管理**: 止损、止盈和仓位控制
- 📝 **详细日志记录**: 彩色控制台输出和文件日志
- 🔧 **灵活配置**: 环境变量配置，支持多种参数调整
- 📈 **实时统计**: 交易统计和盈亏分析

## 项目结构

```txt:requirements.txt
# HTTP 请求和 WebSocket
requests==2.31.0
websocket-client==1.6.4
aiohttp==3.9.1
websockets==12.0

# StarkNet 相关
starknet-py==0.21.0

# 数据处理
pandas==2.1.4
numpy==1.25.2

# 环境变量管理
python-dotenv==1.0.0

# 异步支持
asyncio-mqtt==0.16.1

# 日志和时间
colorlog==6.8.0
python-dateutil==2.8.2

# 数学计算
decimal==1.70

# 配置文件
pyyaml==6.0.1
```

