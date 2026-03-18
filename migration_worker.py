# -*- coding: utf-8 -*-
"""
数据迁移工作类
处理数据从达梦到MySQL的迁移
"""

import threading
import time
from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum

from db_connect import DaMengConnector, MySQLConnector
from type_converter import DaMengToMySQLTypeConverter


import logging

# 配置错误日志 - 只记录 ERROR 及以上
error_handler = logging.FileHandler("error.log", mode="a", encoding="utf-8")
error_handler.setLevel(logging.ERROR)
error_formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
error_handler.setFormatter(error_formatter)

# 配置成功日志 - 记录 INFO 及以上
success_handler = logging.FileHandler("success.log", mode="a", encoding="utf-8")
success_handler.setLevel(logging.INFO)
success_formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
success_handler.setFormatter(success_formatter)

# 配置控制台输出
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
console_handler.setFormatter(console_formatter)

# 创建 logger
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logger.addHandler(error_handler)
logger.addHandler(success_handler)
logger.addHandler(console_handler)


def log_to_gui(message: str, level: str = "INFO"):
    """打印日志到控制台并记录到文件"""
    print(f"[{level}] {message}")

    # 根据级别记录到日志文件
    level = level.upper()
    if level == "ERROR":
        logger.error(message)
    elif level == "WARNING":
        logger.warning(message)
    elif level == "INFO":
        logger.info(message)
    elif level == "DEBUG":
        logger.debug(message)
    elif level == "SUCCESS":
        logger.info(f"[SUCCESS] {message}")


class MigrationStatus(Enum):
    """迁移状态"""

    IDLE = "空闲"
    CONNECTING = "连接中"
    ANALYZING = "分析中"
    MIGRATING = "迁移中"
    PAUSED = "已暂停"
    COMPLETED = "已完成"
    FAILED = "失败"
    CANCELLED = "已取消"


@dataclass
class MigrationProgress:
    """迁移进度信息"""

    status: MigrationStatus = MigrationStatus.IDLE
    current_table: str = ""
    table_index: int = 0
    total_tables: int = 0
    current_row: int = 0
    total_rows: int = 0
    success_count: int = 0
    error_count: int = 0
    speed: float = 0.0
    elapsed_time: float = 0.0
    error_message: str = ""
    tables_progress: Dict[str, Dict[str, Any]] = field(default_factory=dict)


