# -*- coding: utf-8 -*-
"""
主GUI界面模块
提供达梦数据库到MySQL迁移的图形界面
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
from typing import Callable, Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime
import threading
import json

from config import ConfigManager, DaMengConfig, MySQLConfig
from db_connect import DaMengConnector, MySQLConnector
from migration_worker import MigrationWorker, MigrationProgress, MigrationStatus


@dataclass
class AppConfig:
    """应用配置"""

    dm_config: Optional[DaMengConfig] = None
    mysql_config: Optional[MySQLConfig] = None
    selected_tables: List[str] = field(default_factory=list)
    create_new_table: bool = True
    clear_existing_data: bool = False

    create_new_table: bool = True
    clear_existing_data: bool = False


class DatabaseMigrationGUI:
    """数据库迁移GUI主类"""

    def __init__(self, root: tk.Tk):
        """
        初始化GUI

        Args:
            root: Tkinter根窗口
        """
        self.root = root
        self.root.title("达梦数据库到MySQL8迁移工具")
        self.root.geometry("1000x750")
        self.root.minsize(1000, 750)

        # 配置
        self.config_manager = ConfigManager()
        self.config_manager.load()

        self.dm_connector = None
        self.mysql_connector = None
        self.migration_worker = None

        # 界面样式
        self.setup_styles()

        # 创建界面
        self.create_widgets()

        # 初始化数据
        self.tables_data: Dict[str, Dict] = {}

        # 绑定窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_styles(self):
        """设置界面样式"""
        style = ttk.Style()
        style.theme_use("clam")

        # 自定义样式
        style.configure("TFrame", background="#f5f5f5")
        style.configure("TLabelframe", background="#f5f5f5", font=("微软雅黑", 9))
        style.configure("TLabelframe.Label", background="#f5f5f5", font=("微软雅黑", 9))
        style.configure(
            "Header.TLabel", font=("微软雅黑", 12, "bold"), foreground="#333"
        )
        style.configure("Status.TLabel", font=("微软雅黑", 9), foreground="#666")
        style.configure("Success.TLabel", foreground="#28a745")
        style.configure("Error.TLabel", foreground="#dc3545")
        style.configure("Warning.TLabel", foreground="#ffc107")

        # 按钮样式
        style.configure("Primary.TButton", font=("微软雅黑", 9), padding=5)
        style.configure("Success.TButton", font=("微软雅黑", 9), padding=5)
        style.configure("Danger.TButton", font=("微软雅黑", 9), padding=5)

        # Treeview样式
        style.configure("Treeview", font=("微软雅黑", 9), rowheight=25)
        style.configure("Treeview.Heading", font=("微软雅黑", 9, "bold"))

        # 配置进度条样式
        style.configure(
            "Horizontal.TProgressbar", troughcolor="#e0e0e0", background="#28a745"
        )

    def create_widgets(self):
        """创建界面组件"""
        # 主容器
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 顶部标题
        title_frame = ttk.Frame(main_frame)
        title_frame.pack(fill=tk.X, pady=(0, 10))

        title_label = ttk.Label(
            title_frame, text="达梦数据库 → MySQL8 数据迁移工具", style="Header.TLabel"
        )
        title_label.pack(side=tk.LEFT)

        # 分割窗口
        paned_window = ttk.PanedWindow(main_frame, orient=tk.HORIZONTAL)
        paned_window.pack(fill=tk.BOTH, expand=True)

        # 左侧配置面板
        left_frame = ttk.Frame(paned_window)
        paned_window.add(left_frame, weight=1)

        # 创建左侧配置组件
        self.create_connection_config(left_frame)

        # 右侧进度面板
        right_frame = ttk.Frame(paned_window)
        paned_window.add(right_frame, weight=3)

        # 创建右侧进度组件
        self.create_progress_panel(right_frame)

        # 底部操作栏
        bottom_frame = ttk.Frame(main_frame, height=50)
        bottom_frame.pack(fill=tk.X, pady=(10, 0))
        bottom_frame.pack_propagate(False)

        self.create_action_buttons(bottom_frame)

        # 状态栏
        status_bar = ttk.Label(
            self.root, text="就绪", relief=tk.SUNKEN, anchor=tk.W, font=("微软雅黑", 9)
        )
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        self.status_bar = status_bar

    def create_connection_config(self, parent):
        """创建连接配置区域"""
        # 达梦数据库配置
        dm_frame = ttk.LabelFrame(parent, text="达梦数据库配置", padding="10")
        dm_frame.pack(fill=tk.X, pady=(0, 10))

        dm_grid = ttk.Frame(dm_frame)
        dm_grid.pack(fill=tk.X)

        ttk.Label(dm_grid, text="主机:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.dm_host = ttk.Entry(dm_grid, width=25)
        self.dm_host.grid(row=0, column=1, padx=(10, 0), pady=2)
        self.dm_host.insert(0, self.config_manager.dm_config.host)

        ttk.Label(dm_grid, text="端口:").grid(
            row=0, column=2, sticky=tk.W, padx=(15, 0), pady=2
        )
        self.dm_port = ttk.Entry(dm_grid, width=10)
        self.dm_port.grid(row=0, column=3, padx=(10, 0), pady=2)
        self.dm_port.insert(0, str(self.config_manager.dm_config.port))

        ttk.Label(dm_grid, text="用户名:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.dm_user = ttk.Entry(dm_grid, width=25)
        self.dm_user.grid(row=1, column=1, padx=(10, 0), pady=2)
        self.dm_user.insert(0, self.config_manager.dm_config.username)

        ttk.Label(dm_grid, text="密码:").grid(
            row=1, column=2, sticky=tk.W, padx=(15, 0), pady=2
        )
        self.dm_pass = ttk.Entry(dm_grid, width=10, show="*")
        self.dm_pass.grid(row=1, column=3, padx=(10, 0), pady=2)
        self.dm_pass.insert(0, self.config_manager.dm_config.password)

        ttk.Label(dm_grid, text="数据库:").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.dm_db = ttk.Entry(dm_grid, width=25)
        self.dm_db.grid(row=2, column=1, padx=(10, 0), pady=2)
        self.dm_db.insert(0, self.config_manager.dm_config.database)

        dm_btn_frame = ttk.Frame(dm_frame)
        dm_btn_frame.pack(fill=tk.X, pady=(10, 0))

        self.dm_connect_btn = ttk.Button(
            dm_btn_frame,
            text="连接达梦数据库",
            command=self.connect_dameng,
            style="Primary.TButton",
        )
        self.dm_connect_btn.pack(side=tk.LEFT)

        self.dm_status = ttk.Label(dm_btn_frame, text="未连接", style="Status.TLabel")
        self.dm_status.pack(side=tk.LEFT, padx=(10, 0))

        # MySQL数据库配置
        mysql_frame = ttk.LabelFrame(parent, text="MySQL数据库配置", padding="10")
        mysql_frame.pack(fill=tk.X, pady=(0, 10))

        mysql_grid = ttk.Frame(mysql_frame)
        mysql_grid.pack(fill=tk.X)

        ttk.Label(mysql_grid, text="主机:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.mysql_host = ttk.Entry(mysql_grid, width=25)
        self.mysql_host.grid(row=0, column=1, padx=(10, 0), pady=2)
        self.mysql_host.insert(0, self.config_manager.mysql_config.host)

        ttk.Label(mysql_grid, text="端口:").grid(
            row=0, column=2, sticky=tk.W, padx=(15, 0), pady=2
        )
        self.mysql_port = ttk.Entry(mysql_grid, width=10)
        self.mysql_port.grid(row=0, column=3, padx=(10, 0), pady=2)
        self.mysql_port.insert(0, str(self.config_manager.mysql_config.port))

        ttk.Label(mysql_grid, text="用户名:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.mysql_user = ttk.Entry(mysql_grid, width=25)
        self.mysql_user.grid(row=1, column=1, padx=(10, 0), pady=2)
        self.mysql_user.insert(0, self.config_manager.mysql_config.username)

        ttk.Label(mysql_grid, text="密码:").grid(
            row=1, column=2, sticky=tk.W, padx=(15, 0), pady=2
        )
        self.mysql_pass = ttk.Entry(mysql_grid, width=10, show="*")
        self.mysql_pass.grid(row=1, column=3, padx=(10, 0), pady=2)
        self.mysql_pass.insert(0, self.config_manager.mysql_config.password)

        ttk.Label(mysql_grid, text="数据库:").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.mysql_db = ttk.Entry(mysql_grid, width=25)
        self.mysql_db.grid(row=2, column=1, padx=(10, 0), pady=2)
        self.mysql_db.insert(0, self.config_manager.mysql_config.database)

        mysql_btn_frame = ttk.Frame(mysql_frame)
        mysql_btn_frame.pack(fill=tk.X, pady=(10, 0))

        self.mysql_connect_btn = ttk.Button(
            mysql_btn_frame,
            text="连接MySQL数据库",
            command=self.connect_mysql,
            style="Primary.TButton",
        )
        self.mysql_connect_btn.pack(side=tk.LEFT)

        self.mysql_status = ttk.Label(
            mysql_btn_frame, text="未连接", style="Status.TLabel"
        )
        self.mysql_status.pack(side=tk.LEFT, padx=(10, 0))

        # 表选择区域
        table_frame = ttk.LabelFrame(parent, text="选择要迁移的表", padding="10")
        table_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        # 工具栏
        toolbar = ttk.Frame(table_frame)
        toolbar.pack(fill=tk.X)

        ttk.Button(toolbar, text="全选", command=self.select_all_tables).pack(
            side=tk.LEFT, padx=(0, 5)
        )
        ttk.Button(toolbar, text="取消全选", command=self.deselect_all_tables).pack(
            side=tk.LEFT, padx=(0, 5)
        )
        ttk.Button(toolbar, text="刷新表列表", command=self.refresh_tables).pack(
            side=tk.LEFT
        )

        # 表列表
        columns = ("select", "name", "rows", "size")
        self.table_tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="extended",
            height=10,
        )

        self.table_tree.heading("select", text="选择")
        self.table_tree.heading("name", text="表名")
        self.table_tree.heading("rows", text="记录数")
        self.table_tree.heading("size", text="预估大小")

        self.table_tree.column("select", width=50, anchor="center")
        self.table_tree.column("name", width=200)
        self.table_tree.column("rows", width=100, anchor="center")
        self.table_tree.column("size", width=100, anchor="center")

        # 滚动条
        table_scrollbar = ttk.Scrollbar(
            table_frame, orient=tk.VERTICAL, command=self.table_tree.yview
        )
        self.table_tree.configure(yscrollcommand=table_scrollbar.set)

        self.table_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        table_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 绑定双击事件切换选择状态
        self.table_tree.bind("<Double-1>", self.toggle_table_selection)

    def create_progress_panel(self, parent):
        """创建进度面板"""
        # 迁移选项
        option_frame = ttk.LabelFrame(parent, text="迁移选项", padding="10")
        option_frame.pack(fill=tk.X, pady=(0, 10))

        self.create_new_var = tk.BooleanVar(value=True)
        self.clear_data_var = tk.BooleanVar(value=False)

        ttk.Checkbutton(
            option_frame,
            text="创建新表(如果表已存在则跳过)",
            variable=self.create_new_var,
        ).pack(anchor=tk.W)

        ttk.Checkbutton(
            option_frame,
            text="清空现有数据(仅保留表结构)",
            variable=self.clear_data_var,
        ).pack(anchor=tk.W)

        # 进度信息
        progress_frame = ttk.LabelFrame(parent, text="迁移进度", padding="10")
        progress_frame.pack(fill=tk.BOTH, expand=True)

        # 进度条
        progress_bar_frame = ttk.Frame(progress_frame)
        progress_bar_frame.pack(fill=tk.X, pady=(0, 10))

        self.progress_bar = ttk.Progressbar(
            progress_bar_frame, mode="determinate", style="Horizontal.TProgressbar"
        )
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.progress_label = ttk.Label(progress_bar_frame, text="0%")
        self.progress_label.pack(side=tk.LEFT, padx=(10, 0))

        # 详细信息
        info_frame = ttk.Frame(progress_frame)
        info_frame.pack(fill=tk.X)

        info_grid = ttk.Frame(info_frame)
        info_grid.pack(fill=tk.X)

        ttk.Label(info_grid, text="当前表:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.current_table_label = ttk.Label(info_grid, text="-", foreground="#007bff")
        self.current_table_label.grid(
            row=0, column=1, sticky=tk.W, padx=(10, 0), pady=2
        )

        ttk.Label(info_grid, text="已迁移:").grid(
            row=0, column=2, sticky=tk.W, padx=(30, 0), pady=2
        )
        self.migrated_label = ttk.Label(info_grid, text="0 行")
        self.migrated_label.grid(row=0, column=3, sticky=tk.W, padx=(10, 0), pady=2)

        ttk.Label(info_grid, text="速度:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.speed_label = ttk.Label(info_grid, text="0 行/秒")
        self.speed_label.grid(row=1, column=1, sticky=tk.W, padx=(10, 0), pady=2)

        ttk.Label(info_grid, text="耗时:").grid(
            row=1, column=2, sticky=tk.W, padx=(30, 0), pady=2
        )
        self.time_label = ttk.Label(info_grid, text="00:00:00")
        self.time_label.grid(row=1, column=3, sticky=tk.W, padx=(10, 0), pady=2)

        ttk.Label(info_grid, text="状态:").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.status_label = ttk.Label(
            info_grid, text="空闲", font=("微软雅黑", 9, "bold")
        )
        self.status_label.grid(row=2, column=1, sticky=tk.W, padx=(10, 0), pady=2)

        ttk.Label(info_grid, text="错误:").grid(
            row=2, column=2, sticky=tk.W, padx=(30, 0), pady=2
        )
        self.error_label = ttk.Label(info_grid, text="0", style="Error.TLabel")
        self.error_label.grid(row=2, column=3, sticky=tk.W, padx=(10, 0), pady=2)

        # 日志区域
        log_frame = ttk.LabelFrame(parent, text="迁移日志", padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=10, font=("Consolas", 9), wrap=tk.WORD
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

    def create_action_buttons(self, parent):
        """创建操作按钮"""
        btn_frame = ttk.Frame(parent)
        btn_frame.pack(fill=tk.X)

        self.start_btn = ttk.Button(
            btn_frame,
            text="开始迁移",
            command=self.start_migration,
            state=tk.DISABLED,
            style="Success.TButton",
        )
        self.start_btn.pack(side=tk.RIGHT, padx=(5, 0))

        self.pause_btn = ttk.Button(
            btn_frame,
            text="暂停",
            command=self.pause_migration,
            state=tk.DISABLED,
            style="Primary.TButton",
        )
        self.pause_btn.pack(side=tk.RIGHT, padx=(5, 0))

        self.stop_btn = ttk.Button(
            btn_frame,
            text="停止",
            command=self.stop_migration,
            state=tk.DISABLED,
            style="Danger.TButton",
        )
        self.stop_btn.pack(side=tk.RIGHT, padx=(5, 0))

        ttk.Button(btn_frame, text="保存配置", command=self.save_config).pack(
            side=tk.RIGHT, padx=(5, 0)
        )

        ttk.Button(btn_frame, text="清除日志", command=self.clear_log).pack(
            side=tk.RIGHT, padx=(5, 0)
        )

    def log(self, message: str, level: str = "INFO"):
        """添加日志"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] [{level}] {message}\n"

        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)

        # 同时输出到状态栏
        self.status_bar.config(text=message)

    def clear_log(self):
        """清除日志"""
        self.log_text.delete(1.0, tk.END)
        self.log("日志已清除")

    def update_status(self, message: str):
        """更新状态栏"""
        self.status_bar.config(text=message)

    def connect_dameng(self):
        """连接达梦数据库"""
        self.dm_connect_btn.config(state=tk.DISABLED)

        # 更新配置
        self.config_manager.dm_config = DaMengConfig(
            host=self.dm_host.get(),
            port=int(self.dm_port.get()),
            username=self.dm_user.get(),
            password=self.dm_pass.get(),
            database=self.dm_db.get(),
        )

        self.log("正在连接达梦数据库...")

        # 在新线程中连接
        def connect_thread():
            success, msg = self.config_manager.test_dameng_connection()

            self.root.after(0, lambda: self.on_dameng_connected(success, msg))

        threading.Thread(target=connect_thread, daemon=True).start()

    def on_dameng_connected(self, success: bool, message: str):
        """达梦数据库连接回调"""
        self.dm_connect_btn.config(state=tk.NORMAL)

        if success:
            self.dm_status.config(text="已连接", style="Success.TLabel")
            self.log("达梦数据库连接成功", "SUCCESS")

            # 创建连接器
            self.dm_connector = DaMengConnector(self.config_manager.dm_config)
            self.dm_connector.connect()

            # 刷新表列表
            self.refresh_tables()
            self.update_button_states()
        else:
            self.dm_status.config(text="连接失败", style="Error.TLabel")
            self.log(f"达梦数据库连接失败: {message}", "ERROR")
            messagebox.showerror("连接失败", f"达梦数据库连接失败:\n{message}")

    def connect_mysql(self):
        """连接MySQL数据库"""
        self.mysql_connect_btn.config(state=tk.DISABLED)

        # 更新配置
        self.config_manager.mysql_config = MySQLConfig(
            host=self.mysql_host.get(),
            port=int(self.mysql_port.get()),
            username=self.mysql_user.get(),
            password=self.mysql_pass.get(),
            database=self.mysql_db.get(),
        )

        self.log("正在连接MySQL数据库...")

        # 在新线程中连接
        def connect_thread():
            success, msg = self.config_manager.test_mysql_connection()

            self.root.after(0, lambda: self.on_mysql_connected(success, msg))

        threading.Thread(target=connect_thread, daemon=True).start()

    def on_mysql_connected(self, success: bool, message: str):
        """MySQL数据库连接回调"""
        self.mysql_connect_btn.config(state=tk.NORMAL)

        if success:
            self.mysql_status.config(text="已连接", style="Success.TLabel")
            self.log("MySQL数据库连接成功", "SUCCESS")

            # 创建连接器
            self.mysql_connector = MySQLConnector(self.config_manager.mysql_config)
            self.mysql_connector.connect()

            # 如果指定了数据库，切换到该数据库
            if (
                self.config_manager.mysql_config.database
                and self.mysql_connector.connection
            ):
                try:
                    cursor = self.mysql_connector.connection.cursor()
                    cursor.execute(f"USE `{self.config_manager.mysql_config.database}`")
                    cursor.close()
                except:
                    pass

            self.update_button_states()
        else:
            self.mysql_status.config(text="连接失败", style="Error.TLabel")
            self.log(f"MySQL数据库连接失败: {message}", "ERROR")
            messagebox.showerror("连接失败", f"MySQL数据库连接失败:\n{message}")

    def refresh_tables(self):
        """刷新表列表"""
        if not self.dm_connector:
            return

        self.log("正在获取表列表...")

        tables = self.dm_connector.get_tables()

        # 清除现有数据
        for item in self.table_tree.get_children():
            self.table_tree.delete(item)

        self.tables_data = {}

        # 填充表数据
        for table_name in tables:
            try:
                count = self.dm_connector.get_table_count(table_name)
            except:
                # 如果获取表记录数失败，使用0作为默认值
                count = 0

            # 估算大小 (简单估算)
            size_str = self.estimate_table_size(count)

            item_id = self.table_tree.insert(
                "", tk.END, values=("☐", table_name, count, size_str)
            )
            self.tables_data[table_name] = {
                "item_id": item_id,
                "selected": False,
                "row_count": count,
            }

        self.log(f"共获取 {len(tables)} 个表")
        self.update_table_count_label()

    def estimate_table_size(self, row_count: int) -> str:
        """估算表大小"""
        if row_count == 0:
            return "0 KB"

        # 假设平均每行1KB
        size_bytes = row_count * 1024

        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes // 1024} KB"
        elif size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes // (1024 * 1024)} MB"
        else:
            return f"{size_bytes // (1024 * 1024 * 1024)} GB"

    def toggle_table_selection(self, event):
        """切换表选择状态"""
        item = self.table_tree.identify("item", event.x, event.y)
        if not item:
            return

        # 获取表名
        values = self.table_tree.item(item, "values")
        table_name = values[1]

        # 切换选择状态
        if table_name in self.tables_data:
            self.tables_data[table_name]["selected"] = not self.tables_data[table_name][
                "selected"
            ]

            # 更新显示
            new_check = "☑" if self.tables_data[table_name]["selected"] else "☐"
            new_values = list(values)
            new_values[0] = new_check
            self.table_tree.item(item, values=tuple(new_values))

            self.update_table_count_label()
            self.update_button_states()

    def select_all_tables(self):
        """全选所有表"""
        # 先更新内部数据状态
        for table_name, data in self.tables_data.items():
            data["selected"] = True

        # 然后批量更新UI显示
        for table_name, data in self.tables_data.items():
            item_id = data["item_id"]
            values = self.table_tree.item(item_id, "values")
            new_values = list(values)
            new_values[0] = "☑"
            self.table_tree.item(item_id, values=tuple(new_values))

        self.update_table_count_label()
        self.update_button_states()

    def deselect_all_tables(self):
        """取消全选"""
        # 先更新内部数据状态
        for table_name, data in self.tables_data.items():
            data["selected"] = False

        # 然后批量更新UI显示
        for table_name, data in self.tables_data.items():
            item_id = data["item_id"]
            values = self.table_tree.item(item_id, "values")
            new_values = list(values)
            new_values[0] = "☐"
            self.table_tree.item(item_id, values=tuple(new_values))

        self.update_table_count_label()
        self.update_button_states()

    def update_button_states(self):
        """更新按钮状态"""
        has_dm_connection = self.dm_connector is not None
        has_mysql_connection = self.mysql_connector is not None
        has_selection = any(data["selected"] for data in self.tables_data.values())
        is_running = (
            self.migration_worker is None or not self.migration_worker.is_running()
        )

        # 开始按钮：两个数据库都连接了，且有选中的表，且没有在运行
        can_start = (
            has_dm_connection and has_mysql_connection and has_selection and is_running
        )
        self.start_btn.config(state=tk.NORMAL if can_start else tk.DISABLED)

        # 暂停/停止按钮：只有运行时可用
        if self.migration_worker and self.migration_worker.is_running():
            self.pause_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.NORMAL)
        else:
            self.pause_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.DISABLED)

    def update_table_count_label(self):
        """更新已选表数量标签"""
        selected_count = sum(
            1 for data in self.tables_data.values() if data["selected"]
        )
        total_count = len(self.tables_data)
        self.log(f"已选择 {selected_count}/{total_count} 个表")

    def start_migration(self):
        """开始迁移"""
        selected_tables = [
            name for name, data in self.tables_data.items() if data["selected"]
        ]

        if not selected_tables:
            messagebox.showwarning("警告", "请先选择要迁移的表")
            return

        # 检查连接
        if not self.dm_connector or not self.mysql_connector:
            messagebox.showerror("错误", "数据库连接未建立")
            return

        # 禁用开始按钮
        self.start_btn.config(state=tk.DISABLED)

        # 更新配置
        self.config_manager.mysql_config.database = self.mysql_db.get()

        # 创建迁移工作器
        self.migration_worker = MigrationWorker(
            self.dm_connector, self.mysql_connector, self.on_progress_update
        )

        # 开始迁移
        self.migration_worker.start(
            selected_tables,
            create_new_table=self.create_new_var.get(),
            clear_existing_data=self.clear_data_var.get(),
        )

        self.log(f"开始迁移 {len(selected_tables)} 个表...", "INFO")
        self.update_button_states()

        # 启动进度更新定时器
        self.update_progress_timer()

    def pause_migration(self):
        """暂停迁移"""
        if self.migration_worker:
            if self.progress.status == MigrationStatus.PAUSED:
                self.migration_worker.resume()
                self.log("继续迁移")
            else:
                self.migration_worker.pause()
                self.log("暂停迁移")

    def stop_migration(self):
        """停止迁移"""
        if self.migration_worker:
            if messagebox.askyesno("确认", "确定要停止迁移吗？"):
                self.migration_worker.stop()
                self.log("迁移已停止")
                self.update_button_states()

    def on_progress_update(self, progress: MigrationProgress):
        """进度更新回调"""
        self.progress = progress
        self.root.after(0, self.update_progress_display)

    def update_progress_display(self):
        """更新进度显示"""
        progress = self.progress

        # 更新进度条
        if progress.total_rows > 0:
            pct = (progress.current_row / progress.total_rows) * 100
            self.progress_bar["value"] = pct
            self.progress_label.config(text=f"{pct:.1f}%")

        # 更新信息
        self.current_table_label.config(text=progress.current_table or "-")
        self.migrated_label.config(text=f"{progress.success_count} 行")
        self.speed_label.config(text=f"{progress.speed:.1f} 行/秒")

        # 格式化时间
        hours = int(progress.elapsed_time // 3600)
        minutes = int((progress.elapsed_time % 3600) // 60)
        seconds = int(progress.elapsed_time % 60)
        self.time_label.config(text=f"{hours:02d}:{minutes:02d}:{seconds:02d}")

        # 更新状态颜色
        status_colors = {
            MigrationStatus.IDLE: "#666",
            MigrationStatus.CONNECTING: "#007bff",
            MigrationStatus.ANALYZING: "#007bff",
            MigrationStatus.MIGRATING: "#28a745",
            MigrationStatus.PAUSED: "#ffc107",
            MigrationStatus.COMPLETED: "#28a745",
            MigrationStatus.FAILED: "#dc3545",
            MigrationStatus.CANCELLED: "#dc3545",
        }
        self.status_label.config(
            text=progress.status.value,
            foreground=status_colors.get(progress.status, "#666"),
        )

        self.error_label.config(text=str(progress.error_count))

        # 如果完成了，更新按钮状态
        if progress.status in [
            MigrationStatus.COMPLETED,
            MigrationStatus.FAILED,
            MigrationStatus.CANCELLED,
        ]:
            self.update_button_states()

            if progress.status == MigrationStatus.COMPLETED:
                self.log("迁移完成！", "SUCCESS")
                messagebox.showinfo(
                    "完成",
                    f"迁移完成！\n成功: {progress.success_count} 行\n失败: {progress.error_count} 行",
                )
            elif progress.status == MigrationStatus.FAILED:
                self.log(f"迁移失败: {progress.error_message}", "ERROR")
                messagebox.showerror("失败", f"迁移失败:\n{progress.error_message}")

    def update_progress_timer(self):
        """定时更新进度"""
        if self.migration_worker and self.migration_worker.is_running():
            self.migration_worker.get_progress()
            self.root.after(500, self.update_progress_timer)

    def save_config(self):
        """保存配置"""
        # 更新配置对象
        self.config_manager.dm_config = DaMengConfig(
            host=self.dm_host.get(),
            port=int(self.dm_port.get()),
            username=self.dm_user.get(),
            password=self.dm_pass.get(),
            database=self.dm_db.get(),
        )

        self.config_manager.mysql_config = MySQLConfig(
            host=self.mysql_host.get(),
            port=int(self.mysql_port.get()),
            username=self.mysql_user.get(),
            password=self.mysql_pass.get(),
            database=self.mysql_db.get(),
        )

        if self.config_manager.save():
            self.log("配置已保存", "SUCCESS")
            messagebox.showinfo("成功", "配置已保存到 config.json")
        else:
            self.log("配置保存失败", "ERROR")
            messagebox.showerror("失败", "配置保存失败")

    def on_close(self):
        """窗口关闭事件"""
        # 停止迁移
        if self.migration_worker and self.migration_worker.is_running():
            if not messagebox.askyesno("确认", "迁移正在运行，确定要退出吗？"):
                return
            self.migration_worker.stop()

        # 关闭连接
        if self.dm_connector:
            self.dm_connector.disconnect()
        if self.mysql_connector:
            self.mysql_connector.disconnect()

        self.root.destroy()


def main():
    """主函数"""
    root = tk.Tk()

    # 设置DPI感知（Windows）
    try:
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except:
        pass

    app = DatabaseMigrationGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
