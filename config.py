# -*- coding: utf-8 -*-
"""
数据库连接配置管理模块
"""

import json
import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class DaMengConfig:
    """达梦数据库配置"""

    host: str = "123.60.213.244"
    port: int = 15236
    username: str = "SYSDBA"
    password: str = "Uniwin36794521"
    database: str = "RUOYI_VUE_PRO"

    @property
    def connection_string(self) -> str:
        return f"dm://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}"


@dataclass
class MySQLConfig:
    """MySQL数据库配置"""

    host: str = "localhost"
    port: int = 3306
    username: str = "root"
    password: str = ""
    database: str = "jigai"
    charset: str = "utf8mb4"

    @property
    def connection_string(self) -> str:
        return f"mysql+pymysql://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}?charset={self.charset}"


class ConfigManager:
    """配置管理器"""

    def __init__(self, config_file: str = "config.json"):
        self.config_file = config_file
        self.dm_config = DaMengConfig()
        self.mysql_config = MySQLConfig()

    def save(self) -> bool:
        """保存配置到文件"""
        try:
            config_data = {
                "dameng": {
                    "host": self.dm_config.host,
                    "port": self.dm_config.port,
                    "username": self.dm_config.username,
                    "password": self.dm_config.password,
                    "database": self.dm_config.database,
                },
                "mysql": {
                    "host": self.mysql_config.host,
                    "port": self.mysql_config.port,
                    "username": self.mysql_config.username,
                    "password": self.mysql_config.password,
                    "database": self.mysql_config.database,
                    "charset": self.mysql_config.charset,
                },
            }

            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(config_data, f, ensure_ascii=False, indent=2)

            return True
        except Exception as e:
            print(f"保存配置失败: {e}")
            return False

    def load(self) -> bool:
        """从文件加载配置"""
        try:
            if not os.path.exists(self.config_file):
                return False

            with open(self.config_file, "r", encoding="utf-8") as f:
                config_data = json.load(f)

            if "dameng" in config_data:
                dm = config_data["dameng"]
                self.dm_config = DaMengConfig(
                    host=dm.get("host", "localhost"),
                    port=dm.get("port", 5236),
                    username=dm.get("username", "SYSDBA"),
                    password=dm.get("password", ""),
                    database=dm.get("database", "DAMENG"),
                )

            if "mysql" in config_data:
                mysql = config_data["mysql"]
                self.mysql_config = MySQLConfig(
                    host=mysql.get("host", "localhost"),
                    port=mysql.get("port", 3306),
                    username=mysql.get("username", "root"),
                    password=mysql.get("password", ""),
                    database=mysql.get("database", ""),
                    charset=mysql.get("charset", "utf8mb4"),
                )

            return True
        except Exception as e:
            print(f"加载配置失败: {e}")
            return False

    def test_dameng_connection(self) -> tuple[bool, str]:
        """测试达梦数据库连接"""
        try:
            import dmPython

            # 使用连接字符串方式，这种方式已被验证可行
            conn_str = f"{self.dm_config.username}/{self.dm_config.password}@{self.dm_config.host}:{self.dm_config.port}/{self.dm_config.database}"
            conn = dmPython.connect(conn_str)
            conn.close()
            return True, "达梦数据库连接成功"
        except ImportError:
            # 尝试使用ODBC连接
            try:
                import pyodbc

                conn_str = (
                    f"DRIVER={{DM8 ODBC Driver}};"
                    f"SERVER={self.dm_config.host};"
                    f"PORT={self.dm_config.port};"
                    f"DATABASE={self.dm_config.database};"
                    f"UID={self.dm_config.username};"
                    f"PWD={self.dm_config.password};"
                )
                conn = pyodbc.connect(conn_str)
                conn.close()
                return True, "达梦数据库连接成功(ODBC)"
            except Exception as e:
                return False, f"达梦数据库连接失败: {str(e)}"
        except Exception as e:
            return False, f"达梦数据库连接失败: {str(e)}"

    def test_mysql_connection(self) -> tuple[bool, str]:
        """测试MySQL数据库连接"""
        try:
            import pymysql

            conn = pymysql.connect(
                host=self.mysql_config.host,
                port=self.mysql_config.port,
                user=self.mysql_config.username,
                password=self.mysql_config.password,
                database=self.mysql_config.database,
                charset=self.mysql_config.charset,
                connect_timeout=5,
            )
            conn.close()
            return True, "MySQL数据库连接成功"
        except Exception as e:
            return False, f"MySQL数据库连接失败: {str(e)}"
