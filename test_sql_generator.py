# -*- coding: utf-8 -*-
"""
测试生成的MySQL SQL语法正确性
"""

from type_converter import DaMengToMySQLTypeConverter


def test_create_table_sql():
    """测试生成建表SQL"""
    converter = DaMengToMySQLTypeConverter()

    # 测试用例1：基本表结构
    print("=" * 60)
    print("测试用例1：基本表结构")
    columns1 = [
        {
            "name": "id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": True,
            "default": None,
        },
        {
            "name": "username",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(255)",
            "nullable": False,
            "is_pk": False,
            "default": None,
        },
        {
            "name": "email",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(255)",
            "nullable": True,
            "is_pk": False,
            "default": None,
        },
        {
            "name": "age",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": False,
            "default": None,
        },
        {
            "name": "created_at",
            "type": "DATETIME",
            "mysql_type": "DATETIME",
            "nullable": False,
            "is_pk": False,
            "default": None,
        },
        {
            "name": "login_date",
            "type": "DATE",
            "mysql_type": "DATE",
            "nullable": False,
            "is_pk": False,
            "default": None,
        },
    ]
    sql1 = converter.get_create_table_sql("test_table", columns1)
    print(sql1)
    print()

    # 测试用例2：包含BLOB和TEXT类型
    print("=" * 60)
    print("测试用例2：包含BLOB和TEXT类型")
    columns2 = [
        {
            "name": "id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": True,
            "default": None,
        },
        {
            "name": "content",
            "type": "TEXT",
            "mysql_type": "LONGTEXT",
            "nullable": True,
            "is_pk": False,
            "default": "default content",
        },
        {
            "name": "data",
            "type": "BLOB",
            "mysql_type": "LONGBLOB",
            "nullable": True,
            "is_pk": False,
            "default": None,
        },
    ]
    sql2 = converter.get_create_table_sql("test_blob_table", columns2)
    print(sql2)
    print()

    # 测试用例3：包含默认值
    print("=" * 60)
    print("测试用例3：包含默认值")
    columns3 = [
        {
            "name": "id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": True,
            "default": None,
        },
        {
            "name": "status",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": False,
            "default": 1,
        },
        {
            "name": "name",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(255)",
            "nullable": False,
            "is_pk": False,
            "default": "unknown",
        },
        {
            "name": "created_time",
            "type": "DATETIME",
            "mysql_type": "DATETIME",
            "nullable": False,
            "is_pk": False,
            "default": "CURRENT_TIMESTAMP",
        },
    ]
    sql3 = converter.get_create_table_sql("test_default_table", columns3)
    print(sql3)
    print()

    # 测试用例4：复合主键
    print("=" * 60)
    print("测试用例4：复合主键")
    columns4 = [
        {
            "name": "user_id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": False,
            "default": None,
        },
        {
            "name": "role_id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": False,
            "default": None,
        },
        {
            "name": "created_at",
            "type": "DATETIME",
            "mysql_type": "DATETIME",
            "nullable": True,
            "is_pk": False,
            "default": None,
        },
    ]
    sql4 = converter.get_create_table_sql("test_pk_table", columns4)
    print(sql4)
    print()

    # 测试用例5：TIME类型
    print("=" * 60)
    print("测试用例5：TIME类型")
    columns5 = [
        {
            "name": "id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": True,
            "default": None,
        },
        {
            "name": "work_time",
            "type": "TIME",
            "mysql_type": "TIME",
            "nullable": False,
            "is_pk": False,
            "default": None,
        },
    ]
    sql5 = converter.get_create_table_sql("test_time_table", columns5)
    print(sql5)
    print()

    # 测试用例6：Decimal类型
    print("=" * 60)
    print("测试用例6：Decimal类型")
    columns6 = [
        {
            "name": "id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": True,
            "default": None,
        },
        {
            "name": "price",
            "type": "DECIMAL",
            "mysql_type": "DECIMAL(10,2)",
            "nullable": False,
            "is_pk": False,
            "default": 0.00,
        },
        {
            "name": "amount",
            "type": "NUMBER",
            "mysql_type": "DECIMAL(18,4)",
            "nullable": False,
            "is_pk": False,
            "default": None,
        },
    ]
    sql6 = converter.get_create_table_sql("test_decimal_table", columns6)
    print(sql6)
    print()

    # 测试用例7：包含字符串'NULL'作为默认值
    print("=" * 60)
    print("测试用例7：字符串'NULL'作为默认值")
    columns7 = [
        {
            "name": "id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": True,
            "default": None,
        },
        {
            "name": "dept_id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": True,
            "is_pk": False,
            "default": "NULL",  # 达梦数据库返回的默认值格式
        },
        {
            "name": "status",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(20)",
            "nullable": True,
            "is_pk": False,
            "default": "NULL",  # 达梦数据库返回的默认值格式
        },
        {
            "name": "created_at",
            "type": "DATETIME",
            "mysql_type": "DATETIME",
            "nullable": True,
            "is_pk": False,
            "default": "NULL",  # 达梦数据库返回的默认值格式
        },
    ]
    sql7 = converter.get_create_table_sql("test_null_default_table", columns7)
    print(sql7)
    print()

    # 测试用例8：模拟达梦数据库返回的带单引号的默认值
    print("=" * 60)
    print("测试用例8：达梦数据库带单引号的默认值")
    columns8 = [
        {
            "name": "id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": False,
            "default": None,
        },
        {
            "name": "username",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(30)",
            "nullable": False,
            "is_pk": False,
            "default": "''",  # 达梦返回的空字符串格式
        },
        {
            "name": "password",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(100)",
            "nullable": True,
            "is_pk": False,
            "default": "''",  # 达梦返回的空字符串格式
        },
        {
            "name": "email",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(50)",
            "nullable": True,
            "is_pk": False,
            "default": "''",  # 达梦返回的空字符串格式
        },
        {
            "name": "sex",
            "type": "INT",
            "mysql_type": "INT",
            "nullable": True,
            "is_pk": False,
            "default": "'0'",  # 达梦返回的数值默认值格式
        },
        {
            "name": "status",
            "type": "INT",
            "mysql_type": "INT",
            "nullable": False,
            "is_pk": False,
            "default": "'0'",  # 达梦返回的数值默认值格式
        },
        {
            "name": "deleted",
            "type": "TINYINT",
            "mysql_type": "TINYINT(1)",
            "nullable": False,
            "is_pk": False,
            "default": "'0'",  # 达梦返回的数值默认值格式
        },
        {
            "name": "tenant_id",
            "type": "BIGINT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": False,
            "default": "'0'",  # 达梦返回的数值默认值格式
        },
        {
            "name": "create_time",
            "type": "DATETIME",
            "mysql_type": "DATETIME",
            "nullable": False,
            "is_pk": False,
            "default": "CURRENT_TIMESTAMP",  # 达梦返回的特殊值
        },
        {
            "name": "remark",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(500)",
            "nullable": True,
            "is_pk": False,
            "default": "NULL",  # 达梦返回的NULL格式
        },
    ]
    sql8 = converter.get_create_table_sql("test_quoted_default_table", columns8)
    print(sql8)
    print()

    # 测试用例9：主键整数类型自动自增
    print("=" * 60)
    print("测试用例9：主键整数类型自动自增")
    columns9 = [
        {
            "name": "id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": False,  # 不设置，看是否自动添加
            "default": None,
        },
        {
            "name": "name",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(100)",
            "nullable": False,
            "is_pk": False,
            "default": None,
        },
    ]
    sql9 = converter.get_create_table_sql("test_auto_increment_table", columns9)
    print(sql9)
    print()

    # 测试用例10：复合主键（整数类型）- 不应自增
    print("=" * 60)
    print("测试用例10：复合主键（整数类型）- 不应自增")
    columns10 = [
        {
            "name": "user_id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": False,
            "default": None,
        },
        {
            "name": "role_id",
            "type": "INT",
            "mysql_type": "BIGINT",
            "nullable": False,
            "is_pk": True,
            "auto_increment": False,
            "default": None,
        },
    ]
    sql10 = converter.get_create_table_sql("test_composite_pk_table", columns10)
    print(sql10)
    print()

    # 测试用例11：主键非整数类型（字符串）- 不应自增
    print("=" * 60)
    print("测试用例11：主键非整数类型（字符串）- 不应自增")
    columns11 = [
        {
            "name": "code",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(50)",
            "nullable": False,
            "is_pk": True,
            "auto_increment": False,
            "default": None,
        },
        {
            "name": "name",
            "type": "VARCHAR",
            "mysql_type": "VARCHAR(100)",
            "nullable": True,
            "default": None,
        },
    ]
    sql11 = converter.get_create_table_sql("test_string_pk_table", columns11)
    print(sql11)
    print()

    print("=" * 60)
    print("所有测试用例生成完成！")
    print("请检查上面的SQL语句是否符合MySQL规范。")


if __name__ == "__main__":
    test_create_table_sql()
