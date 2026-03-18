# -*- coding: utf-8 -*-
"""
数据库连接和操作模块
"""

import os

# 设置 OpenSSL 环境变量以解决 MySQL 连接兼容性问题
os.environ["CRYPTOGRAPHY_OPENSSL_NO_LEGACY"] = "1"

import time
from typing import Any, Dict, Generator, List, Optional, Tuple, Union
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import threading
import logging

logger = logging.getLogger(__name__)


class DatabaseConnector:
    """数据库连接器基类"""

    def __init__(self, config):
        self.config = config
        self.connection: Any = None

    def connect(self) -> bool:
        """建立连接"""
        raise NotImplementedError

    def disconnect(self):
        """断开连接"""
        if self.connection:
            self.connection.close()
            self.connection = None

    def get_tables(self) -> List[str]:
        """获取所有表名"""
        raise NotImplementedError

    def get_table_info(self, table_name: str) -> List[Dict[str, Any]]:
        """获取表结构信息"""
        raise NotImplementedError

    def get_table_data(
        self, table_name: str, offset: int = 0, limit: int = 10000
    ) -> Tuple[List[Tuple], List[str]]:
        """获取表数据

        Returns:
            (数据行列表, 字段名列表)
        """
        raise NotImplementedError

    def get_table_count(self, table_name: str) -> int:
        """获取表记录数"""
        raise NotImplementedError

    def execute_sql(self, sql: str, params: Optional[Tuple] = None) -> Any:
        """执行SQL"""
        raise NotImplementedError