class MigrationWorker:
    """数据迁移工作类"""

    def __init__(
        self,
        dm_connector: DaMengConnector,
        mysql_connector: MySQLConnector,
        progress_callback: Optional[Callable[[MigrationProgress], None]] = None,
    ):
        """
        初始化迁移工作器

        Args:
            dm_connector: 达梦数据库连接器
            mysql_connector: MySQL数据库连接器
            progress_callback: 进度回调函数
        """
        self.dm_connector = dm_connector
        self.mysql_connector = mysql_connector
        self.progress_callback = progress_callback
        self.type_converter = DaMengToMySQLTypeConverter()

        self.progress = MigrationProgress()
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # 初始状态不暂停
        self._running = False
        self._worker_thread = None
        self._start_time = None

    def start(
        self,
        tables: List[str],
        create_new_table: bool = True,
        clear_existing_data: bool = False,
    ):
        """
        开始迁移

        Args:
            tables: 要迁移的表名列表
            create_new_table: 是否创建新表
            clear_existing_data: 是否清空现有数据
        """
        if self._running:
            return

        self._stop_event.clear()
        self._running = True
        self._start_time = time.time()  # 确保在启动时设置开始时间

        self._worker_thread = threading.Thread(
            target=self._migration_process,
            args=(tables, create_new_table, clear_existing_data),
            daemon=True,
        )
        self._worker_thread.start()

    def pause(self):
        """暂停迁移"""
        if self._running and self.progress.status == MigrationStatus.MIGRATING:
            self._pause_event.clear()
            self.progress.status = MigrationStatus.PAUSED
            self._notify_progress()

    def resume(self):
        """继续迁移"""
        if self._running and self.progress.status == MigrationStatus.PAUSED:
            self._pause_event.set()
            self.progress.status = MigrationStatus.MIGRATING
            self._notify_progress()

    def stop(self):
        """停止迁移"""
        self._stop_event.set()
        self._pause_event.set()
        self._running = False
        self.progress.status = MigrationStatus.CANCELLED
        self._notify_progress()

    def _notify_progress(self):
        """通知进度更新"""
        if self.progress_callback:
            self.progress_callback(self.progress)

    def _migration_process(
        self, tables: List[str], create_new_table: bool, clear_existing_data: bool
    ):
        """迁移处理主流程"""
        try:
            self.progress.status = MigrationStatus.MIGRATING
            self.progress.total_tables = len(tables)

            # 计算所有表的总行数
            total_rows_all = 0
            for table_name in tables:
                table_count = self.dm_connector.get_table_count(table_name)
                total_rows_all += table_count
            self.progress.total_rows = total_rows_all
            self.progress.current_row = 0  # 重置当前行数

            self._notify_progress()

            for table_index, table_name in enumerate(tables):
                if self._stop_event.is_set():
                    break

                # 暂停检查
                self._pause_event.wait()

                self.progress.current_table = table_name
                self.progress.table_index = table_index
                self._notify_progress()

                # 获取表结构
                columns = self.dm_connector.get_table_info(table_name)
                if not columns:
                    error_msg = f"无法获取表 {table_name} 的结构"
                    log_to_gui(error_msg, "ERROR")
                    self.progress.error_count += 1
                    self.progress.error_message += error_msg + "\n"
                    self.progress.tables_progress[table_name] = {
                        "status": "failed",
                        "message": error_msg,
                    }
                    continue

                log_to_gui(f"表 {table_name} 结构获取成功，共 {len(columns)} 列")

                # 转换列定义
                converted_columns = []
                for col in columns:
                    converted_col = self.type_converter.get_column_definition(
                        col.copy()
                    )
                    converted_columns.append(converted_col)

                log_to_gui(f"表 {table_name} 列类型转换完成")

                # 自动优化大字段，确保行长度不超过MySQL限制
                optimized_columns = self.type_converter.optimize_large_columns(
                    converted_columns
                )

                # 预优化行大小
                optimized_columns = self.type_converter.optimize_for_row_size(
                    optimized_columns
                )

                # 清理无效默认值
                optimized_columns = self.type_converter.clean_invalid_defaults(
                    optimized_columns
                )

                log_to_gui(f"表 {table_name} 列优化完成")

                # 创建目标表
                if create_new_table:
                    if self.mysql_connector.check_table_exists(table_name):
                        if clear_existing_data:
                            log_to_gui(f"清空表 {table_name} 的现有数据")
                            self.mysql_connector.truncate_table(table_name)
                        # 如果不清空数据，跳过已存在的表
                        elif not clear_existing_data:
                            log_to_gui(f"表 {table_name} 已存在，跳过", "WARNING")
                            self.progress.success_count += self.progress.current_row
                            self.progress.tables_progress[table_name] = {
                                "status": "skipped",
                                "message": "表已存在",
                            }
                            continue
                    else:
                        # 生成创建表的SQL
                        create_sql = self.type_converter.get_create_table_sql(
                            table_name, optimized_columns
                        )
                        # 打印完整的建表SQL以便调试
                        log_to_gui(f"创建表 {table_name} 的SQL语句:")
                        log_to_gui(create_sql)

                        # 禁用外键检查和唯一约束检查来创建表
                        self.mysql_connector.execute_sql("SET FOREIGN_KEY_CHECKS = 0")
                        self.mysql_connector.execute_sql("SET UNIQUE_CHECKS = 0")
                        self.mysql_connector.execute_sql(
                            "SET GLOBAL innodb_stats_on_metadata = 0"
                        )
                        success, error_detail = self.mysql_connector.create_table(
                            create_sql
                        )
                        self.mysql_connector.execute_sql("SET UNIQUE_CHECKS = 1")
                        self.mysql_connector.execute_sql("SET FOREIGN_KEY_CHECKS = 1")

                        if not success:
                            # 检查是否是外键约束不匹配错误 (Error 3780)
                            if (
                                "3780" in error_detail
                                or "foreign key constraint" in error_detail.lower()
                            ):
                                error_msg = f"创建表 {table_name} 失败(外键约束问题): {error_detail}"
                                log_to_gui(error_msg, "WARNING")
                                # 标记表创建失败但继续尝试迁移数据
                                self.progress.tables_progress[table_name] = {
                                    "status": "warning",
                                    "message": error_msg + " - 跳过该表",
                                }
                                continue

                        if not success:
                            error_msg = f"创建表 {table_name} 失败: {error_detail}"
                            log_to_gui(error_msg, "ERROR")
                            self.progress.error_count += 1
                            self.progress.error_message += error_msg + "\n"
                            self.progress.tables_progress[table_name] = {
                                "status": "failed",
                                "message": error_msg,
                            }
                            continue

                        log_to_gui(f"表 {table_name} 创建成功")

                # 获取数据并迁移
                table_count = self.dm_connector.get_table_count(table_name)
                self.progress.total_rows = table_count
                self.progress.tables_progress[table_name] = {
                    "total_rows": table_count,
                    "current_row": 0,
                    "status": "processing",
                }

                if table_count == 0:
                    self.progress.tables_progress[table_name] = {
                        "status": "completed",
                        "message": "无数据",
                    }
                    continue

                # 分批读取和插入
                batch_size = 1000
                offset = 0

                while offset < table_count:
                    if self._stop_event.is_set():
                        break

                    # 暂停检查
                    self._pause_event.wait()

                    # 读取数据
                    rows, source_columns = self.dm_connector.get_table_data(
                        table_name, offset, batch_size
                    )
                    if not rows:
                        log_to_gui(f"表 {table_name}: 无更多数据，停止读取", "INFO")
                        break

                    log_to_gui(f"表 {table_name}: 读取到 {len(rows)} 条数据")

                    # 根据源表字段名匹配目标表字段定义
                    # 创建字段名到列定义的映射
                    col_map = {col["name"].upper(): col for col in columns}

                    # 转换数据类型
                    converted_rows = []
                    for row in rows:
                        converted_row = []
                        for i, value in enumerate(row):
                            # 使用源表字段名匹配
                            if i < len(source_columns):
                                source_col_name = source_columns[i]
                                col_def = col_map.get(source_col_name.upper(), {})
                                target_type = col_def.get("mysql_type", "VARCHAR")
                            else:
                                target_type = "VARCHAR"

                            converted_value = self.type_converter.convert_value(
                                value, target_type
                            )
                            converted_row.append(converted_value)
                        converted_rows.append(tuple(converted_row))

                    # 使用源表字段名作为插入的列名
                    column_names = source_columns

                    # 插入数据
                    inserted = self.mysql_connector.insert_data(
                        table_name, column_names, converted_rows, batch_size
                    )

                    if inserted > 0:
                        log_to_gui(f"表 {table_name}: 成功插入 {inserted} 条数据")
                        self.progress.current_row += inserted
                        self.progress.success_count += inserted

                        # 计算速度
                        if self._start_time is not None:
                            elapsed = time.time() - self._start_time
                        else:
                            elapsed = 0
                        if elapsed > 0:
                            self.progress.speed = self.progress.success_count / elapsed
                            self.progress.elapsed_time = elapsed
                    else:
                        log_to_gui(f"表 {table_name}: 数据插入失败", "ERROR")
                        self.progress.error_count += len(converted_rows)

                    self.progress.tables_progress[table_name]["current_row"] = (
                        self.progress.current_row
                    )
                    self._notify_progress()

                    offset += batch_size

                self.progress.tables_progress[table_name]["status"] = "completed"

            if not self._stop_event.is_set():
                self.progress.status = MigrationStatus.COMPLETED
            else:
                self.progress.status = MigrationStatus.CANCELLED

        except Exception as e:
            self.progress.status = MigrationStatus.FAILED
            self.progress.error_message = str(e)
            self.progress.tables_progress[self.progress.current_table] = {
                "status": "failed",
                "message": str(e),
            }

        finally:
            self._running = False
            self._notify_progress()

    def get_progress(self) -> MigrationProgress:
        """获取当前进度"""
        return self.progress

    def is_running(self) -> bool:
        """检查是否正在运行"""
        return self._running

    def _create_table_with_retry(
        self, table_name: str, columns: list
    ) -> tuple[bool, str]:
        """
        创建表并自动修复索引长度超限问题

        Args:
            table_name: 表名
            columns: 列定义列表

        Returns:
            (是否成功, 错误信息)
        """
        max_retries = 3
        current_columns = columns.copy()

        for attempt in range(max_retries):
            # 生成创建表的SQL
            create_sql = self.type_converter.get_create_table_sql(
                table_name, current_columns
            )

            log_to_gui(f"第 {attempt + 1} 次尝试创建表 {table_name}")

            success, error_detail = self.mysql_connector.create_table(create_sql)

            if success:
                log_to_gui(f"表 {table_name} 创建成功")
                return True, ""

            # 分析错误类型
            error_lower = error_detail.lower()

            # 检查是否是索引长度相关错误
            if any(
                keyword in error_lower
                for keyword in [
                    "specified key was too long",
                    "index column size too large",
                    "1071",
                    "1709",
                ]
            ):
                log_to_gui(
                    f"检测到索引长度超限，尝试自动修复: {error_detail}", "WARNING"
                )

                # 修复超长字段
                fixed_columns = self._fix_index_length_issues(current_columns)

                if fixed_columns == current_columns:
                    # 没有可以修复的字段了
                    log_to_gui(f"无法继续修复，所有大字段已处理", "ERROR")
                    return False, error_detail

                current_columns = fixed_columns
                log_to_gui(f"已调整字段类型，重新尝试创建", "INFO")
            else:
                # 不是索引长度错误，直接返回失败
                return False, error_detail

        return False, f"重试 {max_retries} 次后仍无法创建表"

    def _fix_index_length_issues(self, columns: list) -> list:
        """
        修复索引长度超限问题

        将最大的 VARCHAR 字段转换为 TEXT 类型

        Args:
            columns: 列定义列表

        Returns:
            修复后的列定义列表
        """
        import re

        fixed_columns = []
        max_varchar_col = None
        max_varchar_size = 0

        # 找出最大的 VARCHAR 字段
        for col in columns:
            mysql_type = col.get("mysql_type", "").upper()

            if "VARCHAR" in mysql_type and "(" in mysql_type:
                size_match = re.search(r"\((\d+)\)", mysql_type)
                if size_match:
                    size = int(size_match.group(1))
                    if size > max_varchar_size:
                        max_varchar_size = size
                        max_varchar_col = col

            fixed_columns.append(col.copy())

        # 如果找到大的 VARCHAR 字段，转换为 TEXT
        if max_varchar_col and max_varchar_size > 255:
            for col in fixed_columns:
                if col.get("name") == max_varchar_col.get("name"):
                    old_type = col["mysql_type"]
                    col["mysql_type"] = (
                        "LONGTEXT" if max_varchar_size > 16383 else "TEXT"
                    )
                    col["default"] = None
                    col["nullable"] = True
                    log_to_gui(
                        f"修复字段 {col['name']}: {old_type} -> {col['mysql_type']}",
                        "INFO",
                    )
                    break

        return fixed_columns
