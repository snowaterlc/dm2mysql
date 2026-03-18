# -*- coding: utf-8 -*-
"""
完整的自动优化功能演示
"""

from type_converter import DaMengToMySQLTypeConverter

def demo_complete_optimization():
    """演示完整的自动优化功能"""
    print("=== 达梦到MySQL自动优化功能演示 ===\n")
    
    # 创建转换器（使用默认的65535字节限制）
    converter = DaMengToMySQLTypeConverter()
    
    # 测试场景1：正常大小的表（不应该优化）
    print("场景1：正常大小表")
    normal_columns = [
        {"name": "id", "type": "INT", "size": 4, "nullable": False, "is_pk": True},
        {"name": "name", "type": "VARCHAR", "size": 100, "nullable": True},
        {"name": "age", "type": "INT", "size": 4, "nullable": True},
        {"name": "email", "type": "VARCHAR", "size": 255, "nullable": True}
    ]
    
    normal_converted = [converter.get_column_definition(col.copy()) for col in normal_columns]
    # 修正显示
    for col in normal_converted:
        if col["mysql_type"] == "VARCHAR" and col.get("size"):
            col["mysql_type"] = f"VARCHAR({col['size']})"
    normal_size = converter.estimate_row_size(normal_converted)
    normal_optimized = converter.optimize_large_columns(normal_converted)
    
    print(f"  原始行大小: {normal_size} 字节")
    print(f"  是否进行了优化: {'是' if len(normal_optimized) != len(normal_converted) else '否'}")
    print()
    
    # 测试场景2：大字段表（应该优化）
    print("场景2：包含大字段的表")
    large_columns = [
        {"name": "id", "type": "BIGINT", "size": 8, "nullable": False, "is_pk": True},
        {"name": "title", "type": "VARCHAR", "size": 1000, "nullable": True},
        {"name": "content", "type": "VARCHAR", "size": 5000, "nullable": True},
        {"name": "description", "type": "VARCHAR", "size": 2000, "nullable": True},
        {"name": "notes", "type": "VARCHAR", "size": 1500, "nullable": True},
        {"name": "status", "type": "CHAR", "size": 300, "nullable": True}
    ]
    
    large_converted = [converter.get_column_definition(col.copy()) for col in large_columns]
    # 修正显示
    for col in large_converted:
        if col["mysql_type"] == "VARCHAR" and col.get("size"):
            col["mysql_type"] = f"VARCHAR({col['size']})"
    large_size = converter.estimate_row_size(large_converted)
    large_optimized = converter.optimize_large_columns(large_converted)
    # 修正优化后显示
    for col in large_optimized:
        if col["mysql_type"] == "VARCHAR" and col.get("size"):
            col["mysql_type"] = f"VARCHAR({col['size']})"
    
    print(f"  原始行大小: {large_size} 字节")
    print(f"  优化后行大小: {converter.estimate_row_size(large_optimized)} 字节")
    print(f"  优化的列:")
    
    original_types = {col["name"]: col.get("mysql_type", "") for col in large_converted}
    optimized_types = {col["name"]: col.get("mysql_type", "") for col in large_optimized}
    
    for col_name, opt_type in optimized_types.items():
        orig_type = original_types.get(col_name, "")
        if orig_type != opt_type:
            print(f"    {col_name}: {orig_type} -> {opt_type}")
    
    print()
    
    # 测试场景3：极端情况（很多大字段）
    print("场景3：极端大字段情况")
    extreme_columns = [
        {"name": "id", "type": "INT", "size": 4, "nullable": False, "is_pk": True}
    ]
    
    # 添加多个大VARCHAR字段
    for i in range(10):
        extreme_columns.append({
            "name": f"field_{i}",
            "type": "VARCHAR", 
            "size": 3000 + i * 500,  # 递增的大字段
            "nullable": True
        })
    
    extreme_converted = [converter.get_column_definition(col.copy()) for col in extreme_columns]
    extreme_size = converter.estimate_row_size(extreme_converted)
    extreme_optimized = converter.optimize_large_columns(extreme_converted)
    
    print(f"  原始行大小: {extreme_size} 字节")
    print(f"  优化后行大小: {converter.estimate_row_size(extreme_optimized)} 字节")
    print(f"  转换的字段数量: {len([1 for col_name in optimized_types.keys() if original_types.get(col_name, '') != optimized_types.get(col_name, '')])}")
    
    print("\n=== 功能总结 ===")
    print("✓ 自动检测行长度是否超出MySQL限制")
    print("✓ 智能识别需要优化的大字段")
    print("✓ 按优先级转换大字段为TEXT类型")
    print("✓ 自动清除TEXT类型的默认值")
    print("✓ 保证表结构在MySQL中可创建")
    print("✓ 记录转换过程便于调试")

if __name__ == "__main__":
    demo_complete_optimization()