class DaMengConnector(DatabaseConnector):
    """达梦数据库连接器"""

    def __init__(self, config):
        super().__init__(config)
        self.driver_type = "dmPython"  # 优先使用dmPython

    def connect(self) -> bool:
        """连接达梦数据库"""
        try:
            # 尝试使用dmPython连接
            import dmPython

            # 使用连接字符串方式，这种方式已被验证可行
            conn_str = f"{self.config.username}/{self.config.password}@{self.config.host}:{self.config.port}/{self.config.database}"
            self.connection = dmPython.connect(conn_str)
            self.driver_type = "dmPython"
            return True

        except ImportError:
            # 尝试使用ODBC连接
            try:
                import pyodbc

                conn_str = (
                    f"DRIVER={{DM8 ODBC Driver}};"
                    f"SERVER={self.config.host};"
                    f"PORT={self.config.port};"
                    f"DATABASE={self.config.database};"
                    f"UID={self.config.username};"
                    f"PWD={self.config.password};"
                )
                self.connection = pyodbc.connect(conn_str)
                self.driver_type = "odbc"
                return True
            except Exception as e:
                print(f"达梦ODBC连接失败: {e}")
                return False

        except Exception as e:
            print(f"达梦数据库连接失败: {e}")
            return False

    def disconnect(self):
        """断开达梦数据库连接"""
        if self.connection:
            self.connection.close()
            self.connection = None

    def get_tables(self) -> List[str]:
        """获取所有用户表"""
        try:
            cursor = self.connection.cursor()

            # 首先尝试从 USER_TABLES 获取当前用户的表（最常用场景）
            cursor.execute("SELECT TABLE_NAME FROM USER_TABLES ORDER BY TABLE_NAME")
            all_tables = [row[0] for row in cursor.fetchall()]

            # 如果 USER_TABLES 为空，再尝试从 ALL_TABLES 获取
            if not all_tables:
                cursor.execute(
                    "SELECT TABLE_NAME FROM ALL_TABLES WHERE OWNER = USER ORDER BY TABLE_NAME"
                )
                all_tables = [row[0] for row in cursor.fetchall()]

            cursor.close()

            # 只保留去重，不过滤任何表
            filtered_tables = []
            seen = set()  # 用于去重
            for table in all_tables:
                # 去重：使用大写表名作为key
                table_key = table.upper()
                if table_key in seen:
                    continue
                seen.add(table_key)
                # 添加到结果列表
                filtered_tables.append(table)

            return filtered_tables

        except Exception as e:
            print(f"获取表列表失败: {e}")
            return []

    def get_table_info(self, table_name: str) -> List[Dict[str, Any]]:
        """获取表结构信息"""
        try:
            cursor = self.connection.cursor()

            sql = """
            SELECT DISTINCT
                COLUMN_NAME,
                DATA_TYPE,
                DATA_LENGTH,
                DATA_PRECISION,
                DATA_SCALE,
                NULLABLE,
                DATA_DEFAULT,
                COLUMN_ID
            FROM USER_TAB_COLUMNS
            WHERE UPPER(TABLE_NAME) = UPPER(?)
            ORDER BY COLUMN_ID
            """

            cursor.execute(sql, (table_name,))
            columns = []
            seen_columns = set()  # 用于去重

            for row in cursor.fetchall():
                col_name = row[0].strip() if row[0] else row[0]  # 去除列名首尾空格
                # 跳过重复列名（去重）
                col_key = col_name.upper()
                if col_key in seen_columns:
                    print(f"警告: 表 {table_name} 中存在重复列名 '{col_name}'，已跳过")
                    continue
                seen_columns.add(col_key)

                col_info = {
                    "name": col_name,
                    "type": row[1].strip() if row[1] else row[1],  # 类型也去除空格
                    "size": row[2] if row[2] else 0,
                    "precision": row[3],
                    "scale": row[4],
                    "nullable": row[5] == "Y" if row[5] else True,
                    "default": row[6].strip() if row[6] else row[6],  # 默认值也去除空格
                    "order": row[7],
                    "is_pk": False,  # 默认为False
                }
                columns.append(col_info)

            cursor.close()

            # 获取主键信息
            try:
                cursor = self.connection.cursor()
                pk_sql = """
                SELECT COL.COLUMN_NAME
                FROM USER_CONSTRAINTS CON, USER_CONS_COLUMNS COL
                WHERE CON.CONSTRAINT_NAME = COL.CONSTRAINT_NAME
                AND CON.CONSTRAINT_TYPE = 'P'
                AND UPPER(CON.TABLE_NAME) = UPPER(?)
                """
                cursor.execute(pk_sql, (table_name,))
                pk_columns = [row[0] for row in cursor.fetchall()]
                cursor.close()

                # 标记主键列
                for col in columns:
                    if col["name"] in pk_columns:
                        col["is_pk"] = True
            except Exception as pk_e:
                print(f"获取主键信息失败: {pk_e}")

            return columns

        except Exception as e:
            print(f"获取表结构失败: {e}")
            return []

    def get_table_count(self, table_name: str) -> int:
        """获取表记录数"""
        try:
            # 首先检查是否是明显有问题的表名
            if table_name.startswith("##"):
                return 0  # 直接返回0，不尝试查询
            if table_name.upper().startswith("SYS"):
                return 0  # 系统表通常不应该查询记录数

            cursor = self.connection.cursor()
            # 对表名进行适当的引用，处理特殊字符表名
            quoted_table_name = self._quote_table_name(table_name)
            cursor.execute(f"SELECT COUNT(*) FROM {quoted_table_name}")
            count = cursor.fetchone()[0]
            cursor.close()
            return count

        except Exception as e:
            # 对于某些特殊表，可能无法查询记录数，直接返回0
            # 不打印错误信息以避免过多输出
            # print(f"获取表记录数失败: {e}")  # 注释掉以减少输出
            return 0

    def _quote_table_name(self, table_name: str) -> str:
        """对表名进行安全引用，处理特殊字符"""
        # 达梦数据库中，对所有表名都使用双引号包围是最安全的做法
        # 这样可以处理任何包含特殊字符或大小写敏感的表名
        # 首先转义表名中可能存在的双引号
        if '"' in table_name:
            escaped_name = table_name.replace('"', '""')
            return f'"{escaped_name}"'
        else:
            return f'"{table_name}"'

    def get_table_data(
        self, table_name: str, offset: int = 0, limit: int = 10000
    ) -> Tuple[List[Tuple], List[str]]:
        """获取表数据

        Returns:
            (数据行列表, 字段名列表)
        """
        try:
            cursor = self.connection.cursor()

            if self.driver_type == "dmdpy":
                cursor.execute(
                    f"SELECT * FROM {self._quote_table_name(table_name)} OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY",
                    {"offset": offset, "limit": limit},
                )
            else:
                cursor.execute(
                    f"SELECT * FROM {self._quote_table_name(table_name)} OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
                    (offset, limit),
                )

            rows = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]
            cursor.close()

            return rows, columns

        except Exception as e:
            print(f"获取表数据失败: {e}")
            return [], []


