# -*- coding: utf-8 -*-
"""
数据类型转换模块
处理达梦数据库到MySQL的数据类型映射
"""

from typing import Any, Dict, List, Optional, Tuple
import re


class DaMengToMySQLTypeConverter:
    """达梦到MySQL数据类型转换器"""

    # 达梦到MySQL的基本类型映射
    TYPE_MAPPING = {
        # 数值类型
        "INT": "BIGINT",
        "INTEGER": "BIGINT",
        "BIGINT": "BIGINT",
        "SMALLINT": "INT",
        "TINYINT": "INT",
        "FLOAT": "DOUBLE",
        "DOUBLE": "DOUBLE",
        "DECIMAL": "DECIMAL",
        "NUMERIC": "DECIMAL",
        "NUMBER": "DECIMAL",
        # 字符串类型
        "CHAR": "VARCHAR",
        "VARCHAR": "VARCHAR",
        "VARCHAR2": "VARCHAR",
        "NVARCHAR": "VARCHAR",
        "NVARCHAR2": "VARCHAR",
        "CLOB": "LONGTEXT",
        "NCLOB": "LONGTEXT",
        "TEXT": "LONGTEXT",
        # 日期时间类型 - 统一使用DATETIME
        "DATE": "DATETIME",
        "TIME": "DATETIME",
        "DATETIME": "DATETIME",
        "TIMESTAMP": "DATETIME",
        "YEAR": "DATETIME",
        # 二进制类型
        "BLOB": "LONGBLOB",
        "BYTEA": "LONGBLOB",
        "BINARY": "VARBINARY",
        "VARBINARY": "VARBINARY",
        # 布尔类型
        "BOOLEAN": "TINYINT(1)",
        "BIT": "TINYINT(1)",
        # 达梦特有类型
        "IMAGE": "LONGBLOB",
        "NTEXT": "LONGTEXT",
    }

    def __init__(self, max_row_size: int = 65535):
        """
        初始化转换器

        Args:
            max_row_size: MySQL最大行大小，默认65535字节
        """
        self.max_row_size = max_row_size
        self.conversion_attempts = {}  # 记录转换尝试次数

    def estimate_row_size(self, columns: List[Dict[str, Any]]) -> int:
        """
        估算行大小

        Args:
            columns: 列定义列表

        Returns:
            估算的行大小(字节)
        """
        total_size = 0
        for col in columns:
            mysql_type = col.get("mysql_type", "").upper()

            # 处理带参数的类型
            if "(" in mysql_type:
                type_name = mysql_type.split("(")[0]
                params = re.findall(r"\(([^)]+)\)", mysql_type)
                if params:
                    param = params[0]
                    if type_name in ["CHAR", "VARCHAR"]:
                        try:
                            size = int(param)
                            # CHAR按实际大小计算，VARCHAR按最大值估算
                            if type_name == "CHAR":
                                total_size += size
                            else:  # VARCHAR
                                total_size += min(size, 255)  # 按平均长度估算
                        except ValueError:
                            pass
                    elif type_name in ["DECIMAL", "NUMERIC"]:
                        # DECIMAL(M,D) 估算为 4字节每4位
                        parts = param.split(",")
                        if len(parts) >= 1:
                            precision = int(parts[0])
                            total_size += (precision + 3) // 4 * 4
            else:
                # 固定长度类型
                if mysql_type in ["INT", "INTEGER"]:
                    total_size += 4
                elif mysql_type == "BIGINT":
                    total_size += 8
                elif mysql_type in ["FLOAT", "REAL"]:
                    total_size += 4
                elif mysql_type in ["DOUBLE", "DECIMAL"]:
                    total_size += 8
                elif "DATE" in mysql_type:
                    total_size += 3
                elif "TIME" in mysql_type:
                    total_size += 3
                elif "DATETIME" in mysql_type or "TIMESTAMP" in mysql_type:
                    total_size += 8
                elif mysql_type in ["TEXT", "LONGTEXT"]:
                    # TEXT类型按小值估算（因为是动态长度）
                    total_size += 10
                elif mysql_type in ["BLOB", "LONGBLOB"]:
                    total_size += 100

        return total_size

    def optimize_large_columns(
        self, columns: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        优化大字段列，将可能导致行超长的字段转换为TEXT类型

        Args:
            columns: 列定义列表

        Returns:
            优化后的列定义列表
        """
        # 按列名记录原始类型，避免重复转换
        column_types = {col["name"]: col.get("mysql_type", "") for col in columns}

        # 估算当前行大小
        current_size = self.estimate_row_size(columns)

        if current_size <= self.max_row_size:
            return columns

        # 需要优化，按优先级转换大字段
        optimized_columns = columns.copy()
        size_to_reduce = current_size - self.max_row_size

        # 优先级排序：VARCHAR(大) > CHAR(大) > 其他可变长度类型
        # MySQL 8 索引限制：utf8mb4 编码下最大 768 字符
        MAX_VARCHAR_SIZE = 768
        large_columns = []
        for col in optimized_columns:
            mysql_type = col.get("mysql_type", "").upper()
            if "VARCHAR" in mysql_type and "(" in mysql_type:
                size_match = re.search(r"\((\d+)\)", mysql_type)
                if size_match and int(size_match.group(1)) > MAX_VARCHAR_SIZE:
                    large_columns.append((col, int(size_match.group(1)), "VARCHAR"))
            elif "CHAR" in mysql_type and "(" in mysql_type:
                size_match = re.search(r"\((\d+)\)", mysql_type)
                if size_match and int(size_match.group(1)) > 100:
                    large_columns.append((col, int(size_match.group(1)), "CHAR"))

        # 按大小降序排序
        large_columns.sort(key=lambda x: x[1], reverse=True)

        # 逐个转换大字段直到满足要求
        reduced_size = 0
        for col_info, size, col_type in large_columns:
            if reduced_size >= size_to_reduce:
                break

            col_name = col_info["name"]
            # 记录转换尝试
            if col_name not in self.conversion_attempts:
                self.conversion_attempts[col_name] = 0
            self.conversion_attempts[col_name] += 1

            # 转换为TEXT类型
            if col_type == "VARCHAR":
                col_info["mysql_type"] = "LONGTEXT" if size > 16383 else "TEXT"
            elif col_type == "CHAR":
                col_info["mysql_type"] = "TEXT"

            # 清除默认值（TEXT类型不支持默认值）
            col_info["default"] = None
            col_info["nullable"] = True

            # 估算减少的大小
            if col_type == "VARCHAR":
                reduced_size += min(size, 255)  # 估算平均减少量
            elif col_type == "CHAR":
                reduced_size += size

            print(
                f"自动优化: {col_name} ({col_type}({size}) -> {col_info['mysql_type']})"
            )

        # 再次检查是否满足要求
        new_size = self.estimate_row_size(optimized_columns)
        if new_size > self.max_row_size:
            # 如果还是超长，强制转换所有大字段
            # MySQL 8 索引限制：utf8mb4 编码下最大 768 字符 (3072/4)
            MAX_INDEX_SIZE = 768
            for col in optimized_columns:
                mysql_type = col.get("mysql_type", "").upper()
                if mysql_type in ["VARCHAR", "CHAR"] and "(" in mysql_type:
                    size_match = re.search(r"\((\d+)\)", mysql_type)
                    if size_match and int(size_match.group(1)) > MAX_INDEX_SIZE:
                        col["mysql_type"] = "LONGTEXT"
                        col["default"] = None
                        col["nullable"] = True
                        print(f"强制转换: {col['name']} -> LONGTEXT")

        return optimized_columns

    def convert_type(self, dm_type: str, size: Optional[int] = None) -> str:
        """
        转换数据类型

        Args:
            dm_type: 达梦数据类型
            size: 数据大小

        Returns:
            MySQL数据类型
        """
        dm_type_upper = dm_type.upper().strip()

        # 处理带参数的类型
        if "(" in dm_type_upper:
            type_name = dm_type_upper.split("(")[0]
            params = re.findall(r"\(([^)]+)\)", dm_type_upper)
            param = params[0] if params else ""

            if type_name in [
                "CHAR",
                "VARCHAR",
                "NVARCHAR",
                "NVARCHAR2",
                "BINARY",
                "VARBINARY",
            ]:
                try:
                    size = int(param)
                    # MySQL 8 索引限制：utf8mb4 编码下最大 768 字符 (3072/4)
                    MAX_INDEX_SIZE = 768
                    # 根据大小调整类型
                    if type_name == "CHAR" and size > 255:
                        return "TEXT"
                    elif type_name in ["VARCHAR", "NVARCHAR", "NVARCHAR2"]:
                        if size > 16383:
                            return "LONGTEXT"
                        elif size > MAX_INDEX_SIZE:
                            # 超过索引限制，使用 TEXT 类型
                            return "TEXT"
                        else:
                            return f"{type_name}({size})"
                    elif size > self.max_row_size:
                        return "LONGTEXT"
                    else:
                        return f"{type_name}({size})"
                except:
                    # 如果解析失败，使用默认大小
                    if type_name in ["VARCHAR", "NVARCHAR", "NVARCHAR2"]:
                        return "VARCHAR(255)"
                    elif type_name == "CHAR":
                        return "CHAR(1)"
                    else:
                        return self.TYPE_MAPPING.get(type_name, "TEXT")

            elif type_name in ["DECIMAL", "NUMERIC"]:
                return f"DECIMAL({param})"

            elif type_name in ["INT", "INTEGER"]:
                return "BIGINT"

            else:
                return self.TYPE_MAPPING.get(type_name, "TEXT")

        # 处理不带参数的类型
        base_type = self.TYPE_MAPPING.get(dm_type_upper, "TEXT")

        # 确保字符串类型有长度
        if base_type == "VARCHAR":
            # 使用传入的 size 或默认值 255
            actual_size = size if size and size > 0 else 255
            return f"VARCHAR({actual_size})"
        elif base_type == "CHAR":
            actual_size = size if size and size > 0 else 1
            return f"CHAR({actual_size})"

        return base_type

    def clean_invalid_defaults(
        self, columns: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        清理无效的默认值
        MySQL 不接受 '0000-00-00'、'0000-00-00 00:00:00' 等无效日期作为默认值

        Args:
            columns: 列定义列表

        Returns:
            清理后的列定义列表
        """
        cleaned_columns = []
        # 无效的日期时间值（各种格式）
        invalid_date_patterns = [
            "0000-00-00",
            "0000-00-00 00:00:00",
            "0000-00-00 00:00:00.000000",
            "1000-01-01",
        ]

        for col in columns:
            col_copy = col.copy()
            default_val = col_copy.get("default")

            if default_val is not None and isinstance(default_val, str):
                default_stripped = default_val.strip()
                default_upper = default_stripped.upper()

                # 检查是否是无意义的默认值
                is_invalid = False

                # 检查无效日期（去掉引号后检查）
                inner_val = default_stripped
                if default_stripped.startswith("'") and default_stripped.endswith("'"):
                    inner_val = default_stripped[1:-1]

                inner_upper = inner_val.upper()

                for pattern in invalid_date_patterns:
                    if pattern in inner_upper:
                        is_invalid = True
                        break

                # 检查特殊值 - 这些是有效的，不需要清理
                valid_special_values = [
                    "CURRENT_TIMESTAMP",
                    "CURRENT_DATE",
                    "CURRENT_TIME",
                    "CURRENT_TIMESTAMP()",
                    "CURRENT_DATE()",
                    "CURRENT_TIME()",
                    "NOW()",
                    "NOW",
                    "GETDATE()",
                    "NULL",
                    "TRUE",
                    "FALSE",
                    "SYSDATE",
                    "SYSDATE()",
                ]

                # 如果是数字类型，检查默认值是否是无效的字符串
                mysql_type = col_copy.get("mysql_type", "").upper()
                is_numeric_type = any(
                    t in mysql_type
                    for t in [
                        "INT",
                        "BIGINT",
                        "SMALLINT",
                        "TINYINT",
                        "DECIMAL",
                        "NUMERIC",
                        "FLOAT",
                        "DOUBLE",
                    ]
                )

                if is_invalid or (
                    default_stripped.startswith("'")
                    and default_stripped.endswith("'")
                    and inner_upper not in valid_special_values
                    and is_numeric_type
                ):
                    # 如果是数字类型但默认值是字符串（除了特殊值），需要判断是否有效数字
                    if is_numeric_type and not is_invalid:
                        try:
                            # 尝试解析为数字
                            float(inner_val)
                            is_invalid = False
                        except:
                            is_invalid = True

                # 如果无效，设置默认值为 NULL
                if is_invalid:
                    # 对于布尔类型，如果没有默认值，设置为 0 (FALSE)
                    mysql_type = col_copy.get("mysql_type", "").upper()
                    if "TINYINT(1)" in mysql_type or "BOOLEAN" in mysql_type:
                        col_copy["default"] = "0"
                        print(
                            f"清理无效默认值(布尔): {col_copy['name']} ({default_val}) -> 0"
                        )
                    else:
                        col_copy["default"] = None
                        print(
                            f"清理无效默认值: {col_copy['name']} ({default_val}) -> NULL"
                        )

            cleaned_columns.append(col_copy)

        return cleaned_columns

    def optimize_for_row_size(
        self, columns: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        预优化字段类型以避免行大小超限问题
        MySQL 行大小限制：65535 字节（不包括 BLOB/TEXT 类型）

        Args:
            columns: 列定义列表

        Returns:
            优化后的列定义列表
        """
        import re

        # 先计算总行大小
        total_size = 0
        varchar_columns = []
        non_varchar_columns = []

        for col in columns:
            col_copy = col.copy()
            mysql_type = col_copy.get("mysql_type", "").upper()

            if "VARCHAR" in mysql_type and "(" in mysql_type:
                size_match = re.search(r"\((\d+)\)", mysql_type)
                if size_match:
                    size = int(size_match.group(1))
                    varchar_columns.append((col_copy, size))
                    # VARCHAR 在 utf8mb4 下每个字符最多 4 字节
                    total_size += size * 4
                else:
                    non_varchar_columns.append(col_copy)
                    total_size += 255 * 4
            elif "CHAR" in mysql_type and "(" in mysql_type:
                size_match = re.search(r"\((\d+)\)", mysql_type)
                if size_match:
                    size = int(size_match.group(1))
                    varchar_columns.append((col_copy, size))
                    total_size += size * 4
                else:
                    non_varchar_columns.append(col_copy)
            elif (
                "TEXT" in mysql_type
                or "LONGTEXT" in mysql_type
                or "BLOB" in mysql_type
                or "LONGBLOB" in mysql_type
            ):
                # 这些类型不计入行大小
                non_varchar_columns.append(col_copy)
            else:
                # 其他类型按估算计入大小
                if "INT" in mysql_type or "BIGINT" in mysql_type:
                    total_size += 8
                elif "SMALLINT" in mysql_type:
                    total_size += 6
                elif "DECIMAL" in mysql_type or "NUMERIC" in mysql_type:
                    size_match = re.search(r"\((\d+)\)", mysql_type)
                    if size_match:
                        precision = int(size_match.group(1))
                        total_size += (precision + 2) // 2 + 1
                    else:
                        total_size += 8
                elif "DATETIME" in mysql_type or "TIMESTAMP" in mysql_type:
                    total_size += 5
                elif "DATE" in mysql_type:
                    total_size += 3
                elif "TIME" in mysql_type:
                    total_size += 3
                else:
                    total_size += 10  # 默认估算
                non_varchar_columns.append(col_copy)

        # 按大小降序排序，优先转换最大的字段
        varchar_columns.sort(key=lambda x: x[1], reverse=True)

        MAX_ROW_SIZE = 60000  # 留一些余量
        converted_indices = set()  # 记录需要转换的字段索引

        # 如果行大小超限，转换大字段
        for i, (col, size) in enumerate(varchar_columns):
            if total_size <= MAX_ROW_SIZE:
                break

            # 转换为 TEXT
            old_type = col["mysql_type"]
            col["mysql_type"] = "LONGTEXT" if size > 16383 else "TEXT"
            col["default"] = None
            col["nullable"] = True
            print(f"预优化-行大小: {col['name']} {old_type} -> {col['mysql_type']}")
            total_size -= size * 4  # 移除原来的大小
            converted_indices.add(i)

        # 合并结果：所有非 VARCHAR 字段 + 所有 VARCHAR 字段（无论是否转换）
        result = list(non_varchar_columns)
        for i, (col, size) in enumerate(varchar_columns):
            result.append(col)

        return result

    def get_column_definition(self, column_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取转换后的列定义

        Args:
            column_info: 包含列信息的字典
                - name: 列名
                - type: 达梦数据类型
                - size: 数据大小
                - nullable: 是否可空
                - default: 默认值
                - is_pk: 是否主键

        Returns:
            转换后的列定义字典
        """
        original_type = column_info.get("type", "VARCHAR")
        size = column_info.get("size")

        mysql_type = self.convert_type(original_type, size)

        # 如果类型被转换为TEXT或LONGTEXT，需要调整默认值
        if mysql_type in ["TEXT", "LONGTEXT"]:
            column_info["default"] = None

        # 大字段需要特殊处理
        if mysql_type in ["LONGTEXT", "LONGBLOB"]:
            column_info["nullable"] = True

        column_info["mysql_type"] = mysql_type
        return column_info

    def adjust_table_for_large_data(
        self, columns: List[Dict[str, Any]], chunk_size: int = 10000
    ) -> Dict[str, Any]:
        """
        调整表结构以适应大量数据

        Args:
            columns: 列定义列表
            chunk_size: 分块大小

        Returns:
            调整后的配置信息
        """
        config = {
            "use_transaction": True,
            "batch_size": min(chunk_size, 1000),
            "chunk_size": chunk_size,
            "need_split_table": False,
            "split_columns": [],
        }

        # 检查是否有大字段
        large_columns = []
        total_fixed_size = 0

        for col in columns:
            col_type = col.get("mysql_type", "").upper()
            if col_type in ["LONGTEXT", "LONGBLOB", "BLOB", "TEXT"]:
                large_columns.append(col["name"])
            else:
                # 估算固定长度字段大小
                size_match = re.search(r"\((\d+)\)", col_type)
                if size_match:
                    total_fixed_size += int(size_match.group(1))

        # 如果固定字段太大，需要考虑分表
        if total_fixed_size > self.max_row_size:
            config["need_split_table"] = True
            config["split_columns"] = large_columns

        return config

    def convert_value(self, value: Any, target_type: str) -> Any:
        """
        转换数据值

        Args:
            value: 原始值
            target_type: 目标类型

        Returns:
            转换后的值
        """
        if value is None:
            return None

        target_type_upper = target_type.upper()

        try:
            if "DATE" in target_type_upper and target_type_upper != "YEAR":
                if isinstance(value, str):
                    # 尝试解析日期字符串
                    try:
                        from datetime import datetime

                        return datetime.strptime(value.split(" ")[0], "%Y-%m-%d").date()
                    except:
                        return value
                return value

            elif "TIME" in target_type_upper:
                if isinstance(value, str):
                    try:
                        from datetime import datetime

                        return datetime.strptime(
                            value.split(" ")[-1], "%H:%M:%S"
                        ).time()
                    except:
                        return value
                return value

            elif target_type_upper == "BOOLEAN" or target_type_upper == "BIT":
                if isinstance(value, bool):
                    return value
                elif isinstance(value, (int, float)):
                    return bool(value)
                elif isinstance(value, str):
                    return value.lower() in ["true", "1", "yes", "y"]
                else:
                    return bool(value)

            elif target_type_upper in ["INT", "BIGINT", "SMALLINT", "TINYINT"]:
                if isinstance(value, (int, float)):
                    return int(value)
                elif isinstance(value, str):
                    return int(float(value)) if value else 0
                else:
                    return int(value)

            elif target_type_upper in ["FLOAT", "DOUBLE", "DECIMAL"]:
                if isinstance(value, (int, float)):
                    return float(value)
                elif isinstance(value, str):
                    return float(value) if value else 0.0
                else:
                    return float(value)

            else:
                return value

        except Exception as e:
            print(f"值转换错误: {value} -> {target_type}: {e}")
            return value

    def get_create_table_sql(
        self, table_name: str, columns: List[Dict[str, Any]]
    ) -> str:
        """
        生成MySQL创建表SQL

        Args:
            table_name: 表名
            columns: 列定义列表

        Returns:
            SQL语句
        """
        column_defs = []

        # 统计主键数量
        pk_columns = [col for col in columns if col.get("is_pk", False)]
        single_pk = len(pk_columns) == 1  # 只有一个主键时才可能自增

        for col in columns:
            col_def = f"`{col['name']}` {col['mysql_type']}"
            mysql_type_upper = col["mysql_type"].upper()

            # 检查是否为数值类型（可用于 AUTO_INCREMENT 的整数类型）
            is_integer = any(
                t in mysql_type_upper
                for t in [
                    "INT",
                    "BIGINT",
                    "SMALLINT",
                    "TINYINT",
                ]
            )
            # 所有数值类型（包括 DECIMAL）
            is_numeric = is_integer or any(
                t in mysql_type_upper
                for t in [
                    "FLOAT",
                    "DOUBLE",
                    "DECIMAL",
                    "NUMERIC",
                ]
            )

            # 检查是否为日期时间类型
            is_datetime = any(
                t in mysql_type_upper for t in ["DATE", "TIME", "DATETIME", "TIMESTAMP"]
            )

            # 处理NULL约束
            # MySQL规范：主键列必须是NOT NULL
            is_pk = col.get("is_pk", False)
            is_nullable = col.get("nullable", True)

            if is_pk or is_nullable == False:
                col_def += " NOT NULL"

            # MySQL规范：BLOB和TEXT类型不能有默认值
            has_default = col.get("default") is not None
            default_val = col.get("default")

            # 对于可空且没有默认值的字段，添加 DEFAULT NULL
            if (
                is_nullable
                and not has_default
                and not any(t in mysql_type_upper for t in ["TEXT", "BLOB"])
            ):
                col_def += " DEFAULT NULL"
            elif has_default and not any(
                t in mysql_type_upper for t in ["TEXT", "BLOB"]
            ):
                if is_datetime:
                    # 对于日期时间类型，验证默认值格式
                    if isinstance(default_val, str):
                        # 先去掉引号
                        default_clean = default_val.strip()
                        if default_clean.startswith("'") and default_clean.endswith(
                            "'"
                        ):
                            default_clean = default_clean[1:-1]
                        default_upper = default_clean.upper()
                        # 检查是否为NULL值（字符串形式）
                        if default_upper == "NULL":
                            col_def += " DEFAULT NULL"
                        # 允许MySQL的特殊默认值和达梦数据库的日期时间函数
                        elif default_upper in [
                            "CURRENT_TIMESTAMP",
                            "CURRENT_DATE",
                            "CURRENT_TIME",
                            "CURRENT_TIMESTAMP()",
                            "CURRENT_DATE()",
                            "CURRENT_TIME()",
                            "NOW()",
                            "NOW",
                            "GETDATE()",
                            "SYSDATE",
                            "SYSDATE()",
                            "SYSTIMESTAMP",
                            "SYSTIMESTAMP()",
                            "LOCALTIME",
                            "LOCALTIME()",
                            "LOCALTIMESTAMP",
                            "LOCALTIMESTAMP()",
                        ]:
                            # 统一转换为 MySQL 标准语法
                            mysql_default = "CURRENT_TIMESTAMP"
                            if "DATE" in default_upper and "TIME" not in default_upper:
                                mysql_default = "CURRENT_DATE"
                            elif (
                                "TIME" in default_upper and "DATE" not in default_upper
                            ):
                                mysql_default = "CURRENT_TIMESTAMP"
                            elif "LOCALTIME" in default_upper:
                                mysql_default = "LOCALTIME"
                            elif "LOCALTIMESTAMP" in default_upper:
                                mysql_default = "LOCALTIMESTAMP"
                            col_def += f" DEFAULT {mysql_default}"
                        elif default_upper.startswith("BIN_TO_NUM"):
                            # 处理其他 BIN_TO_NUM 格式
                            import re

                            match = re.search(r"BIN_TO_NUM\((\d+)\)", default_upper)
                            if match:
                                col_def += f" DEFAULT {match.group(1)}"
                            else:
                                col_def += " DEFAULT 0"
                        elif default_clean and default_clean != "":
                            # 其他字符串值（如具体日期时间），处理达梦数据库返回的格式
                            # 转义内部单引号
                            escaped_val = default_clean.replace("'", "''")
                            col_def += f" DEFAULT '{escaped_val}'"
                    else:
                        col_def += f" DEFAULT {default_val}"
                elif isinstance(default_val, str):
                    # 检查是否为NULL值（字符串形式）
                    default_val_stripped = default_val.strip()
                    if default_val_stripped.upper() == "NULL":
                        col_def += " DEFAULT NULL"
                    else:
                        # 处理达梦数据库返回的默认值格式（可能已包含单引号）
                        # 先去掉首尾的单引号
                        if default_val_stripped.startswith(
                            "'"
                        ) and default_val_stripped.endswith("'"):
                            inner_val = default_val_stripped[1:-1]
                        else:
                            inner_val = default_val_stripped

                        # 检查是否为数值类型且默认值是数字
                        if (
                            is_numeric
                            and inner_val.replace(".", "", 1)
                            .replace("-", "", 1)
                            .isdigit()
                        ):
                            col_def += f" DEFAULT {inner_val}"
                        else:
                            # 转义内部单引号
                            escaped_val = inner_val.replace("'", "''")
                            col_def += f" DEFAULT '{escaped_val}'"
                else:
                    col_def += f" DEFAULT {default_val}"

            # 如果列是 NOT NULL 且是数值类型，但没有有效的默认值，添加 DEFAULT 0
            # 但主键列和auto_increment列除外
            if (
                is_numeric
                and not is_pk
                and not col.get("auto_increment", False)
                and not is_nullable
                and col.get("default") is None
            ):
                # 检查是否已经有默认值
                if "DEFAULT" not in col_def:
                    col_def += " DEFAULT 0"

            # MySQL规范：所有日期时间类型统一为DATETIME，默认应为NULL
            # 只有当用户明确设置了默认值时才使用，不自动添加默认值

            # 处理auto_increment列
            # MySQL规范：AUTO_INCREMENT列必须是主键或唯一索引的一部分
            # 且必须是整数类型（INT/BIGINT/SMALLINT/TINYINT），DECIMAL 不能用于 AUTO_INCREMENT
            # 且不应该有显式默认值（除了隐式的0）
            # 如果主键是整数类型且只有一个主键，自动设置auto_increment
            if (
                single_pk
                and is_pk
                and is_integer  # 必须是整数类型，DECIMAL 不行
                and not col.get("auto_increment", False)
            ):
                col["auto_increment"] = True

            if col.get("auto_increment", False):
                col_def += " AUTO_INCREMENT"
                # AUTO_INCREMENT列不应该有DEFAULT值（移除之前可能添加的）
                col_def = col_def.replace(" DEFAULT 0", "")
                col_def = col_def.replace(" DEFAULT CURRENT_TIMESTAMP", "")
                col_def = col_def.replace(" DEFAULT '1000-01-01'", "")
                col_def = col_def.replace(" DEFAULT '00:00:00'", "")

            column_defs.append(col_def)

        # 添加主键
        pk_columns = [col["name"] for col in columns if col.get("is_pk", False)]
        if pk_columns:
            column_defs.append(
                f"PRIMARY KEY ({', '.join([f'`{pk}`' for pk in pk_columns])})"
            )

        sql = f"CREATE TABLE IF NOT EXISTS `{table_name}` (\n"
        sql += ",\n".join(["    " + col for col in column_defs])
        sql += "\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"

        return sql
