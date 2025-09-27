import logging
import colorlog
import os
from datetime import datetime
from typing import Optional

class Logger:
    """日志管理类"""
    
    def __init__(self, name: str = "ParadexBot", level: str = "INFO"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, level.upper()))
        
        # 避免重复添加处理器
        if not self.logger.handlers:
            self._setup_console_handler()
            self._setup_file_handler()
    
    def _setup_console_handler(self):
        """设置控制台日志处理器"""
        console_handler = colorlog.StreamHandler()
        console_formatter = colorlog.ColoredFormatter(
            '%(log_color)s%(asctime)s - %(name)s - %(levelname)s - %(message)s%(reset)s',
            datefmt='%Y-%m-%d %H:%M:%S',
            log_colors={
                'DEBUG': 'cyan',
                'INFO': 'green',
                'WARNING': 'yellow',
                'ERROR': 'red',
                'CRITICAL': 'red,bg_white',
            }
        )
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)
    
    def _setup_file_handler(self):
        """设置文件日志处理器"""
        # 创建日志目录
        log_dir = "logs"
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        # 按日期创建日志文件
        log_file = os.path.join(log_dir, f"{datetime.now().strftime('%Y-%m-%d')}.log")
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_formatter)
        self.logger.addHandler(file_handler)
    
    def debug(self, message: str, extra: Optional[dict] = None):
        """调试日志"""
        self.logger.debug(message, extra=extra or {})
    
    def info(self, message: str, extra: Optional[dict] = None):
        """信息日志"""
        self.logger.info(message, extra=extra or {})
    
    def warning(self, message: str, extra: Optional[dict] = None):
        """警告日志"""
        self.logger.warning(message, extra=extra or {})
    
    def error(self, message: str, extra: Optional[dict] = None):
        """错误日志"""
        self.logger.error(message, extra=extra or {})
    
    def critical(self, message: str, extra: Optional[dict] = None):
        """严重错误日志"""
        self.logger.critical(message, extra=extra or {})

# 创建全局日志实例
logger = Logger()