class MySQLConnector(DatabaseConnector):
    """MySQL数据库连接器"""

    def __init__(self, config):
        super().__init__(config)
        self.executor = ThreadPoolExecutor(max_workers=4)

    def connect(self) -> bool:
        """连接MySQL数据库"""
        try:
            import pymysql

            self.connection = pymysql.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.username,
                password=self.config.password,
                database=self.config.database,
                charset=self.config.charset,
                connect_timeout=10,
                cursorclass=pymysql.cursors.DictCursor,
            )
            return True

        except Exception as e:
            print(f"MySQL数据库连接失败: {e}")
            return False

    def disconnect(self):
        """断开MySQL数据库连接"""
        if self.connection:
            self.connection.close()
            self.connection = None

    def create_database(self, db_name: str) -> bool:
        """创建数据库"""
        try:
            cursor = self.connection.cursor()
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(f"USE `{db_name}`")
            cursor.close()
            return True
        except Exception as e:
            print(f"创建数据库失败: {e}")
            return False

    def get_tables(self) -> List[str]:
        """获取所有表名"""
        try:
            cursor = self.connection.cursor()
            cursor.execute("SHOW TABLES")
            tables = [list(row.values())[0] for row in cursor.fetchall()]
            cursor.close()
            return tables
        except Exception as e:
            print(f"获取表列表失败: {e}")
            return []

    def get_table_info(self, table_name: str) -> List[Dict[str, Any]]:
        """获取表结构信息"""
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"DESCRIBE `{table_name}`")
            columns = []

            for row in cursor.fetchall():
                col_info = {
                    "name": row["Field"],
                    "type": row["Type"],
                    "nullable": row["Null"] == "YES",
                    "key": row["Key"] == "PRI",
                    "default": row["Default"],
                    "extra": row["Extra"],
                }
                columns.append(col_info)

            cursor.close()
            return columns

        except Exception as e:
            print(f"获取表结构失败: {e}")
            return []

    def get_table_count(self, table_name: str) -> int:
        """获取表记录数"""
        try:
            cursor = self.connection.cursor()
            # 尝试使用不同的表名引用方式
            # 首先尝试直接引用
            quoted_table_name = self._quote_table_name(table_name)
            cursor.execute(f"SELECT COUNT(*) FROM {quoted_table_name}")
            count = cursor.fetchone()[0]
            cursor.close()
            return count

        except Exception as e:
            # 如果直接查询失败，尝试使用动态SQL或其它方式
            try:
                cursor = self.connection.cursor()
                # 使用参数化查询尝试
                sql = f'SELECT COUNT(*) FROM "{table_name}"'
                cursor.execute(sql)
                count = cursor.fetchone()[0]
                cursor.close()
                return count
            except Exception as e2:
                # 如果还是失败，记录错误但返回0，不抛出异常
                # print(f"获取表记录数失败: {e}, 二次尝试也失败: {e2}")  # 注释掉以减少输出
                return 0

    def execute_sql(self, sql: str, params: Optional[Tuple] = None) -> Any:
        """执行SQL"""
        try:
            cursor = self.connection.cursor()
            if params:
                cursor.execute(sql, params)
            else:
                cursor.execute(sql)
            self.connection.commit()
            result = cursor.fetchall()
            cursor.close()
            return result
        except Exception as e:
            print(f"执行SQL失败: {e}")
            self.connection.rollback()
            return None

    def create_table(self, sql: str) -> tuple[bool, str]:
        """创建表

        Returns:
            (成功状态, 错误信息或空字符串)
        """
        try:
            cursor = self.connection.cursor()
            cursor.execute(sql)
            cursor.close()
            return True, ""
        except Exception as e:
            error_msg = f"{type(e).__name__}: {str(e)}"
            return False, error_msg

    def insert_data(
        self,
        table_name: str,
        columns: List[str],
        data: List[Tuple],
        batch_size: int = 1000,
    ) -> int:
        """
        批量插入数据

        Args:
            table_name: 表名
            columns: 列名列表
            data: 数据元组列表
            batch_size: 每批数量

        Returns:
            插入的记录数
        """
        if not data:
            return 0

        try:
            cursor = self.connection.cursor()
            placeholders = ", ".join(["%s"] * len(columns))
            column_str = ", ".join([f"`{col}`" for col in columns])
            sql = f"INSERT INTO `{table_name}` ({column_str}) VALUES ({placeholders})"

            total_inserted = 0
            for i in range(0, len(data), batch_size):
                batch = data[i : i + batch_size]
                cursor.executemany(sql, batch)
                total_inserted += len(batch)

            self.connection.commit()
            cursor.close()
            return total_inserted

        except Exception as e:
            error_msg = f"插入数据到表 {table_name} 失败: {e}"
            print(error_msg)
            logger.error(error_msg)
            try:
                self.connection.rollback()
            except:
                pass
            return 0

    def truncate_table(self, table_name: str) -> bool:
        """清空表"""
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"TRUNCATE TABLE `{table_name}`")
            cursor.close()
            return True
        except Exception as e:
            print(f"清空表失败: {e}")
            return False

    def check_table_exists(self, table_name: str) -> bool:
        """检查表是否存在"""
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"SHOW TABLES LIKE '{table_name}'")
            exists = cursor.fetchone() is not None
            cursor.close()
            return exists
        except Exception as e:
            print(f"检查表是否存在失败: {e}")
            return False

    def drop_table(self, table_name: str) -> bool:
        """删除表"""
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"DROP TABLE IF EXISTS `{table_name}`")
            cursor.close()
            return True
        except Exception as e:
            print(f"删除表失败: {e}")
            return False
