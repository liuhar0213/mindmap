"""Tkinter-based desktop mind map editor."""
from __future__ import annotations

import colorsys
import copy
import json
import os
import subprocess
import sys
import tkinter as tk
from collections import deque
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, simpledialog
from typing import Optional

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:  # pragma: no cover - fallback for running as a script
    from .model import MindMap, Node
except ImportError:  # pragma: no cover - executed when launched via ``python app.py``
    from model import MindMap, Node

NODE_RADIUS_X = 80
NODE_RADIUS_Y = 30
MAX_HISTORY = 50
AUTOSAVE_DELAY_MS = 1500

# 键盘修饰键掩码，用于检测Ctrl/Alt/Shift/Meta等组合键
MODIFIER_MASK = 0x0001 | 0x0004 | 0x0008 | 0x0080 | 0x0100 | 0x0200
NON_NAVIGATION_MASK = 0x0004 | 0x0008 | 0x0080 | 0x0100 | 0x0200


def _generate_palette() -> list[str]:
    colors: list[str] = []
    for row in range(16):
        brightness = 0.35 + (row / 15) * 0.6
        brightness = max(0.2, min(brightness, 1.0))
        for col in range(16):
            hue = col / 16
            r, g, b = colorsys.hsv_to_rgb(hue, 0.75, brightness)
            colors.append("#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255)))
    return colors


COLOR_PALETTE = _generate_palette()

# 主题配置
THEMES = {
    "default": {
        "background": "#f2f3f5",
        "node_colors": ["#ffffff", "#ffd7d7", "#ffe9d7", "#fffcd7", "#d7ffd7", "#d7f5ff", "#d7d7ff", "#ffd7ff"],
        "line_color": "#a0a0a0",
        "selected_color": "#ef476f",
        "highlight_color": "#118ab2",
        "text_color": "#000000",
    },
    "pure_color": {
        "background": "#ffffff",
        "node_colors": ["#ff6b6b", "#4ecdc4", "#45b7d1", "#f9ca24", "#6c5ce7", "#fd79a8", "#00b894", "#fdcb6e"],
        "line_color": "#95a5a6",
        "selected_color": "#e74c3c",
        "highlight_color": "#3498db",
        "text_color": "#2c3e50",
    },
    "black_white": {
        "background": "#ffffff",
        "node_colors": ["#ffffff", "#f0f0f0", "#e0e0e0", "#d0d0d0", "#c0c0c0", "#b0b0b0", "#a0a0a0", "#909090"],
        "line_color": "#606060",
        "selected_color": "#000000",
        "highlight_color": "#404040",
        "text_color": "#000000",
    },
    "red_black": {
        "background": "#1a1a1a",
        "node_colors": ["#ff0000", "#cc0000", "#990000", "#660000", "#330000", "#2a0000", "#1f0000", "#140000"],
        "line_color": "#660000",
        "selected_color": "#ff3333",
        "highlight_color": "#ff6666",
        "text_color": "#ffffff",
    },
    "hand_drawn": {
        "background": "#fef9e7",
        "node_colors": ["#ffcccc", "#ccffcc", "#ccccff", "#ffffcc", "#ffccff", "#ccffff", "#ffddaa", "#ddffaa"],
        "line_color": "#8b7355",
        "selected_color": "#d35400",
        "highlight_color": "#e67e22",
        "text_color": "#2c3e50",
    },
    "business": {
        "background": "#ecf0f1",
        "node_colors": ["#3498db", "#2ecc71", "#f39c12", "#e74c3c", "#9b59b6", "#1abc9c", "#34495e", "#16a085"],
        "line_color": "#7f8c8d",
        "selected_color": "#2980b9",
        "highlight_color": "#27ae60",
        "text_color": "#2c3e50",
    },
    "art": {
        "background": "#2c2c54",
        "node_colors": ["#ff6348", "#ff4757", "#ffa502", "#eccc68", "#7bed9f", "#70a1ff", "#a29bfe", "#fd79a8"],
        "line_color": "#747d8c",
        "selected_color": "#ff6348",
        "highlight_color": "#ffa502",
        "text_color": "#ffffff",
    },
    "academic": {
        "background": "#f5f6fa",
        "node_colors": ["#4a69bd", "#546de5", "#778ca3", "#4b6584", "#2c3a47", "#596275", "#34495e", "#2f3542"],
        "line_color": "#95afc0",
        "selected_color": "#3c40c6",
        "highlight_color": "#574b90",
        "text_color": "#2c3e50",
    },
}

DEFAULT_SHORTCUTS: dict[str, str] = {
    "save": "<Control-s>",
    "open": "<Control-o>",
    "new": "<Control-n>",
    "quit": "<Control-q>",
    "undo": "<Control-z>",
    "redo": "<Control-y>",
    "auto_layout": "<Control-l>",
    "add_child": "<Control-Down>",
    "add_sibling": "<Shift-Return>",
    "add_independent": "<Control-Shift-N>",
    "start_association": "<Control-Shift-A>",
    "rename": "<F2>",
    "delete": "<Delete>",
    "focus_search": "<Control-f>",
    "quick_add_child": "<Tab>",
    "quick_add_sibling": "<Return>",
    "copy": "<Control-c>",
    "paste": "<Control-v>",
    "center_view": "<Control-h>",
    "toggle_sidebar": "<Control-b>",
    "toggle_compact": "<Control-Shift-L>",
}


SHORTCUT_LABELS = {
    "save": "保存",
    "open": "打开",
    "new": "新建",
    "quit": "退出",
    "undo": "撤销",
    "redo": "重做",
    "auto_layout": "自动排版",
    "add_child": "添加子节点",
    "add_sibling": "添加兄弟节点",
    "add_independent": "添加独立节点",
    "rename": "重命名",
    "delete": "删除",
    "focus_search": "搜索",
    "quick_add_child": "快速添加子节点",
    "quick_add_sibling": "快速添加兄弟节点",
    "copy": "复制",
    "paste": "粘贴",
    "center_view": "跳转至中心主题",
    "toggle_sidebar": "切换侧边栏",
    "toggle_compact": "切换紧凑布局",
    "start_association": "创建关联线",
}  


GLOBAL_SHORTCUT_ACTIONS = {
    "quick_add_child",
    "quick_add_sibling",
    "add_child",
    "add_sibling",
    "add_independent",
    "start_association",
    }


class MindMapApp:
    """A desktop mind map editor built with Tkinter."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self._base_title = "MindMap"
        self.root.title(self._base_title)
        self.mind_map = MindMap()
        self.selected_node_id: int | None = None
        self.dragging_node_id: int | None = None
        self.drag_offset_x = 0
        self.drag_offset_y = 0
        self._history: list[dict] = []
        self._redo_stack: list[dict] = []
        self._pre_drag_snapshot: dict | None = None
        self._dragged = False
        self._updating_note = False
        self._drag_initial_positions: dict[int, tuple[float, float]] | None = None
        # Resize相关状态
        self._resizing_node_id: int | None = None
        self._resize_handle: str | None = None  # 'n', 's', 'e', 'w', 'ne', 'nw', 'se', 'sw'
        self._resize_initial_size: tuple[float, float] | None = None
        self._resize_initial_pos: tuple[float, float] | None = None
        self.scale = 1.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.current_file_path: Path | None = None
        self.autosave_path = Path.home() / ".mindmap_autosave.json"
        self._dirty = False
        self._autosave_after_id: str | None = None
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh(draw_selection=False))
        self.shortcuts_path = Path.home() / ".mindmap_shortcuts.json"
        self.shortcuts: dict[str, str] = DEFAULT_SHORTCUTS.copy()
        self._bound_shortcuts: dict[str, str] = {}
        self._menu_shortcut_entries: dict[str, tuple[tk.Menu, int]] = {}
        self._pending_layout_after_id: str | None = None

        # 默认设置配置
        self.defaults_path = Path.home() / ".mindmap_defaults.json"
        self.default_settings = {
            "background_type": "color",
            "background": "#f2f3f5",
            "background_image": None,
            "background_gradient": None,
            "background_pattern": None,
            "layout_type": "logic_left",
            "node_style": copy.deepcopy(self.mind_map.default_node_style),
        }
        self._sidebar_shortcut_labels: dict[str, tk.Button] = {}
        self._shortcut_window: tk.Toplevel | None = None
        self._shortcut_instruction: tk.StringVar | None = None
        self._capturing_action: str | None = None
        self._shortcut_vars: dict[str, tk.StringVar] = {}
        self._clipboard_data: dict | None = None
        self._depth_limit: int | None = None
        self._visible_node_ids: set[int] = set()
        self._label_editor_entry: tk.Entry | None = None
        self._label_editor_window: int | None = None
        self._label_editor_var: tk.StringVar | None = None
        self._editing_node_id: int | None = None
        self._sidebar_visible = True
        self._panning = False
        self._compact_mode: bool = False  # 紧凑布局模式
        self._pan_start_x = 0
        self._pan_start_y = 0
        self._bg_image: Optional[ImageTk.PhotoImage] = None  # 背景图片引用（防止垃圾回收）
        # 背景缓存相关
        self._cached_bg_size: tuple[int, int] | None = None
        self._cached_bg_config: dict | None = None
        # 框选功能
        self._selecting = False
        self._select_start_x = 0
        self._select_start_y = 0
        self._select_rect_id: int | None = None
        self._selected_nodes: set[int] = set()  # 批量选中的节点
        self._association_start_id: int | None = None
        self._context_menu_world: tuple[float, float] | None = None

        self._load_shortcuts()
        self._load_defaults()
        self._apply_saved_node_style()
        self._build_ui()
        self._ensure_root()
        self._maybe_restore_autosave()
        self._update_window_title()
        self._apply_shortcuts()

    def _build_ui(self) -> None:
        self.root.geometry("1200x750")

        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(
            label="新建",
            command=self.new_map,
            accelerator=self._format_shortcut_display("new"),
        )
        self._menu_shortcut_entries["new"] = (file_menu, file_menu.index("end"))
        file_menu.add_command(
            label="打开",
            command=self.load_from_file,
            accelerator=self._format_shortcut_display("open"),
        )
        self._menu_shortcut_entries["open"] = (file_menu, file_menu.index("end"))
        file_menu.add_command(
            label="保存",
            command=self.save_to_file,
            accelerator=self._format_shortcut_display("save"),
        )
        self._menu_shortcut_entries["save"] = (file_menu, file_menu.index("end"))
        # 导入子菜单
        import_menu = tk.Menu(file_menu, tearoff=False)
        import_menu.add_command(label="从 Markdown 导入", command=self.import_from_markdown)
        file_menu.add_cascade(label="导入", menu=import_menu)

        # 导出子菜单
        export_menu = tk.Menu(file_menu, tearoff=False)
        export_menu.add_command(label="导出为 Markdown", command=self.export_markdown)
        export_menu.add_command(label="导出为文本", command=self.export_text)
        export_menu.add_command(label="导出为 JSON", command=self.export_json_copy)
        export_menu.add_separator()
        export_menu.add_command(label="导出为 FreeMind (.mm)", command=self.export_freemind)
        export_menu.add_command(label="导出为 OPML", command=self.export_opml)
        export_menu.add_command(label="导出为 XMind (.xmind)", command=self.export_xmind)
        export_menu.add_command(label="导出为 MindManager (.mmap)", command=self.export_mmap)
        file_menu.add_cascade(label="导出", menu=export_menu)
        file_menu.add_separator()
        file_menu.add_command(
            label="退出",
            command=self.root.quit,
            accelerator=self._format_shortcut_display("quit"),
        )
        self._menu_shortcut_entries["quit"] = (file_menu, file_menu.index("end"))
        menubar.add_cascade(label="文件", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=False)
        edit_menu.add_command(
            label="撤销",
            command=self.undo,
            accelerator=self._format_shortcut_display("undo"),
        )
        self._menu_shortcut_entries["undo"] = (edit_menu, edit_menu.index("end"))
        edit_menu.add_command(
            label="重做",
            command=self.redo,
            accelerator=self._format_shortcut_display("redo"),
        )
        self._menu_shortcut_entries["redo"] = (edit_menu, edit_menu.index("end"))
        edit_menu.add_separator()
        edit_menu.add_command(
            label="添加子节点",
            command=self.add_child,
            accelerator=self._format_shortcut_display("add_child"),
        )
        self._menu_shortcut_entries["add_child"] = (edit_menu, edit_menu.index("end"))
        edit_menu.add_command(
            label="添加兄弟节点",
            command=self.add_sibling,
            accelerator=self._format_shortcut_display("add_sibling"),
        )
        self._menu_shortcut_entries["add_sibling"] = (edit_menu, edit_menu.index("end"))
        edit_menu.add_command(
            label="重命名",
            command=self.rename_selected,
            accelerator=self._format_shortcut_display("rename"),
        )
        self._menu_shortcut_entries["rename"] = (edit_menu, edit_menu.index("end"))
        edit_menu.add_command(
            label="删除",
            command=self.delete_selected,
            accelerator=self._format_shortcut_display("delete"),
        )
        self._menu_shortcut_entries["delete"] = (edit_menu, edit_menu.index("end"))
        edit_menu.add_separator()
        edit_menu.add_command(
            label="复制",
            command=self.copy_selected,
            accelerator=self._format_shortcut_display("copy"),
        )
        self._menu_shortcut_entries["copy"] = (edit_menu, edit_menu.index("end"))
        edit_menu.add_command(
            label="粘贴",
            command=self.paste_to_selected,
            accelerator=self._format_shortcut_display("paste"),
        )
        self._menu_shortcut_entries["paste"] = (edit_menu, edit_menu.index("end"))
        menubar.add_cascade(label="编辑", menu=edit_menu)

        tools_menu = tk.Menu(menubar, tearoff=False)
        tools_menu.add_command(
            label="自动排版",
            command=self.auto_layout,
            accelerator=self._format_shortcut_display("auto_layout"),
        )
        self._menu_shortcut_entries["auto_layout"] = (tools_menu, tools_menu.index("end"))
                tools_menu.add_command(
            label="添加独立节点",
            command=self.add_independent_node,
            accelerator=self._format_shortcut_display("add_independent"),
        )
        self._menu_shortcut_entries["add_independent"] = (tools_menu, tools_menu.index("end"))
        tools_menu.add_command(
            label="创建关联线",
            command=self.start_association_mode,
            accelerator=self._format_shortcut_display("start_association"),
        )
        self._menu_shortcut_entries["start_association"] = (tools_menu, tools_menu.index("end"))
        tools_menu.add_separator()
        tools_menu.add_command(
            label="跳转至中心主题",
            command=self.center_view,
            accelerator=self._format_shortcut_display("center_view"),
        )
        self._menu_shortcut_entries["center_view"] = (tools_menu, tools_menu.index("end"))
        tools_menu.add_command(
            label="切换侧边栏",
            command=self.toggle_sidebar,
            accelerator=self._format_shortcut_display("toggle_sidebar"),
        )
        self._menu_shortcut_entries["toggle_sidebar"] = (tools_menu, tools_menu.index("end"))
        tools_menu.add_command(
            label="切换紧凑布局",
            command=self.toggle_compact_layout,
            accelerator=self._format_shortcut_display("toggle_compact"),
        )
        self._menu_shortcut_entries["toggle_compact"] = (tools_menu, tools_menu.index("end"))
        tools_menu.add_separator()

        # 布局结构子菜单
        layout_menu = tk.Menu(tools_menu, tearoff=False)
        layout_menu.add_command(label="逻辑图（左右分布）", command=lambda: self.set_layout("logic_both"))
        layout_menu.add_command(label="逻辑图（右侧分布）", command=lambda: self.set_layout("logic_right"))
        layout_menu.add_command(label="逻辑图（左侧分布）", command=lambda: self.set_layout("logic_left"))
        layout_menu.add_command(label="组织结构图", command=lambda: self.set_layout("org_chart"))
        layout_menu.add_command(label="时间轴", command=lambda: self.set_layout("timeline"))
        layout_menu.add_command(label="鱼骨图", command=lambda: self.set_layout("fishbone"))
        tools_menu.add_cascade(label="布局结构", menu=layout_menu)

        # 主题子菜单
        theme_menu = tk.Menu(tools_menu, tearoff=False)
        theme_menu.add_command(label="默认主题", command=lambda: self.apply_theme("default"))
        theme_menu.add_command(label="纯色主题", command=lambda: self.apply_theme("pure_color"))
        theme_menu.add_command(label="黑白主题", command=lambda: self.apply_theme("black_white"))
        theme_menu.add_command(label="红黑主题", command=lambda: self.apply_theme("red_black"))
        theme_menu.add_command(label="手绘彩虹", command=lambda: self.apply_theme("hand_drawn"))
        theme_menu.add_command(label="商务主题", command=lambda: self.apply_theme("business"))
        theme_menu.add_command(label="艺术主题", command=lambda: self.apply_theme("art"))
        theme_menu.add_command(label="学术主题", command=lambda: self.apply_theme("academic"))
        tools_menu.add_cascade(label="主题方案", menu=theme_menu)

        tools_menu.add_separator()
        tools_menu.add_command(label="大纲模式…", command=self.show_outline_view)
        tools_menu.add_command(label="统计信息…", command=self.show_statistics)
        tools_menu.add_separator()
        tools_menu.add_command(label="展开全部节点", command=lambda: self.set_depth_limit(None))
        tools_menu.add_command(label="展开到指定层级…", command=self.prompt_depth_limit)
        tools_menu.add_separator()
        tools_menu.add_command(label="更改背景颜色…", command=self.change_background)
        tools_menu.add_command(label="设置背景图片…", command=self.change_background_image)
        tools_menu.add_command(label="设置渐变背景…", command=self.set_background_gradient)
        tools_menu.add_command(label="设置纹理背景…", command=self.set_background_pattern)
        tools_menu.add_command(label="移除背景图片", command=self.remove_background_image)
        menubar.add_cascade(label="工具", menu=tools_menu)

        settings_menu = tk.Menu(menubar, tearoff=False)
        settings_menu.add_command(label="快捷键设置…", command=self.open_shortcut_editor)
        settings_menu.add_separator()
        settings_menu.add_command(label="设置为默认背景", command=self.save_current_as_default_background)
        settings_menu.add_command(label="设置为默认布局", command=self.save_current_as_default_layout)
        menubar.add_cascade(label="设置", menu=settings_menu)

        self.root.config(menu=menubar)

        self.paned = tk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.paned.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(self.paned, bg=self.mind_map.background, highlightthickness=0)
        self.paned.add(self.canvas, stretch="always")

        sidebar_wrapper = tk.Frame(self.paned, bg="#f5f5f5", relief=tk.FLAT, borderwidth=0)
        self.paned.add(sidebar_wrapper, minsize=250, width=280)  # 调整默认宽度

        # 创建可滚动的侧边栏
        sidebar_canvas = tk.Canvas(sidebar_wrapper, bg="#f5f5f5", highlightthickness=0)
        scrollbar = tk.Scrollbar(sidebar_wrapper, orient="vertical", command=sidebar_canvas.yview)
        sidebar = tk.Frame(sidebar_canvas, bg="#f5f5f5")

        # 配置滚动
        sidebar.bind(
            "<Configure>",
            lambda e: sidebar_canvas.configure(scrollregion=sidebar_canvas.bbox("all"))
        )
        sidebar_window = sidebar_canvas.create_window((0, 0), window=sidebar, anchor="nw")
        sidebar_canvas.configure(yscrollcommand=scrollbar.set)

        # 当Canvas大小改变时，调整内部window的宽度以匹配
        def on_canvas_configure(event):
            canvas_width = event.width
            sidebar_canvas.itemconfig(sidebar_window, width=canvas_width)

        sidebar_canvas.bind("<Configure>", on_canvas_configure)

        # 绑定鼠标滚轮事件（只在侧边栏上有效）
        def on_mousewheel(event):
            sidebar_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        # 绑定到sidebar_canvas和sidebar，这样鼠标在侧边栏上才响应
        sidebar_canvas.bind("<MouseWheel>", on_mousewheel)
        sidebar.bind("<MouseWheel>", on_mousewheel)

        # 布局
        sidebar_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.sidebar = sidebar
        self.sidebar_canvas = sidebar_canvas

        tk.Label(sidebar, text="工具", font=("Helvetica", 14, "bold"), bg="#f5f5f5", fg="#2c3e50").pack(
            pady=(15, 10)
        )

        add_child_btn = tk.Button(sidebar, text=self._action_button_text("add_child"), command=self.add_child)
        add_child_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["add_child"] = add_child_btn

        add_sibling_btn = tk.Button(
            sidebar, text=self._action_button_text("add_sibling"), command=self.add_sibling
        )
        add_sibling_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["add_sibling"] = add_sibling_btn

        add_independent_btn = tk.Button(
            sidebar, text=self._action_button_text("add_independent"), command=self.add_independent_node
        )
        add_independent_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["add_independent"] = add_independent_btn

        association_btn = tk.Button(
            sidebar, text=self._action_button_text("start_association"), command=self.start_association_mode
        )
        association_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["start_association"] = association_btn

        rename_btn = tk.Button(sidebar, text=self._action_button_text("rename"), command=self.rename_selected)
        rename_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["rename"] = rename_btn

        delete_btn = tk.Button(sidebar, text=self._action_button_text("delete"), command=self.delete_selected)
        delete_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["delete"] = delete_btn

        undo_btn = tk.Button(sidebar, text=self._action_button_text("undo"), command=self.undo)
        undo_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["undo"] = undo_btn

        redo_btn = tk.Button(sidebar, text=self._action_button_text("redo"), command=self.redo)
        redo_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["redo"] = redo_btn

        auto_btn = tk.Button(sidebar, text=self._action_button_text("auto_layout"), command=self.auto_layout)
        auto_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["auto_layout"] = auto_btn

        copy_btn = tk.Button(sidebar, text=self._action_button_text("copy"), command=self.copy_selected)
        copy_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["copy"] = copy_btn

        paste_btn = tk.Button(sidebar, text=self._action_button_text("paste"), command=self.paste_to_selected)
        paste_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["paste"] = paste_btn

        tk.Label(sidebar, text="搜索", font=("Helvetica", 14, "bold"), bg="#ffffff").pack(pady=(20, 5))
        search_entry = tk.Entry(sidebar, textvariable=self.search_var)
        search_entry.pack(fill=tk.X, padx=20)
        self._search_entry = search_entry

        focus_btn = tk.Button(
            sidebar,
            text=self._action_button_text("focus_search"),
            command=self.focus_search,
        )
        focus_btn.pack(fill=tk.X, padx=20, pady=5)
        self._sidebar_shortcut_labels["focus_search"] = focus_btn

        tk.Label(sidebar, text="文件", font=("Helvetica", 16, "bold"), bg="#ffffff").pack(
            pady=(20, 10)
        )
        tk.Button(sidebar, text="保存", command=self.save_to_file).pack(fill=tk.X, padx=20, pady=5)
        tk.Button(sidebar, text="打开", command=self.load_from_file).pack(fill=tk.X, padx=20, pady=5)
        tk.Button(sidebar, text="新建", command=self.new_map).pack(fill=tk.X, padx=20, pady=5)
        tk.Button(sidebar, text="插入文件", command=self.attach_file).pack(fill=tk.X, padx=20, pady=5)

        tk.Label(sidebar, text="颜色", font=("Helvetica", 16, "bold"), bg="#ffffff").pack(
            pady=(20, 10)
        )
        color_container = tk.Frame(sidebar, bg="#ffffff")
        color_container.pack(fill=tk.BOTH, expand=False, padx=20)
        color_canvas = tk.Canvas(color_container, height=240, bg="#ffffff", highlightthickness=0)
        color_scroll = tk.Scrollbar(color_container, orient=tk.VERTICAL, command=color_canvas.yview)
        color_canvas.configure(yscrollcommand=color_scroll.set)
        color_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        color_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        color_frame = tk.Frame(color_canvas, bg="#ffffff")
        color_canvas.create_window((0, 0), window=color_frame, anchor="nw")
        color_frame.bind(
            "<Configure>",
            lambda event: color_canvas.configure(scrollregion=color_canvas.bbox("all")),
        )
        for idx, color in enumerate(COLOR_PALETTE):
            btn = tk.Button(
                color_frame,
                bg=color,
                width=2,
                height=1,
                relief=tk.RIDGE,
                command=lambda c=color: self.set_color(c),
            )
            btn.grid(row=idx // 16, column=idx % 16, padx=2, pady=2)

        tk.Button(sidebar, text="更多颜色…", command=self.choose_custom_color).pack(
            fill=tk.X, padx=20, pady=(6, 0)
        )

        # 节点样式区域
        tk.Label(sidebar, text="节点样式", font=("Helvetica", 16, "bold"), bg="#ffffff").pack(
            pady=(20, 10)
        )

        # 填充颜色
        tk.Label(sidebar, text="填充颜色:", font=("Helvetica", 10), bg="#ffffff", anchor="w").pack(
            fill=tk.X, padx=20, pady=(5, 2)
        )
        fill_color_frame = tk.Frame(sidebar, bg="#ffffff")
        fill_color_frame.pack(fill=tk.X, padx=20, pady=(0, 5))

        # 添加"无填充"和几个常用颜色
        fill_colors = ["", "#ffffff", "#f0f0f0", "#e0f2fe", "#fef3c7", "#fecaca", "#d1fae5"]
        fill_color_labels = ["无", "白", "灰", "蓝", "黄", "红", "绿"]
        for color, label in zip(fill_colors, fill_color_labels):
            btn = tk.Button(
                fill_color_frame,
                bg=color if color else "#ffffff",
                text=label if not color else "",
                width=3,
                height=1,
                relief=tk.RIDGE,
                command=lambda c=color: self.set_fill_color(c),
            )
            btn.pack(side=tk.LEFT, padx=2)

        tk.Button(sidebar, text="更多填充颜色…", command=self.choose_fill_color).pack(
            fill=tk.X, padx=20, pady=(0, 10)
        )

        # 边框样式
        tk.Label(sidebar, text="边框样式:", font=("Helvetica", 10), bg="#ffffff", anchor="w").pack(
            fill=tk.X, padx=20, pady=(5, 2)
        )
        self.border_style_var = tk.StringVar(value="solid")
        border_style_frame = tk.Frame(sidebar, bg="#ffffff")
        border_style_frame.pack(fill=tk.X, padx=20, pady=(0, 5))

        border_styles = [
            ("实线", "solid"),
            ("虚线", "dashed"),
            ("加粗", "bold"),
            ("无边框", "none"),
        ]
        for text, value in border_styles:
            rb = tk.Radiobutton(
                border_style_frame,
                text=text,
                variable=self.border_style_var,
                value=value,
                bg="#ffffff",
                command=self.update_border_style,
            )
            rb.pack(side=tk.LEFT, padx=2)

        # 边框宽度
        tk.Label(sidebar, text="边框宽度:", font=("Helvetica", 10), bg="#ffffff", anchor="w").pack(
            fill=tk.X, padx=20, pady=(10, 2)
        )
        border_width_frame = tk.Frame(sidebar, bg="#ffffff")
        border_width_frame.pack(fill=tk.X, padx=20, pady=(0, 5))
        self.border_width_var = tk.IntVar(value=2)
        border_width_scale = tk.Scale(
            border_width_frame,
            from_=1,
            to=10,
            orient=tk.HORIZONTAL,
            variable=self.border_width_var,
            command=lambda v: self.update_border_width(),
            bg="#ffffff",
        )
        border_width_scale.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.border_width_label = tk.Label(border_width_frame, text="2", bg="#ffffff", width=3)
        self.border_width_label.pack(side=tk.LEFT, padx=5)

        # 圆角半径
        tk.Label(sidebar, text="圆角半径:", font=("Helvetica", 10), bg="#ffffff", anchor="w").pack(
            fill=tk.X, padx=20, pady=(10, 2)
        )
        corner_radius_frame = tk.Frame(sidebar, bg="#ffffff")
        corner_radius_frame.pack(fill=tk.X, padx=20, pady=(0, 5))
        self.corner_radius_var = tk.IntVar(value=0)
        corner_radius_scale = tk.Scale(
            corner_radius_frame,
            from_=0,
            to=30,
            orient=tk.HORIZONTAL,
            variable=self.corner_radius_var,
            command=lambda v: self.update_corner_radius(),
            bg="#ffffff",
        )
        corner_radius_scale.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.corner_radius_label = tk.Label(corner_radius_frame, text="0", bg="#ffffff", width=3)
        self.corner_radius_label.pack(side=tk.LEFT, padx=5)

        # 节点大小 - 自动排版控制
        tk.Label(sidebar, text="节点大小:", font=("Helvetica", 10), bg="#ffffff", anchor="w").pack(
            fill=tk.X, padx=20, pady=(10, 2)
        )
        size_control_frame = tk.Frame(sidebar, bg="#ffffff")
        size_control_frame.pack(fill=tk.X, padx=20, pady=(0, 10))

        tk.Button(
            size_control_frame,
            text="🔄 重置为自动大小",
            command=self.reset_node_to_auto_size,
            bg="#e0f2fe",
            relief=tk.RAISED,
            font=("Helvetica", 9),
        ).pack(fill=tk.X, pady=2)

        self.auto_size_status = tk.Label(
            size_control_frame,
            text="✓ 自动适配文本大小",
            font=("Helvetica", 8),
            bg="#ffffff",
            fg="#059669"
        )
        self.auto_size_status.pack(fill=tk.X, pady=2)

        # 字体选择
        tk.Label(sidebar, text="字体:", font=("Helvetica", 10), bg="#ffffff", anchor="w").pack(
            fill=tk.X, padx=20, pady=(10, 2)
        )
        self.font_family_var = tk.StringVar(value="Arial")
        font_family_frame = tk.Frame(sidebar, bg="#ffffff")
        font_family_frame.pack(fill=tk.X, padx=20, pady=(0, 5))
        common_fonts = ["Arial", "Helvetica", "Times New Roman", "Courier New", "Verdana", "Georgia", "Comic Sans MS", "微软雅黑", "宋体", "黑体"]
        font_family_menu = tk.OptionMenu(font_family_frame, self.font_family_var, *common_fonts, command=lambda _: self.update_font_family())
        font_family_menu.config(bg="#ffffff")
        font_family_menu.pack(fill=tk.X, expand=True)

        # 字体颜色
        tk.Label(sidebar, text="字体颜色:", font=("Helvetica", 10), bg="#ffffff", anchor="w").pack(
            fill=tk.X, padx=20, pady=(10, 2)
        )
        font_color_frame = tk.Frame(sidebar, bg="#ffffff")
        font_color_frame.pack(fill=tk.X, padx=20, pady=(0, 5))
        tk.Button(
            font_color_frame,
            text="选择颜色",
            command=self.select_font_color,
            bg="#e0e0e0",
        ).pack(side=tk.LEFT, padx=2)
        self.font_color_preview = tk.Label(font_color_frame, text="■", font=("Helvetica", 16), bg="#ffffff", fg="#000000")
        self.font_color_preview.pack(side=tk.LEFT, padx=5)

        # 字体大小
        tk.Label(sidebar, text="字体大小:", font=("Helvetica", 10), bg="#ffffff", anchor="w").pack(
            fill=tk.X, padx=20, pady=(10, 2)
        )
        font_size_frame = tk.Frame(sidebar, bg="#ffffff")
        font_size_frame.pack(fill=tk.X, padx=20, pady=(0, 5))
        self.font_size_var = tk.IntVar(value=12)
        font_size_scale = tk.Scale(
            font_size_frame,
            from_=8,
            to=32,
            orient=tk.HORIZONTAL,
            variable=self.font_size_var,
            command=lambda v: self.update_font_size(),
            bg="#ffffff",
        )
        font_size_scale.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.font_size_label = tk.Label(font_size_frame, text="12", bg="#ffffff", width=3)
        self.font_size_label.pack(side=tk.LEFT, padx=5)

        # 字体样式
        tk.Label(sidebar, text="字体样式:", font=("Helvetica", 10), bg="#ffffff", anchor="w").pack(
            fill=tk.X, padx=20, pady=(10, 2)
        )
        font_style_frame = tk.Frame(sidebar, bg="#ffffff")
        font_style_frame.pack(fill=tk.X, padx=20, pady=(0, 10))

        self.font_bold_var = tk.BooleanVar(value=True)
        self.font_italic_var = tk.BooleanVar(value=False)
        self.font_underline_var = tk.BooleanVar(value=False)
        self.font_strikethrough_var = tk.BooleanVar(value=False)

        tk.Checkbutton(
            font_style_frame,
            text="加粗",
            variable=self.font_bold_var,
            command=self.update_font_style,
            bg="#ffffff",
        ).pack(side=tk.LEFT, padx=2)

        tk.Checkbutton(
            font_style_frame,
            text="斜体",
            variable=self.font_italic_var,
            command=self.update_font_style,
            bg="#ffffff",
        ).pack(side=tk.LEFT, padx=2)

        font_style_frame2 = tk.Frame(sidebar, bg="#ffffff")
        font_style_frame2.pack(fill=tk.X, padx=20, pady=(0, 5))

        tk.Checkbutton(
            font_style_frame2,
            text="下划线",
            variable=self.font_underline_var,
            command=self.update_font_style,
            bg="#ffffff",
        ).pack(side=tk.LEFT, padx=2)

        tk.Checkbutton(
            font_style_frame2,
            text="删除线",
            variable=self.font_strikethrough_var,
            command=self.update_font_style,
            bg="#ffffff",
        ).pack(side=tk.LEFT, padx=2)

        # 分支样式
        tk.Label(sidebar, text="分支样式:", font=("Helvetica", 10), bg="#ffffff", anchor="w").pack(
            fill=tk.X, padx=20, pady=(10, 2)
        )
        self.branch_style_var = tk.StringVar(value="curve")
        branch_style_frame = tk.Frame(sidebar, bg="#ffffff")
        branch_style_frame.pack(fill=tk.X, padx=20, pady=(0, 5))

        tk.Radiobutton(
            branch_style_frame,
            text="曲线",
            variable=self.branch_style_var,
            value="curve",
            command=self.update_branch_style,
            bg="#ffffff",
        ).pack(side=tk.LEFT, padx=5)

        tk.Radiobutton(
            branch_style_frame,
            text="直线",
            variable=self.branch_style_var,
            value="straight",
            command=self.update_branch_style,
            bg="#ffffff",
        ).pack(side=tk.LEFT, padx=5)

        tk.Radiobutton(
            branch_style_frame,
            text="折线",
            variable=self.branch_style_var,
            value="elbow",
            command=self.update_branch_style,
            bg="#ffffff",
        ).pack(side=tk.LEFT, padx=5)

        tk.Label(sidebar, text="备注", font=("Helvetica", 16, "bold"), bg="#ffffff").pack(
            pady=(20, 5)
        )
        self.note_text = tk.Text(sidebar, height=10, wrap="word", relief=tk.SUNKEN, borderwidth=1)
        self.note_text.pack(fill=tk.BOTH, expand=True, padx=20)
        self.note_text.bind("<FocusOut>", self.on_note_focus_out)

        self.attachment_var = tk.StringVar(value="附件：无")
        self.attachment_label = tk.Label(
            sidebar,
            textvariable=self.attachment_var,
            bg="#ffffff",
            justify="left",
            wraplength=240,
        )
        self.attachment_label.pack(fill=tk.X, padx=20, pady=(10, 0))
        tk.Button(sidebar, text="打开附件", command=self.open_attachment).pack(fill=tk.X, padx=20, pady=5)
        tk.Button(sidebar, text="移除附件", command=self.remove_attachment).pack(fill=tk.X, padx=20, pady=5)

        # 统计信息按钮
        tk.Button(sidebar, text="📊 统计信息", command=self.show_statistics,
                  font=("Helvetica", 11, "bold"), bg="#3498db", fg="white").pack(
            fill=tk.X, padx=20, pady=(20, 5)
        )

        tk.Label(sidebar, text="外观", font=("Helvetica", 16, "bold"), bg="#f5f5f5").pack(pady=(20, 10))
        tk.Button(sidebar, text="更改背景颜色…", command=self.change_background).pack(
            fill=tk.X, padx=20, pady=5
        )
        tk.Button(sidebar, text="设置背景图片…", command=self.change_background_image).pack(
            fill=tk.X, padx=20, pady=5
        )
        tk.Button(sidebar, text="设置渐变背景…", command=self.set_background_gradient).pack(
            fill=tk.X, padx=20, pady=5
        )
        tk.Button(sidebar, text="设置纹理背景…", command=self.set_background_pattern).pack(
            fill=tk.X, padx=20, pady=5
        )
        tk.Button(sidebar, text="移除背景图片", command=self.remove_background_image).pack(
            fill=tk.X, padx=20, pady=5
        )
        tk.Button(sidebar, text="展开到指定层级…", command=self.prompt_depth_limit).pack(
            fill=tk.X, padx=20, pady=5
        )
        tk.Button(sidebar, text="展开全部节点", command=lambda: self.set_depth_limit(None)).pack(
            fill=tk.X, padx=20, pady=5
        )

        self.context_menu = tk.Menu(self.root, tearoff=False)
        self.context_menu.add_command(label="添加子节点", command=self.add_child)
        self.context_menu.add_command(label="添加兄弟节点", command=self.add_sibling)
        self.context_menu.add_command(label="添加独立节点", command=self.add_independent_node)
        self.context_menu.add_command(label="创建关联线", command=self.start_association_mode)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="重命名", command=self.rename_selected)
        self.context_menu.add_command(label="删除", command=self.delete_selected)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="设置链接...", command=self.set_hyperlink)
        self.context_menu.add_command(label="添加标签...", command=self.add_tag)
        self.context_menu.add_command(label="添加图标...", command=self.add_icon)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="复制", command=self.copy_selected)
        self.context_menu.add_command(label="粘贴", command=self.paste_to_selected)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="插入文件", command=self.attach_file)
        self.context_menu.add_command(label="打开附件", command=self.open_attachment)
        self.context_menu.add_command(label="移除附件", command=self.remove_attachment)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="自动排版", command=self.auto_layout)

        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_canvas_release)
        self.canvas.bind("<Double-1>", self.on_canvas_double_click)
        self.canvas.bind("<Button-3>", self.show_context_menu)
        self.canvas.bind("<Motion>", self.on_canvas_motion)  # 鼠标移动时改变光标

        # Ctrl+滚轮：缩放
        self.canvas.bind("<Control-MouseWheel>", self.on_zoom)
        self.canvas.bind("<Control-Button-4>", lambda event: self.on_zoom(event, delta=120))
        self.canvas.bind("<Control-Button-5>", lambda event: self.on_zoom(event, delta=-120))

        # 滚轮：垂直滚动画布
        self.canvas.bind("<MouseWheel>", self.on_scroll_vertical)
        self.canvas.bind("<Button-4>", lambda event: self.on_scroll_vertical(event, delta=120))
        self.canvas.bind("<Button-5>", lambda event: self.on_scroll_vertical(event, delta=-120))

        # Shift+滚轮：水平滚动画布
        self.canvas.bind("<Shift-MouseWheel>", self.on_scroll_horizontal)
        self.canvas.bind("<Shift-Button-4>", lambda event: self.on_scroll_horizontal(event, delta=120))
        self.canvas.bind("<Shift-Button-5>", lambda event: self.on_scroll_horizontal(event, delta=-120))

        # 空格键平移画布
        self.root.bind("<space>", self.on_space_press)
        self.root.bind("<KeyRelease-space>", self.on_space_release)

        # 中键拖拽平移
        self.canvas.bind("<Button-2>", self.on_pan_start)
        self.canvas.bind("<B2-Motion>", self.on_pan_drag)
        self.canvas.bind("<ButtonRelease-2>", self.on_pan_end)

        # 初始聚焦画布，确保方向键和快捷键立即可用
        self.canvas.focus_set()

        # 延迟设置工具栏初始宽度（需要在窗口显示后）
        self.root.after(100, self._set_initial_sidebar_width)

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _set_initial_sidebar_width(self) -> None:
        """设置侧边栏初始宽度"""
        try:
            # 获取窗口总宽度
            total_width = self.root.winfo_width()
            # 设置分隔符位置，使侧边栏宽度为280像素
            sidebar_width = 280
            sash_position = total_width - sidebar_width
            self.paned.sashpos(0, sash_position)
        except:
            pass  # 如果设置失败，使用默认值

    def _format_sequence_for_display(self, sequence: str | None) -> str:
        if not sequence:
            return ""
        cleaned = sequence.strip("<>")
        if not cleaned:
            return ""
        parts = cleaned.split("-")
        display_parts: list[str] = []
        for part in parts:
            lower = part.lower()
            if lower in {"control", "ctrl"}:
                display_parts.append("Ctrl")
            elif lower == "shift":
                display_parts.append("Shift")
            elif lower in {"alt", "option"}:
                display_parts.append("Alt")
            elif lower == "return":
                display_parts.append("Enter")
            elif lower == "space":
                display_parts.append("Space")
            elif len(part) == 1:
                display_parts.append(part.upper())
            else:
                display_parts.append(part.capitalize())
        return "+".join(display_parts)

    def _format_shortcut_display(self, action: str) -> str:
        return self._format_sequence_for_display(self.shortcuts.get(action))

    def _action_button_text(self, action: str) -> str:
        base = SHORTCUT_LABELS.get(action, action)
        shortcut = self._format_shortcut_display(action)
        return f"{base} ({shortcut})" if shortcut else base

    def _update_shortcut_labels(self) -> None:
        for action, (menu, index) in self._menu_shortcut_entries.items():
            menu.entryconfig(index, accelerator=self._format_shortcut_display(action))
        for action, button in self._sidebar_shortcut_labels.items():
            button.configure(text=self._action_button_text(action))

    def _load_shortcuts(self) -> None:
        if not self.shortcuts_path.exists():
            return
        try:
            data = json.loads(self.shortcuts_path.read_text(encoding="utf-8"))
        except Exception:
            return
        for action, sequence in data.items():
            if action in self.shortcuts and isinstance(sequence, str):
                self.shortcuts[action] = sequence

        # 确保add_child使用新的Ctrl+Down快捷键（迁移旧配置）
        if self.shortcuts.get("add_child") == "<Control-Return>":
            self.shortcuts["add_child"] = "<Control-Down>"
            self._save_shortcuts()

    def _save_shortcuts(self) -> None:
        try:
            self.shortcuts_path.write_text(
                json.dumps(self.shortcuts, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception:
            pass

    def _load_defaults(self) -> None:
        """加载默认设置"""
        if not self.defaults_path.exists():
            return
        try:
            data = json.loads(self.defaults_path.read_text(encoding="utf-8"))
            for key, value in data.items():
                if key == "node_style" and isinstance(value, dict):
                    merged = self.default_settings["node_style"].copy()
                    merged.update(value)
                    self.default_settings["node_style"] = merged
                elif key in self.default_settings:
                    self.default_settings[key] = value
        except Exception:
            pass

    def _apply_saved_node_style(self) -> None:
        style = self.default_settings.get("node_style")
        if not isinstance(style, dict):
            return
        merged = self.mind_map.default_node_style.copy()
        merged.update(style)
        self.mind_map.default_node_style = merged

    def _save_defaults(self) -> None:
        """保存默认设置"""
        try:
            self.defaults_path.write_text(
                json.dumps(self.default_settings, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception:
            pass

    def _invoke_quit(self, _event: tk.Event | None = None) -> None:
        self.root.quit()

    def _get_shortcut_handler(self, action: str):
        handlers: dict[str, callable] = {
            "save": self.save_to_file,
            "open": self.load_from_file,
            "new": self.new_map,
            "quit": self._invoke_quit,
            "undo": self.undo,
            "redo": self.redo,
            "auto_layout": self.auto_layout,
            "add_child": self.add_child,
            "add_sibling": self.add_sibling,
            "add_independent": self.add_independent_node,
            "rename": self.rename_selected,
            "delete": self.delete_selected,
            "focus_search": self.focus_search,
            "quick_add_child": self.quick_add_child,
            "quick_add_sibling": self.quick_add_sibling,
            "copy": self.copy_selected,
            "paste": self.paste_to_selected,
            "center_view": self.center_view,
            "toggle_sidebar": self.toggle_sidebar,
            "toggle_compact": self.toggle_compact_layout,
            "start_association": self.start_association_mode,
        }
        return handlers.get(action)

    def _apply_shortcuts(self) -> None:
        for action, sequence in list(self._bound_shortcuts.items()):
            if not sequence:
                continue
            if action in GLOBAL_SHORTCUT_ACTIONS:
                self.root.unbind_all(sequence)
            else:
                self.root.unbind(sequence)
        self._bound_shortcuts.clear()

        for action, sequence in self.shortcuts.items():
            if not sequence:
                continue
            handler = self._get_shortcut_handler(action)
            if handler is None:
                continue
            if action in GLOBAL_SHORTCUT_ACTIONS:
                self.root.bind_all(sequence, handler, add="+")
            else:
                self.root.bind(sequence, handler, add="+")
            self._bound_shortcuts[action] = sequence

        self._update_shortcut_labels()
        self._save_shortcuts()

        # 确保Tab/Enter快捷键全局生效，同时保留其他组合键
        self.root.bind_all("<KeyPress-Tab>", self.quick_add_child, add="+")
        self.root.bind_all("<KeyPress-Return>", self.quick_add_sibling, add="+")
        self.root.bind_all("<KeyPress-KP_Enter>", self.quick_add_sibling, add="+")

        # 绑定方向键导航（在所有快捷键之后，使用bind_all保证画布有焦点时也能响应）
        self.root.bind_all("<KeyPress-Left>", self.navigate_left, add="+")
        self.root.bind_all("<KeyPress-Right>", self.navigate_right, add="+")
        self.root.bind_all("<KeyPress-Up>", self.navigate_up, add="+")
        self.root.bind_all("<KeyPress-Down>", self.navigate_down, add="+")
        self.root.bind_all("<KeyPress-Escape>", self._on_global_escape, add="+")

    def open_shortcut_editor(self) -> None:
        if self._shortcut_window is not None and self._shortcut_window.winfo_exists():
            self._shortcut_window.lift()
            self._shortcut_window.focus_force()
            return
        window = tk.Toplevel(self.root)
        window.title("快捷键设置")
        window.geometry("420x500")
        window.transient(self.root)
        window.grab_set()
        self._shortcut_window = window
        self._shortcut_instruction = tk.StringVar(
            value="点击“修改”后，按下新的快捷键。按 Esc 取消。"
        )
        instruction = tk.Label(window, textvariable=self._shortcut_instruction, anchor="w")
        instruction.pack(fill=tk.X, padx=12, pady=(12, 0))

        container = tk.Frame(window)
        container.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

        self._shortcut_vars.clear()
        for action, label in SHORTCUT_LABELS.items():
            if action not in self.shortcuts:
                continue
            row = tk.Frame(container)
            row.pack(fill=tk.X, pady=3)
            tk.Label(row, text=label, width=16, anchor="w").pack(side=tk.LEFT)
            var = tk.StringVar(value=self._format_shortcut_display(action))
            entry = tk.Entry(row, textvariable=var, state="readonly", justify="center", width=18)
            entry.pack(side=tk.LEFT, padx=6)
            self._shortcut_vars[action] = var
            tk.Button(row, text="修改", command=lambda a=action: self._start_capture_shortcut(a)).pack(
                side=tk.LEFT, padx=4
            )
            tk.Button(row, text="清除", command=lambda a=action: self._clear_shortcut(a)).pack(side=tk.LEFT)

        tk.Button(window, text="恢复默认", command=self._reset_shortcuts).pack(pady=(0, 12))
        window.protocol("WM_DELETE_WINDOW", self._on_shortcut_editor_close)
        window.bind("<Destroy>", self._shortcut_editor_closed)

    def _on_shortcut_editor_close(self) -> None:
        if self._shortcut_window is not None:
            self._shortcut_window.destroy()

    def _start_capture_shortcut(self, action: str) -> None:
        if self._shortcut_window is None or not self._shortcut_window.winfo_exists():
            return
        self._capturing_action = action
        if self._shortcut_instruction is not None:
            self._shortcut_instruction.set(
                f"为“{SHORTCUT_LABELS.get(action, action)}”按下新的快捷键，Esc 取消。"
            )
        self._shortcut_window.bind("<Key>", self._on_shortcut_key)
        self._shortcut_window.focus_force()

    def _on_shortcut_key(self, event: tk.Event) -> str:
        if self._capturing_action is None:
            return "break"
        if event.keysym == "Escape":
            self._capturing_action = None
            if self._shortcut_instruction is not None:
                self._shortcut_instruction.set("已取消快捷键修改。")
            if self._shortcut_window is not None:
                self._shortcut_window.unbind("<Key>")
            return "break"
        sequence = self._event_to_sequence(event)
        if sequence is None:
            return "break"
        action = self._capturing_action
        self.shortcuts[action] = sequence
        if action in self._shortcut_vars:
            self._shortcut_vars[action].set(self._format_sequence_for_display(sequence))
        self._capturing_action = None
        if self._shortcut_instruction is not None:
            self._shortcut_instruction.set("快捷键已更新。")
        if self._shortcut_window is not None:
            self._shortcut_window.unbind("<Key>")
        self._apply_shortcuts()
        return "break"

    def _event_to_sequence(self, event: tk.Event) -> str | None:
        key = event.keysym
        if key in {"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R"}:
            return None
        modifiers: list[str] = []
        if event.state & 0x0004:
            modifiers.append("Control")
        if event.state & 0x0001:
            modifiers.append("Shift")
        if event.state & 0x0008:
            modifiers.append("Alt")
        key_name = key
        if len(key_name) == 1:
            key_name = key_name.lower()
        return "<" + "-".join(modifiers + [key_name]) + ">"

    def _clear_shortcut(self, action: str) -> None:
        if action in self.shortcuts:
            self.shortcuts[action] = ""
        if action in self._shortcut_vars:
            self._shortcut_vars[action].set("")
        self._apply_shortcuts()

    def _reset_shortcuts(self) -> None:
        self.shortcuts = DEFAULT_SHORTCUTS.copy()
        for action, var in self._shortcut_vars.items():
            var.set(self._format_shortcut_display(action))
        self._apply_shortcuts()

    def _shortcut_editor_closed(self, event: tk.Event | None = None) -> None:
        if self._shortcut_window is None:
            return
        if event is not None and event.widget is not self._shortcut_window:
            return
        self._shortcut_window.unbind("<Key>")
        self._shortcut_window = None
        self._capturing_action = None
        self._shortcut_instruction = None
        self._shortcut_vars.clear()

    def _ensure_root(self) -> None:
        if self.mind_map.root_id is None:
            node = self.mind_map.create_root()
            self.selected_node_id = node.id
            self._history.clear()
            self._redo_stack.clear()
            self._history.append(copy.deepcopy(self.mind_map.to_dict()))
            self._depth_limit = None
            self.refresh()
            self.start_inline_edit(node.id, select_all=True)
        else:
            self._depth_limit = None
            self.refresh()

    def _maybe_restore_autosave(self) -> None:
        if not self.autosave_path.exists():
            return
        try:
            if messagebox.askyesno("恢复", "检测到自动保存文件，是否恢复上次编辑内容？"):
                data = json.loads(self.autosave_path.read_text(encoding="utf-8"))
                self._cancel_association_mode(refresh=False)
                self.mind_map = MindMap.from_dict(data)
                self.selected_node_id = self.mind_map.root_id
                self._history = [copy.deepcopy(self.mind_map.to_dict())]
                self._redo_stack.clear()
                self._dirty = False
                self.current_file_path = None
                self.refresh()
        except Exception as exc:  # pragma: no cover - Tkinter message box
            messagebox.showwarning("警告", f"自动保存文件损坏：{exc}")

    def _update_window_title(self) -> None:
        parts = [self._base_title]
        if self.current_file_path:
            parts.append(f"- {self.current_file_path.name}")
        if self._dirty:
            parts.append("*")
        self.root.title(" ".join(parts))

    def _mark_dirty(self) -> None:
        self._dirty = True
        self._update_window_title()
        self._schedule_autosave()

    def _update_default_style(self, **changes) -> None:
        if not changes:
            return
        self.mind_map.default_node_style.update(changes)
        self.default_settings["node_style"] = copy.deepcopy(self.mind_map.default_node_style)
        self._save_defaults()

    def _request_layout_after_style_change(self) -> None:
        if self._pending_layout_after_id is not None:
            self.root.after_cancel(self._pending_layout_after_id)
        self._pending_layout_after_id = self.root.after(
            120,
            self._run_pending_layout,
        )

    def _run_pending_layout(self) -> None:
        self._pending_layout_after_id = None
        self.auto_layout(save_state=False, preserve_view=True, ensure_visible=self.selected_node_id)
    
    def _schedule_autosave(self) -> None:
        if self._autosave_after_id is not None:
            self.root.after_cancel(self._autosave_after_id)
        self._autosave_after_id = self.root.after(AUTOSAVE_DELAY_MS, self._perform_autosave)

    def _cancel_autosave(self) -> None:
        if self._autosave_after_id is not None:
            self.root.after_cancel(self._autosave_after_id)
            self._autosave_after_id = None

    def _perform_autosave(self) -> None:
        self._autosave_after_id = None
        if not self._dirty:
            return
        data = self.mind_map.to_dict()
        target = self.current_file_path or self.autosave_path
        try:
            Path(target).write_text(json.dumps(data, indent=2), encoding="utf-8")
            self._dirty = False
            self._update_window_title()
        except Exception as exc:  # pragma: no cover - Tkinter message box
            messagebox.showwarning("警告", f"自动保存失败：{exc}")

    def on_close(self) -> None:
        """关闭应用，如有未保存更改则提示"""
        if self._dirty:  # 有未保存的更改
            response = messagebox.askyesnocancel(
                "保存更改",
                "文件已修改，是否保存？",
                icon="question"
            )
            if response is None:  # 取消
                return  # 不关闭
            elif response:  # 是 - 保存
                if self.current_file_path:
                    self.save()
                else:
                    self.save_as()
                if self._dirty:  # 保存失败（用户取消了save_as）
                    return
            # else: 否 - 不保存，直接关闭

        try:
            self._perform_autosave()
        finally:
            self.root.destroy()

    def to_screen(self, x: float, y: float) -> tuple[float, float]:
        return x * self.scale + self.offset_x, y * self.scale + self.offset_y

    def to_world(self, x: float, y: float) -> tuple[float, float]:
        return (x - self.offset_x) / self.scale, (y - self.offset_y) / self.scale

    def _calculate_text_size(
        self,
        text: str,
        font_size: int,
        font_family: str = "Arial",
        font_bold: bool = True,
        font_italic: bool = False,
        max_width: float | None = None,
    ) -> tuple[float, float]:
        """计算文本的实际尺寸（像素）"""
        if not text:
            return (40, 20)  # 空文本的最小尺寸

        # 构建字体
        font_style = []
        if font_bold:
            font_style.append("bold")
        if font_italic:
            font_style.append("italic")
        font = (font_family, font_size, " ".join(font_style) if font_style else "normal")

        # 创建临时文本来测量尺寸
        kwargs = {"text": text, "font": font, "anchor": "nw"}
        if max_width and max_width > 0:
            kwargs["width"] = max_width
        temp_text = self.canvas.create_text(0, 0, **kwargs)
        bbox = self.canvas.bbox(temp_text)
        self.canvas.delete(temp_text)

        if bbox:
            width = bbox[2] - bbox[0]
            height = bbox[3] - bbox[1]
            return (width, height)
        else:
            # 估算尺寸
            return (len(text) * font_size * 0.6, font_size * 1.5)

    def _get_node_size(self, node: Node) -> tuple[float, float]:
        """获取节点的实际尺寸（像素），包括自动计算的尺寸

        Returns:
            (width, height) 节点的宽度和高度（世界坐标）
        """
        # 如果用户自定义了尺寸，使用自定义值
        if node.width and node.height:
            return (node.width, node.height)

        # 否则自动计算
        # 计算边框宽度
        effective_border_width = node.border_width
        if node.border_style == "bold":
            effective_border_width = node.border_width * 2
        elif node.border_style == "none":
            effective_border_width = 0

        # 计算padding
        border_padding = max(effective_border_width * 2, 10)
        content_padding = border_padding + effective_border_width + (node.corner_radius if node.corner_radius > 0 else 0)

        font_family = node.font_family if hasattr(node, 'font_family') and node.font_family else "Arial"
        base_total_width = node.width if node.width else (200 if self._compact_mode else 260)
        available_width = max(base_total_width - 2 * content_padding, 60)

        text_width, text_height = self._calculate_text_size(
            node.label if node.label else " ",
            node.font_size,
            font_family,
            node.font_bold,
            node.font_italic,
            max_width=available_width,
        )

        node_width = node.width if node.width else max(text_width + content_padding * 2, 60)

        v_padding = border_padding * 0.6 + effective_border_width
        node_height = text_height + v_padding * 2

        # 最小尺寸限制
        node_width = max(node_width, 60)
        node_height = max(node_height, 30)

        if node.height:
            node_height = node.height

        return (node_width, node_height)

    def _draw_rounded_rectangle(self, x1: float, y1: float, x2: float, y2: float,
                                 radius: float, fill: str, outline: str, width: int,
                                 dash: tuple | None = None):
        """绘制圆角矩形"""
        if radius <= 0:
            # 无圆角，直接绘制普通矩形
            return self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline, width=width, dash=dash)

        # 限制圆角半径不超过矩形的一半
        max_radius = min(abs(x2 - x1), abs(y2 - y1)) / 2
        radius = min(radius, max_radius)

        # 创建圆角矩形的点列表
        points = []
        # 上边 - 右上角
        points.extend([x1 + radius, y1])
        points.extend([x2 - radius, y1])
        # 右上角圆弧
        for i in range(0, 91, 10):
            angle = i * 3.14159 / 180
            px = x2 - radius + radius * (1 - abs(1 - angle / 1.5708))
            py = y1 + radius - radius * abs(1 - angle / 1.5708)
            points.extend([px, py])
        # 右边 - 右下角
        points.extend([x2, y1 + radius])
        points.extend([x2, y2 - radius])
        # 右下角圆弧
        for i in range(0, 91, 10):
            angle = i * 3.14159 / 180
            px = x2 - radius + radius * abs(1 - angle / 1.5708)
            py = y2 - radius + radius * (1 - abs(1 - angle / 1.5708))
            points.extend([px, py])
        # 下边 - 左下角
        points.extend([x2 - radius, y2])
        points.extend([x1 + radius, y2])
        # 左下角圆弧
        for i in range(0, 91, 10):
            angle = i * 3.14159 / 180
            px = x1 + radius - radius * (1 - abs(1 - angle / 1.5708))
            py = y2 - radius + radius * abs(1 - angle / 1.5708)
            points.extend([px, py])
        # 左边 - 左上角
        points.extend([x1, y2 - radius])
        points.extend([x1, y1 + radius])
        # 左上角圆弧
        for i in range(0, 91, 10):
            angle = i * 3.14159 / 180
            px = x1 + radius - radius * abs(1 - angle / 1.5708)
            py = y1 + radius - radius * (1 - abs(1 - angle / 1.5708))
            points.extend([px, py])

        return self.canvas.create_polygon(points, fill=fill, outline=outline, width=width,
                                          smooth=True, dash=dash)

    def _save_state(self) -> None:
        self._history.append(copy.deepcopy(self.mind_map.to_dict()))
        if len(self._history) > MAX_HISTORY:
            self._history.pop(0)
        self._redo_stack.clear()

    def add_child(self, _event: tk.Event | None = None) -> str:
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请选择一个父节点")
            return "break"
        self._save_state()
        node = self.mind_map.add_child(self.selected_node_id, "")
        self._ensure_depth_visible(node.id)
        self.selected_node_id = node.id
        # 自动排版（已包含refresh）
        self.auto_layout(save_state=False, preserve_view=False, ensure_visible=node.id)
        self._mark_dirty()
        self.start_inline_edit(node.id, select_all=True)
        return "break"

    def add_sibling(self, _event: tk.Event | None = None) -> str:
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请选择一个节点")
            return "break"
        try:
            self._save_state()
            node = self.mind_map.add_sibling(self.selected_node_id, "")
        except ValueError as exc:
            messagebox.showwarning("提示", str(exc))
            return "break"
        self._ensure_depth_visible(node.id)
        self.selected_node_id = node.id
        # 自动排版（已包含refresh）
        self.auto_layout(save_state=False, preserve_view=False, ensure_visible=node.id)
        self._mark_dirty()
        self.start_inline_edit(node.id, select_all=True)
        return "break"

    def add_independent_node(
        self,
        _event: tk.Event | None = None,
        *,
        world_pos: tuple[float, float] | None = None,
    ) -> str:
        if world_pos is None:
            if self._context_menu_world is not None:
                world_pos = self._context_menu_world
            else:
                canvas_width = max(self.canvas.winfo_width(), 1)
                canvas_height = max(self.canvas.winfo_height(), 1)
                world_pos = self.to_world(canvas_width / 2, canvas_height / 2)
        self._context_menu_world = None
        self._save_state()
        node = self.mind_map.create_independent_node("", world_pos[0], world_pos[1])
        self.selected_node_id = node.id
        self._mark_dirty()
        self._ensure_node_visible(node.id)
        self.refresh()
        self.canvas.focus_set()
        self.start_inline_edit(node.id, select_all=True)
        return "break"

    def start_association_mode(self, _event: tk.Event | None = None) -> str:
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请选择一个起始节点")
            return "break"
        if self._association_start_id == self.selected_node_id:
            self._cancel_association_mode()
            return "break"
        self._association_start_id = self.selected_node_id
        self.canvas.config(cursor="tcross")
        self.canvas.focus_set()
        self.refresh(draw_selection=False)
        return "break"

    def _cancel_association_mode(self, *, refresh: bool = True) -> None:
        if self._association_start_id is None:
            return
        self._association_start_id = None
        self.canvas.config(cursor="")
        if refresh:
            self.refresh(draw_selection=False)

    def rename_selected(self, _event: tk.Event | None = None) -> None:
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请选择一个节点")
            return
        self.start_inline_edit(self.selected_node_id, select_all=True)

    def start_inline_edit(self, node_id: int, select_all: bool = False) -> None:
        try:
            node = self.mind_map.get_node(node_id)
        except KeyError:
            return
        if self._visible_node_ids and node_id not in self._visible_node_ids:
            return
        self._clear_inline_editor()
        self._editing_node_id = node_id
        self._label_editor_var = tk.StringVar(value=node.label)
        font_style: list[str] = []
        if node.font_bold:
            font_style.append("bold")
        if node.font_italic:
            font_style.append("italic")
        entry_font = (
            node.font_family if getattr(node, "font_family", "") else "Arial",
            max(int(node.font_size * self.scale), 8),
            " ".join(font_style) if font_style else "normal",
        )
        effective_border_width = node.border_width
        if node.border_style == "bold":
            effective_border_width *= 2
        elif node.border_style == "none":
            effective_border_width = 0
        highlight = max(int(effective_border_width * self.scale), 0)
        outline = node.color if getattr(node, "color", "") else "#000000"
        bg_color = node.fill_color if getattr(node, "fill_color", "") else self.mind_map.background
        font_color = node.font_color if getattr(node, "font_color", "") else "#000000"
        entry = tk.Entry(
            self.canvas,
            textvariable=self._label_editor_var,
            font=entry_font,
            justify="center",
            bg=bg_color,
            fg=font_color,
            insertbackground=font_color,
            relief="flat",
            borderwidth=0,
            highlightthickness=highlight,
            highlightbackground=outline,
            highlightcolor=outline,
        )
        node_width, node_height = self._get_node_size(node)
        center_x, center_y = self.to_screen(node.x, node.y)
        width = max(int(node_width * self.scale) - 2, 80)
        height = max(int(node_height * self.scale) - 2, 28)
        window = self.canvas.create_window(
            center_x,
            center_y,
            window=entry,
            width=width,
            height=height,
        )
        self._label_editor_entry = entry
        self._label_editor_window = window
        entry.focus_set()
        if select_all:
            entry.select_range(0, tk.END)
        entry.bind("<Return>", self._commit_inline_edit)
        entry.bind("<KP_Enter>", self._commit_inline_edit)
        entry.bind("<Escape>", self._cancel_inline_edit)
        entry.bind("<FocusOut>", self._commit_inline_edit)

    def _commit_inline_edit(self, _event: tk.Event | None = None) -> str:
        if self._editing_node_id is None or self._label_editor_var is None:
            self._clear_inline_editor()
            return "break"
        node = self.mind_map.get_node(self._editing_node_id)
        new_label = self._label_editor_var.get()
        self._clear_inline_editor()
        if new_label != node.label:
            self._save_state()
            self.mind_map.rename_node(node.id, new_label)
            self._mark_dirty()
            self.root.after(0, lambda nid=node.id: self.auto_layout(save_state=False, preserve_view=True, ensure_visible=nid))
        else:
            self.refresh()
        return "break"

    def _cancel_inline_edit(self, _event: tk.Event | None = None) -> str:
        self._clear_inline_editor()
        return "break"

    def _clear_inline_editor(self) -> None:
        removed = False
        if self._label_editor_window is not None:
            try:
                self.canvas.delete(self._label_editor_window)
            except Exception:
                pass
            self._label_editor_window = None
            removed = True
        if self._label_editor_entry is not None and self._label_editor_entry.winfo_exists():
            self._label_editor_entry.destroy()
            removed = True
        self._label_editor_entry = None
        self._label_editor_var = None
        self._editing_node_id = None
        # 确保焦点回到画布，快捷键立即可用
        if removed and self.canvas.winfo_exists():
            self.canvas.focus_set()

    def delete_selected(self, _event: tk.Event | None = None) -> None:
        if self.selected_node_id is None:
            return
        if self.selected_node_id == self.mind_map.root_id:
            messagebox.showwarning("警告", "不能删除根节点")
            return
        if messagebox.askyesno("确认", "确定要删除选中的节点及其子节点吗？"):
            self._save_state()
            self.mind_map.delete_node(self.selected_node_id)
            self.selected_node_id = self.mind_map.root_id
            self.refresh()
            self._mark_dirty()

    def save_to_file(self, _event: tk.Event | None = None) -> None:
        file_path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")],
            title="保存思维导图",
        )
        if not file_path:
            return
        data = self.mind_map.to_dict()
        Path(file_path).write_text(json.dumps(data, indent=2), encoding="utf-8")
        self.current_file_path = Path(file_path)
        self._dirty = False
        self._cancel_autosave()
        self._update_window_title()
        messagebox.showinfo("保存成功", "思维导图已保存")

    def load_from_file(self, _event: tk.Event | None = None) -> None:
        file_path = filedialog.askopenfilename(
            defaultextension=".json",
            filetypes=[
                ("所有支持的格式", "*.json *.xmind *.mm *.opml *.mmap"),
                ("JSON 文件", "*.json"),
                ("XMind 文件", "*.xmind"),
                ("FreeMind 文件", "*.mm"),
                ("OPML 文件", "*.opml"),
                ("MindManager 文件", "*.mmap"),
                ("所有文件", "*.*")
            ],
            title="打开思维导图",
        )
        if not file_path:
            return

        try:
            self._cancel_association_mode(refresh=False)
            # 根据文件扩展名选择导入方法
            file_ext = Path(file_path).suffix.lower()

            if file_ext == ".json":
                # JSON格式（原生格式）
                data = json.loads(Path(file_path).read_text(encoding="utf-8"))
                self.mind_map = MindMap.from_dict(data)
                if self.mind_map.root_id is None and self.mind_map.nodes():
                    self.mind_map.root_id = min(node.id for node in self.mind_map.nodes())
                self.selected_node_id = self.mind_map.root_id
                self._history = [copy.deepcopy(self.mind_map.to_dict())]
                self._redo_stack.clear()
                self.current_file_path = Path(file_path)
                self._dirty = False
                self._cancel_autosave()
                self._update_window_title()
                self._depth_limit = None
                self.refresh()

            elif file_ext == ".xmind":
                # XMind格式
                self.import_xmind(file_path)

            elif file_ext == ".mm":
                # FreeMind格式
                self.import_freemind(file_path)

            elif file_ext == ".opml":
                # OPML格式
                self.import_opml(file_path)

            elif file_ext == ".mmap":
                # MindManager格式
                self.import_mmap(file_path)

            else:
                messagebox.showwarning("警告", f"不支持的文件格式: {file_ext}")

        except Exception as exc:  # pragma: no cover - Tkinter message box
            messagebox.showerror("错误", f"加载文件失败: {exc}")

    def export_markdown(self) -> None:
        file_path = filedialog.asksaveasfilename(
            defaultextension=".md",
            filetypes=[("Markdown", "*.md"), ("所有文件", "*.*")],
            title="导出为 Markdown",
        )
        if not file_path:
            return

        def walk(node_id: int, depth: int, lines: list[str]) -> None:
            node = self.mind_map.get_node(node_id)
            prefix = "    " * depth + "- "
            attachment = f" (附件: {node.attachment})" if node.attachment else ""
            note_block = f" — {node.note.strip()}" if node.note.strip() else ""
            lines.append(f"{prefix}{node.label}{attachment}{note_block}")
            for child_id in node.children:
                walk(child_id, depth + 1, lines)

        if self.mind_map.root_id is None:
            messagebox.showinfo("提示", "暂无内容可导出")
            return

        lines: list[str] = ["# 思维导图导出", ""]
        walk(self.mind_map.root_id, 0, lines)
        Path(file_path).write_text("\n".join(lines), encoding="utf-8")
        messagebox.showinfo("完成", "已导出为 Markdown")

    def export_text(self) -> None:
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")],
            title="导出为文本",
        )
        if not file_path:
            return

        def walk(node_id: int, depth: int, lines: list[str]) -> None:
            node = self.mind_map.get_node(node_id)
            prefix = "    " * depth
            attachment = f" [附件: {node.attachment}]" if node.attachment else ""
            note_block = f" :: {node.note.strip()}" if node.note.strip() else ""
            lines.append(f"{prefix}{node.label}{attachment}{note_block}")
            for child_id in node.children:
                walk(child_id, depth + 1, lines)

        if self.mind_map.root_id is None:
            messagebox.showinfo("提示", "暂无内容可导出")
            return

        lines: list[str] = []
        walk(self.mind_map.root_id, 0, lines)
        Path(file_path).write_text("\n".join(lines), encoding="utf-8")
        messagebox.showinfo("完成", "已导出为文本文件")

    def export_json_copy(self) -> None:
        file_path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")],
            title="另存 JSON 副本",
        )
        if not file_path:
            return
        data = self.mind_map.to_dict()
        Path(file_path).write_text(json.dumps(data, indent=2), encoding="utf-8")
        messagebox.showinfo("完成", "JSON 副本已导出")

    def export_freemind(self) -> None:
        """导出为FreeMind格式(.mm)"""
        file_path = filedialog.asksaveasfilename(
            defaultextension=".mm",
            filetypes=[("FreeMind 文件", "*.mm"), ("所有文件", "*.*")],
            title="导出为 FreeMind",
        )
        if not file_path:
            return

        try:
            # 构建FreeMind XML
            xml_lines = ['<map version="1.0.1">']

            def node_to_xml(node_id: int, indent: int = 1) -> None:
                node = self.mind_map.get_node(node_id)
                ind = "  " * indent
                xml_lines.append(f'{ind}<node TEXT="{self._escape_xml(node.label)}">')
                if node.note:
                    xml_lines.append(f'{ind}  <richcontent TYPE="NOTE"><html><body>{self._escape_xml(node.note)}</body></html></richcontent>')
                for child_id in node.children:
                    node_to_xml(child_id, indent + 1)
                xml_lines.append(f'{ind}</node>')

            if self.mind_map.root_id:
                node_to_xml(self.mind_map.root_id)

            xml_lines.append('</map>')
            Path(file_path).write_text('\n'.join(xml_lines), encoding="utf-8")
            messagebox.showinfo("完成", f"已导出为 FreeMind 格式：{file_path}")
        except Exception as e:
            messagebox.showerror("错误", f"导出失败：{e}")

    def export_opml(self) -> None:
        """导出为OPML格式"""
        file_path = filedialog.asksaveasfilename(
            defaultextension=".opml",
            filetypes=[("OPML 文件", "*.opml"), ("所有文件", "*.*")],
            title="导出为 OPML",
        )
        if not file_path:
            return

        try:
            # 构建OPML XML
            xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>']
            xml_lines.append('<opml version="2.0">')
            xml_lines.append('  <head><title>Mind Map Export</title></head>')
            xml_lines.append('  <body>')

            def node_to_opml(node_id: int, indent: int = 2) -> None:
                node = self.mind_map.get_node(node_id)
                ind = "  " * indent
                note_attr = f' _note="{self._escape_xml(node.note)}"' if node.note else ''
                if node.children:
                    xml_lines.append(f'{ind}<outline text="{self._escape_xml(node.label)}"{note_attr}>')
                    for child_id in node.children:
                        node_to_opml(child_id, indent + 1)
                    xml_lines.append(f'{ind}</outline>')
                else:
                    xml_lines.append(f'{ind}<outline text="{self._escape_xml(node.label)}"{note_attr} />')

            if self.mind_map.root_id:
                node_to_opml(self.mind_map.root_id)

            xml_lines.append('  </body>')
            xml_lines.append('</opml>')
            Path(file_path).write_text('\n'.join(xml_lines), encoding="utf-8")
            messagebox.showinfo("完成", f"已导出为 OPML 格式：{file_path}")
        except Exception as e:
            messagebox.showerror("错误", f"导出失败：{e}")

    def _escape_xml(self, text: str) -> str:
        """转义XML特殊字符"""
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;")

    def export_xmind(self) -> None:
        """导出为XMind格式(.xmind)"""
        file_path = filedialog.asksaveasfilename(
            defaultextension=".xmind",
            filetypes=[("XMind 文件", "*.xmind"), ("所有文件", "*.*")],
            title="导出为 XMind",
        )
        if not file_path:
            return

        try:
            import zipfile
            import time

            # 创建临时目录
            import tempfile
            temp_dir = tempfile.mkdtemp()

            # 生成content.xml
            xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>']
            xml_lines.append('<xmap-content xmlns="urn:xmind:xmap:xmlns:content:2.0" '
                           'xmlns:fo="http://www.w3.org/1999/XSL/Format" '
                           'xmlns:svg="http://www.w3.org/2000/svg" '
                           'xmlns:xhtml="http://www.w3.org/1999/xhtml" '
                           'xmlns:xlink="http://www.w3.org/1999/xlink" '
                           'version="2.0">')
            xml_lines.append('  <sheet id="sheet1" theme="default">')

            def node_to_xmind(node_id: int, indent: int = 2, is_root: bool = False) -> None:
                node = self.mind_map.get_node(node_id)
                ind = "  " * indent
                tag = "topic" if is_root else "topic"
                xml_lines.append(f'{ind}<{tag} id="node{node_id}">')
                xml_lines.append(f'{ind}  <title>{self._escape_xml(node.label)}</title>')
                if node.note:
                    xml_lines.append(f'{ind}  <notes><plain>{self._escape_xml(node.note)}</plain></notes>')
                if node.children:
                    xml_lines.append(f'{ind}  <children>')
                    xml_lines.append(f'{ind}    <topics type="attached">')
                    for child_id in node.children:
                        node_to_xmind(child_id, indent + 3, False)
                    xml_lines.append(f'{ind}    </topics>')
                    xml_lines.append(f'{ind}  </children>')
                xml_lines.append(f'{ind}</{tag}>')

            if self.mind_map.root_id:
                node_to_xmind(self.mind_map.root_id, 2, True)

            xml_lines.append('  </sheet>')
            xml_lines.append('</xmap-content>')

            content_xml = '\n'.join(xml_lines)
            content_path = Path(temp_dir) / "content.xml"
            content_path.write_text(content_xml, encoding="utf-8")

            # 创建manifest.xml
            manifest = '''<?xml version="1.0" encoding="UTF-8"?>
<manifest xmlns="urn:xmind:xmap:xmlns:manifest:1.0">
  <file-entry full-path="content.xml" media-type="text/xml"/>
  <file-entry full-path="META-INF/" media-type=""/>
  <file-entry full-path="META-INF/manifest.xml" media-type="text/xml"/>
</manifest>'''
            meta_dir = Path(temp_dir) / "META-INF"
            meta_dir.mkdir()
            (meta_dir / "manifest.xml").write_text(manifest, encoding="utf-8")

            # 打包成zip
            with zipfile.ZipFile(file_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(content_path, "content.xml")
                zipf.write(meta_dir / "manifest.xml", "META-INF/manifest.xml")

            # 清理临时文件
            import shutil
            shutil.rmtree(temp_dir)

            messagebox.showinfo("完成", f"已导出为 XMind 格式：{file_path}")
        except Exception as e:
            messagebox.showerror("错误", f"导出失败：{e}")

    def export_mmap(self) -> None:
        """导出为MindManager格式(.mmap)"""
        file_path = filedialog.asksaveasfilename(
            defaultextension=".mmap",
            filetypes=[("MindManager 文件", "*.mmap"), ("所有文件", "*.*")],
            title="导出为 MindManager",
        )
        if not file_path:
            return

        try:
            # 构建MindManager XML
            xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>']
            xml_lines.append('<map xmlns="http://schemas.mindjet.com/MindManager/Application/2003" '
                           'version="9.0">')

            def node_to_mmap(node_id: int, indent: int = 1, is_root: bool = False) -> None:
                node = self.mind_map.get_node(node_id)
                ind = "  " * indent
                tag = "CentralTopic" if is_root else "Topic"
                xml_lines.append(f'{ind}<{tag}>')
                xml_lines.append(f'{ind}  <Text PlainText="{self._escape_xml(node.label)}"/>')
                if node.note:
                    xml_lines.append(f'{ind}  <Notes>')
                    xml_lines.append(f'{ind}    <Text PlainText="{self._escape_xml(node.note)}"/>')
                    xml_lines.append(f'{ind}  </Notes>')
                if node.children:
                    xml_lines.append(f'{ind}  <SubTopics>')
                    for child_id in node.children:
                        node_to_mmap(child_id, indent + 2, False)
                    xml_lines.append(f'{ind}  </SubTopics>')
                xml_lines.append(f'{ind}</{tag}>')

            if self.mind_map.root_id:
                node_to_mmap(self.mind_map.root_id, 1, True)

            xml_lines.append('</map>')
            Path(file_path).write_text('\n'.join(xml_lines), encoding="utf-8")
            messagebox.showinfo("完成", f"已导出为 MindManager 格式：{file_path}")
        except Exception as e:
            messagebox.showerror("错误", f"导出失败：{e}")

    def import_from_markdown(self) -> None:
        """从Markdown文件导入思维导图"""
        file_path = filedialog.askopenfilename(
            defaultextension=".md",
            filetypes=[("Markdown 文件", "*.md"), ("文本文件", "*.txt"), ("所有文件", "*.*")],
            title="从 Markdown 导入",
        )
        if not file_path:
            return

        try:
            content = Path(file_path).read_text(encoding="utf-8")
            # 解析Markdown内容
            lines = content.strip().split("\n")

            # 创建新的思维导图
            self._cancel_association_mode(refresh=False)
            self.mind_map = MindMap()
            self._apply_saved_node_style()
            self._history.clear()
            self._redo_stack.clear()

            # 解析行并构建树
            stack = []  # (level, node_id)
            root_created = False

            for line in lines:
                line = line.rstrip()
                if not line:
                    continue

                # 识别标题层级 (# ## ###)
                if line.startswith("#"):
                    level = len(line) - len(line.lstrip("#"))
                    text = line.lstrip("#").strip()

                    if not root_created:
                        # 创建根节点
                        root = self.mind_map.create_root(text)
                        stack = [(level, root.id)]
                        root_created = True
                    else:
                        # 查找父节点
                        while stack and stack[-1][0] >= level:
                            stack.pop()

                        if stack:
                            parent_id = stack[-1][1]
                            node = self.mind_map.add_child(parent_id, text)
                            stack.append((level, node.id))

                # 识别列表项 (- 或 * 开头，支持缩进)
                elif line.lstrip().startswith(("-", "*")):
                    indent = len(line) - len(line.lstrip())
                    text = line.lstrip()[1:].strip()  # 移除 - 或 *
                    level = indent // 2 + 1  # 每2个空格算一级

                    if not root_created:
                        # 如果没有根节点，用第一个列表项作为根
                        root = self.mind_map.create_root(text)
                        stack = [(level, root.id)]
                        root_created = True
                    else:
                        # 查找父节点
                        while stack and stack[-1][0] >= level:
                            stack.pop()

                        if stack:
                            parent_id = stack[-1][1]
                            node = self.mind_map.add_child(parent_id, text)
                            stack.append((level, node.id))
                        else:
                            # 顶层列表项，加到根节点
                            if self.mind_map.root_id:
                                node = self.mind_map.add_child(self.mind_map.root_id, text)
                                stack.append((level, node.id))

            if not root_created:
                messagebox.showwarning("导入失败", "Markdown 文件没有识别到任何结构")
                self._cancel_association_mode(refresh=False)
                self.mind_map = MindMap()
                self._apply_saved_node_style()
                self._ensure_root()
                return

            # 应用自动布局
            self.selected_node_id = self.mind_map.root_id
            self.auto_layout(preserve_view=False, ensure_visible=self.mind_map.root_id)
            self._history = [copy.deepcopy(self.mind_map.to_dict())]
            self._depth_limit = None
            self.current_file_path = None
            self._dirty = False
            self._cancel_autosave()
            self._update_window_title()
            self.refresh()

            messagebox.showinfo("导入成功", "Markdown 文件已成功导入为思维导图")

        except Exception as exc:
            messagebox.showerror("导入失败", f"导入 Markdown 文件时出错: {exc}")
            self._cancel_association_mode(refresh=False)
            self.mind_map = MindMap()
            self._apply_saved_node_style()
            self._ensure_root()

    def import_xmind(self, file_path: str) -> None:
        """从XMind文件导入思维导图"""
        try:
            import zipfile
            import xml.etree.ElementTree as ET

            # XMind文件是一个ZIP压缩包，包含content.xml
            with zipfile.ZipFile(file_path, 'r') as zipf:
                content = zipf.read('content.xml').decode('utf-8')

            root_element = ET.fromstring(content)

            # 创建新的思维导图
            self._cancel_association_mode(refresh=False)
            self.mind_map = MindMap()
            self._apply_saved_node_style()
            self._history.clear()
            self._redo_stack.clear()

            # 解析XMind XML结构
            # XMind格式: <xmap-content><sheet><topic ...><children><topics>
            sheet = root_element.find('.//{urn:xmind:xmap:xmlns:content:2.0}sheet')
            if sheet is None:
                raise ValueError("无效的XMind文件格式")

            root_topic = sheet.find('.//{urn:xmind:xmap:xmlns:content:2.0}topic')
            if root_topic is None:
                raise ValueError("未找到根主题")

            # 递归解析主题
            def parse_topic(topic_elem, parent_id=None):
                title_elem = topic_elem.find('{urn:xmind:xmap:xmlns:content:2.0}title')
                label = title_elem.text if title_elem is not None and title_elem.text else "主题"

                if parent_id is None:
                    # 创建根节点
                    node = self.mind_map.create_root(label)
                else:
                    # 创建子节点
                    node = self.mind_map.add_child(parent_id, label)

                # 解析子主题（查找children/topics下的直接topic子元素）
                children_elem = topic_elem.find('{urn:xmind:xmap:xmlns:content:2.0}children')
                if children_elem is not None:
                    topics_elem = children_elem.find('{urn:xmind:xmap:xmlns:content:2.0}topics')
                    if topics_elem is not None:
                        for child_topic in topics_elem.findall('{urn:xmind:xmap:xmlns:content:2.0}topic'):
                            parse_topic(child_topic, node.id)

                return node

            parse_topic(root_topic)

            # 应用自动布局
            self.selected_node_id = self.mind_map.root_id
            self.auto_layout(preserve_view=False, ensure_visible=self.mind_map.root_id)
            self._history = [copy.deepcopy(self.mind_map.to_dict())]
            self._depth_limit = None
            self.current_file_path = Path(file_path)
            self._dirty = False
            self._cancel_autosave()
            self._update_window_title()
            self.refresh()

            messagebox.showinfo("导入成功", "XMind 文件已成功导入")

        except Exception as exc:
            messagebox.showerror("导入失败", f"导入 XMind 文件时出错: {exc}")
            self._cancel_association_mode(refresh=False)
            self.mind_map = MindMap()
            self._apply_saved_node_style()
            self._ensure_root()

    def import_freemind(self, file_path: str) -> None:
        """从FreeMind文件导入思维导图"""
        try:
            import xml.etree.ElementTree as ET

            tree = ET.parse(file_path)
            root_element = tree.getroot()

            # 创建新的思维导图
            self._cancel_association_mode(refresh=False)
            self.mind_map = MindMap()
            self._apply_saved_node_style()
            self._history.clear()
            self._redo_stack.clear()

            # FreeMind格式: <map><node TEXT="..."><node TEXT="...">...
            def parse_node(node_elem, parent_id=None):
                label = node_elem.get('TEXT', '节点')

                if parent_id is None:
                    # 创建根节点
                    node = self.mind_map.create_root(label)
                else:
                    # 创建子节点
                    node = self.mind_map.add_child(parent_id, label)

                # 解析子节点
                for child_elem in node_elem.findall('node'):
                    parse_node(child_elem, node.id)

                return node

            # 查找根节点
            root_node = root_element.find('node')
            if root_node is not None:
                parse_node(root_node)
            else:
                raise ValueError("未找到根节点")

            # 应用自动布局
            self.selected_node_id = self.mind_map.root_id
            self.auto_layout(preserve_view=False, ensure_visible=self.mind_map.root_id)
            self._history = [copy.deepcopy(self.mind_map.to_dict())]
            self._depth_limit = None
            self.current_file_path = Path(file_path)
            self._dirty = False
            self._cancel_autosave()
            self._update_window_title()
            self.refresh()

            messagebox.showinfo("导入成功", "FreeMind 文件已成功导入")

        except Exception as exc:
            messagebox.showerror("导入失败", f"导入 FreeMind 文件时出错: {exc}")
            self._cancel_association_mode(refresh=False)
            self.mind_map = MindMap()
            self._apply_saved_node_style()
            self._ensure_root()

    def import_opml(self, file_path: str) -> None:
        """从OPML文件导入思维导图"""
        try:
            import xml.etree.ElementTree as ET

            tree = ET.parse(file_path)
            root_element = tree.getroot()

            # 创建新的思维导图
            self._cancel_association_mode(refresh=False)
            self.mind_map = MindMap()
            self._apply_saved_node_style()
            self._history.clear()
            self._redo_stack.clear()

            # OPML格式: <opml><body><outline text="..."><outline text="...">...
            body = root_element.find('body')
            if body is None:
                raise ValueError("无效的OPML文件格式")

            def parse_outline(outline_elem, parent_id=None):
                label = outline_elem.get('text', '大纲')

                if parent_id is None:
                    # 创建根节点
                    node = self.mind_map.create_root(label)
                else:
                    # 创建子节点
                    node = self.mind_map.add_child(parent_id, label)

                # 解析子大纲
                for child_elem in outline_elem.findall('outline'):
                    parse_outline(child_elem, node.id)

                return node

            # 获取第一个outline作为根节点
            first_outline = body.find('outline')
            if first_outline is not None:
                parse_outline(first_outline)
            else:
                raise ValueError("未找到大纲内容")

            # 应用自动布局
            self.selected_node_id = self.mind_map.root_id
            self.auto_layout(preserve_view=False, ensure_visible=self.mind_map.root_id)
            self._history = [copy.deepcopy(self.mind_map.to_dict())]
            self._depth_limit = None
            self.current_file_path = Path(file_path)
            self._dirty = False
            self._cancel_autosave()
            self._update_window_title()
            self.refresh()

            messagebox.showinfo("导入成功", "OPML 文件已成功导入")

        except Exception as exc:
            messagebox.showerror("导入失败", f"导入 OPML 文件时出错: {exc}")
            self._cancel_association_mode(refresh=False)
            self.mind_map = MindMap()
            self._apply_saved_node_style()
            self._ensure_root()

    def import_mmap(self, file_path: str) -> None:
        """从MindManager文件导入思维导图"""
        try:
            import xml.etree.ElementTree as ET

            tree = ET.parse(file_path)
            root_element = tree.getroot()

            # 创建新的思维导图
            self._cancel_association_mode(refresh=False)
            self.mind_map = MindMap()
            self._apply_saved_node_style()
            self._history.clear()
            self._redo_stack.clear()

            # MindManager格式: <map><CentralTopic><Topic>...
            # 命名空间
            ns = {'mm': 'http://schemas.mindjet.com/MindManager/Application/2003'}

            def parse_topic(topic_elem, parent_id=None):
                # 尝试获取文本，可能在Text子元素中
                text_elem = topic_elem.find('.//mm:Text', ns)
                if text_elem is not None and text_elem.text:
                    label = text_elem.text
                else:
                    # 或者直接作为属性
                    label = topic_elem.get('Text', '主题')

                if parent_id is None:
                    # 创建根节点
                    node = self.mind_map.create_root(label)
                else:
                    # 创建子节点
                    node = self.mind_map.add_child(parent_id, label)

                # 解析直接子主题（只查找直接子元素）
                for child_elem in topic_elem.findall('mm:Topic', ns):
                    parse_topic(child_elem, node.id)

                return node

            # 查找中央主题或第一个主题
            central_topic = root_element.find('.//mm:CentralTopic', ns)
            if central_topic is None:
                central_topic = root_element.find('.//mm:Topic', ns)

            if central_topic is not None:
                parse_topic(central_topic)
            else:
                raise ValueError("未找到主题内容")

            # 应用自动布局
            self.selected_node_id = self.mind_map.root_id
            self.auto_layout(preserve_view=False, ensure_visible=self.mind_map.root_id)
            self._history = [copy.deepcopy(self.mind_map.to_dict())]
            self._depth_limit = None
            self.current_file_path = Path(file_path)
            self._dirty = False
            self._cancel_autosave()
            self._update_window_title()
            self.refresh()

            messagebox.showinfo("导入成功", "MindManager 文件已成功导入")

        except Exception as exc:
            messagebox.showerror("导入失败", f"导入 MindManager 文件时出错: {exc}")
            self._cancel_association_mode(refresh=False)
            self.mind_map = MindMap()
            self._apply_saved_node_style()
            self._ensure_root()

    def attach_file(self, _event: tk.Event | None = None) -> None:
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请选择一个节点后再插入附件")
            return
        file_path = filedialog.askopenfilename(title="选择要插入的文件")
        if not file_path:
            return
        self._save_state()
        node = self.mind_map.get_node(self.selected_node_id)
        if not node.label:
            node.label = Path(file_path).name
        self.mind_map.update_attachment(node.id, file_path)
        self.refresh()
        self._mark_dirty()

    def open_attachment(self, _event: tk.Event | None = None) -> None:
        if self.selected_node_id is None:
            return
        node = self.mind_map.get_node(self.selected_node_id)
        if not node.attachment:
            messagebox.showinfo("提示", "该节点没有附件")
            return
        path = Path(node.attachment)
        if not path.exists():
            messagebox.showwarning("警告", "附件文件不存在")
            return
        try:
            if os.name == "nt":
                os.startfile(path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.call(["open", str(path)])
            else:
                subprocess.call(["xdg-open", str(path)])
        except Exception as exc:  # pragma: no cover - Tkinter message box
            messagebox.showerror("错误", f"无法打开附件: {exc}")

    def remove_attachment(self, _event: tk.Event | None = None) -> None:
        if self.selected_node_id is None:
            return
        node = self.mind_map.get_node(self.selected_node_id)
        if not node.attachment:
            return
        self._save_state()
        self.mind_map.update_attachment(node.id, None)
        self.refresh()
        self._mark_dirty()

    def set_hyperlink(self, _event: tk.Event | None = None) -> None:
        """设置节点的超链接"""
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请先选择一个节点")
            return
        node = self.mind_map.get_node(self.selected_node_id)
        current_link = node.hyperlink if hasattr(node, 'hyperlink') else ""

        # 创建对话框
        dialog = tk.Toplevel(self.root)
        dialog.title("设置链接")
        dialog.geometry("400x150")
        dialog.transient(self.root)
        dialog.grab_set()

        tk.Label(dialog, text="URL:", font=("Arial", 10)).pack(pady=(20, 5))
        url_entry = tk.Entry(dialog, width=50)
        url_entry.pack(pady=5)
        url_entry.insert(0, current_link)
        url_entry.focus()

        def save_link():
            url = url_entry.get().strip()
            self._save_state()
            node.hyperlink = url
            self.refresh()
            self._mark_dirty()
            dialog.destroy()

        def open_link():
            url = url_entry.get().strip()
            if url:
                import webbrowser
                webbrowser.open(url)

        button_frame = tk.Frame(dialog)
        button_frame.pack(pady=10)
        tk.Button(button_frame, text="保存", command=save_link, width=10).pack(side=tk.LEFT, padx=5)
        if current_link:
            tk.Button(button_frame, text="打开", command=open_link, width=10).pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="取消", command=dialog.destroy, width=10).pack(side=tk.LEFT, padx=5)

        dialog.bind("<Return>", lambda e: save_link())
        dialog.bind("<Escape>", lambda e: dialog.destroy())

    def add_tag(self, _event: tk.Event | None = None) -> None:
        """添加标签到节点"""
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请先选择一个节点")
            return
        node = self.mind_map.get_node(self.selected_node_id)

        # 创建对话框
        dialog = tk.Toplevel(self.root)
        dialog.title("添加标签")
        dialog.geometry("400x200")
        dialog.transient(self.root)
        dialog.grab_set()

        tk.Label(dialog, text="标签名称（多个标签用逗号分隔）:", font=("Arial", 10)).pack(pady=(20, 5))
        tag_entry = tk.Entry(dialog, width=50)
        tag_entry.pack(pady=5)
        tag_entry.focus()

        # 显示现有标签
        if hasattr(node, 'tags') and node.tags:
            current_tags = ", ".join(node.tags)
            tk.Label(dialog, text=f"现有标签: {current_tags}", font=("Arial", 9), fg="#666").pack(pady=5)

        def save_tags():
            tags_str = tag_entry.get().strip()
            if tags_str:
                new_tags = [tag.strip() for tag in tags_str.split(',') if tag.strip()]
                self._save_state()
                if not hasattr(node, 'tags'):
                    node.tags = []
                node.tags.extend(new_tags)
                # 去重
                node.tags = list(dict.fromkeys(node.tags))
                self.refresh()
                self._mark_dirty()
                dialog.destroy()

        def clear_tags():
            self._save_state()
            node.tags = []
            self.refresh()
            self._mark_dirty()
            dialog.destroy()

        button_frame = tk.Frame(dialog)
        button_frame.pack(pady=10)
        tk.Button(button_frame, text="添加", command=save_tags, width=10).pack(side=tk.LEFT, padx=5)
        if hasattr(node, 'tags') and node.tags:
            tk.Button(button_frame, text="清空", command=clear_tags, width=10).pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="取消", command=dialog.destroy, width=10).pack(side=tk.LEFT, padx=5)

        dialog.bind("<Return>", lambda e: save_tags())
        dialog.bind("<Escape>", lambda e: dialog.destroy())

    def add_icon(self, _event: tk.Event | None = None) -> None:
        """添加图标/表情到节点"""
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请先选择一个节点")
            return
        node = self.mind_map.get_node(self.selected_node_id)

        # 创建对话框
        dialog = tk.Toplevel(self.root)
        dialog.title("添加图标")
        dialog.geometry("450x300")
        dialog.transient(self.root)
        dialog.grab_set()

        tk.Label(dialog, text="常用表情符号:", font=("Arial", 10, "bold")).pack(pady=(10, 5))

        # 常用表情列表
        common_emojis = [
            "😀", "😃", "😄", "😁", "😊", "😍", "🤔", "😎",
            "👍", "👎", "👏", "🙏", "💪", "✌️", "🤝", "👋",
            "❤️", "💡", "⭐", "✨", "🔥", "💯", "✅", "❌",
            "⚠️", "📌", "📍", "🎯", "🚀", "💼", "📊", "📈",
            "🎨", "🎭", "🎪", "🎬", "🎮", "🎲", "🏆", "🎁",
        ]

        # 创建表情网格
        emoji_frame = tk.Frame(dialog)
        emoji_frame.pack(pady=10)

        def add_emoji(emoji):
            self._save_state()
            if not hasattr(node, 'icons'):
                node.icons = []
            if emoji not in node.icons:
                node.icons.append(emoji)
            self.refresh()
            self._mark_dirty()

        for i, emoji in enumerate(common_emojis):
            row = i // 8
            col = i % 8
            btn = tk.Button(emoji_frame, text=emoji, font=("Segoe UI Emoji", 16),
                          command=lambda e=emoji: add_emoji(e), width=2, height=1)
            btn.grid(row=row, column=col, padx=2, pady=2)

        # 自定义输入
        tk.Label(dialog, text="或输入自定义图标:", font=("Arial", 9)).pack(pady=(10, 2))
        custom_entry = tk.Entry(dialog, width=30, font=("Segoe UI Emoji", 12))
        custom_entry.pack(pady=5)

        def add_custom():
            emoji = custom_entry.get().strip()
            if emoji:
                add_emoji(emoji)
                custom_entry.delete(0, tk.END)

        # 显示现有图标
        if hasattr(node, 'icons') and node.icons:
            current_icons = " ".join(node.icons)
            tk.Label(dialog, text=f"当前图标: {current_icons}", font=("Segoe UI Emoji", 10)).pack(pady=5)

        button_frame = tk.Frame(dialog)
        button_frame.pack(pady=10)
        tk.Button(button_frame, text="添加自定义", command=add_custom, width=10).pack(side=tk.LEFT, padx=5)
        if hasattr(node, 'icons') and node.icons:
            def clear_icons():
                self._save_state()
                node.icons = []
                self.refresh()
                self._mark_dirty()
                dialog.destroy()
            tk.Button(button_frame, text="清空", command=clear_icons, width=10).pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="关闭", command=dialog.destroy, width=10).pack(side=tk.LEFT, padx=5)

        dialog.bind("<Escape>", lambda e: dialog.destroy())

    def copy_selected(self, _event: tk.Event | None = None) -> None:
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请选择要复制的节点")
            return
        subtree = self.mind_map.serialize_subtree(self.selected_node_id)
        self._clipboard_data = copy.deepcopy(subtree)

    def paste_to_selected(self, _event: tk.Event | None = None) -> None:
        if self.selected_node_id is None or not self._clipboard_data:
            messagebox.showinfo("提示", "没有可粘贴的内容或未选择目标节点")
            return
        subtree = copy.deepcopy(self._clipboard_data)
        parent = self.mind_map.get_node(self.selected_node_id)
        offset_x = parent.x + 200 - subtree.get("x", parent.x)
        offset_y = parent.y - subtree.get("y", parent.y)
        self._save_state()
        new_root = self.mind_map.insert_subtree(self.selected_node_id, subtree, offset_x, offset_y)
        self._ensure_depth_visible(new_root.id)
        self.selected_node_id = new_root.id
        self.refresh()
        self._mark_dirty()
        self.start_inline_edit(new_root.id, select_all=True)

    def quick_add_child(self, event: tk.Event | None = None) -> str | None:
        """Tab键快速添加子节点"""
        # 如果存在修饰键（Shift/Ctrl/Alt/Meta），不处理，交由其他快捷键
        if event is not None:
            state = getattr(event, "state", 0) or 0
            if state & MODIFIER_MASK:
                return None
            if event.keysym in {"ISO_Left_Tab", "Shift_L", "Shift_R"}:
                return None
        # 检查焦点是否在输入框中
        focus_widget = self.root.focus_get()
        # 如果在编辑节点，不处理Tab键
        if self._label_editor_entry is not None and self._label_editor_entry.winfo_exists():
            return None
        # 如果焦点在其他输入控件中，不处理
        if focus_widget and isinstance(focus_widget, (tk.Entry, tk.Text)):
            return None
        # 如果没有选中节点，不处理
        if self.selected_node_id is None:
            return "break"
        # 添加子节点
        result = self.add_child()
        return result or "break"

    def quick_add_sibling(self, event: tk.Event | None = None) -> str | None:
        """Enter键快速添加兄弟节点"""
        # 如果存在修饰键（Shift/Ctrl/Alt/Meta），不处理，交由其他快捷键
        if event is not None:
            state = getattr(event, "state", 0) or 0
            if state & MODIFIER_MASK:
                return None
        # 检查焦点是否在输入框中
        focus_widget = self.root.focus_get()
        # 如果在编辑节点，不处理Enter键
        if self._label_editor_entry is not None and self._label_editor_entry.winfo_exists():
            return None
        # 如果焦点在其他输入控件中，不处理
        if focus_widget and isinstance(focus_widget, (tk.Entry, tk.Text)):
            return None
        # 如果没有选中节点，不处理
        if self.selected_node_id is None:
            return "break"
        # 添加兄弟节点
        result = self.add_sibling()
        return result or "break"

    def on_zoom(self, event: tk.Event, delta: int | None = None) -> None:
        if delta is None:
            delta = event.delta
        if delta == 0:
            return
        factor = 1.1 if delta > 0 else 1 / 1.1
        # 移除最小缩放限制，允许无限缩小；最大限制保持为10.0
        new_scale = min(max(self.scale * factor, 0.01), 10.0)
        factor = new_scale / self.scale
        world_x, world_y = self.to_world(event.x, event.y)
        self.scale = new_scale
        self.offset_x = event.x - world_x * self.scale
        self.offset_y = event.y - world_y * self.scale
        self.refresh(draw_selection=False)

    def on_scroll_vertical(self, event: tk.Event, delta: int | None = None) -> None:
        """鼠标滚轮垂直滚动画布"""
        if delta is None:
            delta = event.delta
        if delta == 0:
            return

        # 向上滚动为正，向下滚动为负
        scroll_amount = 50 if delta > 0 else -50
        self.offset_y += scroll_amount
        self.refresh(draw_selection=False)

    def on_scroll_horizontal(self, event: tk.Event, delta: int | None = None) -> None:
        """Shift+滚轮水平滚动画布"""
        if delta is None:
            delta = event.delta
        if delta == 0:
            return

        # 向上滚动向左移动，向下滚动向右移动
        scroll_amount = 50 if delta > 0 else -50
        self.offset_x += scroll_amount
        self.refresh(draw_selection=False)

    def on_canvas_motion(self, event: tk.Event[tk.Canvas]) -> None:
        """鼠标移动时改变光标样式"""
        # 如果正在拖拽或resize，不改变光标
        if self.dragging_node_id is not None or self._resizing_node_id is not None:
            return

        world_x, world_y = self.to_world(event.x, event.y)
        node_id = self._find_node_at(world_x, world_y)

        if node_id is not None:
            # 检测是否在resize handle上
            handle = self._get_resize_handle(world_x, world_y, node_id)
            if handle:
                cursor = self._get_cursor_for_handle(handle)
                self.canvas.config(cursor=cursor)
            else:
                self.canvas.config(cursor="")
        else:
            self.canvas.config(cursor="")

    def on_canvas_click(self, event: tk.Event[tk.Canvas]) -> str:
        world_x, world_y = self.to_world(event.x, event.y)
        node_id = self._find_node_at(world_x, world_y)
        self._context_menu_world = None
        self._dragged = False
                if self._association_start_id is not None:
            if node_id is None:
                self._cancel_association_mode(refresh=False)
            elif node_id == self._association_start_id:
                self._cancel_association_mode()
                return "break"
            else:
                self._save_state()
                self.mind_map.add_association(self._association_start_id, node_id)
                self.selected_node_id = node_id
                self._association_start_id = None
                self.canvas.config(cursor="")
                self._mark_dirty()
                self._ensure_node_visible(node_id)
                self.refresh()
                return "break"
        if node_id is not None:
            # 检查是否点击在折叠按钮上
            if self._is_on_collapse_button(world_x, world_y, node_id):
                self._save_state()
                self.mind_map.toggle_collapse(node_id)
                self.refresh()
                self._mark_dirty()
                return "break"  # 阻止事件传播

            self.selected_node_id = node_id
            node = self.mind_map.get_node(node_id)

            # 检查是否点击在resize handle上
            handle = self._get_resize_handle(world_x, world_y, node_id)
            if handle:
                # 开始resize
                self._resizing_node_id = node_id
                self._resize_handle = handle
                radius_x = (node.width / 2 if node.width else NODE_RADIUS_X)
                radius_y = (node.height / 2 if node.height else NODE_RADIUS_Y)
                self._resize_initial_size = (radius_x * 2, radius_y * 2)
                self._resize_initial_pos = (node.x, node.y)
                self._pre_drag_snapshot = copy.deepcopy(self.mind_map.to_dict())
            else:
                # 开始拖拽
                self.dragging_node_id = node_id
                self.drag_offset_x = node.x - world_x
                self.drag_offset_y = node.y - world_y
                self._pre_drag_snapshot = copy.deepcopy(self.mind_map.to_dict())

                # 拖拽模式：
                # - 按住Ctrl：整体移动（移动节点及其所有子节点）
                # - 不按Ctrl：只移动单个节点（拉长连接线）
                if event.state & 0x4:  # Ctrl键被按下
                    subtree_ids = self.mind_map.subtree_node_ids(node_id)
                    self._drag_initial_positions = {
                        nid: (self.mind_map.get_node(nid).x, self.mind_map.get_node(nid).y)
                        for nid in subtree_ids
                    }
                else:
                    # 只移动单个节点
                    self._drag_initial_positions = None
        else:
            # 没有点击到节点
            # 按住Shift键开始框选
            if event.state & 0x1:  # Shift键被按下
                self._selecting = True
                self._select_start_x = event.x
                self._select_start_y = event.y
                self._selected_nodes.clear()
            else:
                self.selected_node_id = None
                self._selected_nodes.clear()
            self.dragging_node_id = None
            self._resizing_node_id = None
            self._resize_handle = None
            self._pre_drag_snapshot = None
            self._drag_initial_positions = None
        self.canvas.focus_set()
        self.refresh()
        return ""  # 不阻止事件传播，允许双击事件

    def on_canvas_drag(self, event: tk.Event[tk.Canvas]) -> None:
        world_x, world_y = self.to_world(event.x, event.y)

        # 处理框选
        if self._selecting:
            # 删除旧的选择框
            if self._select_rect_id is not None:
                self.canvas.delete(self._select_rect_id)

            # 绘制新的选择框
            x1, y1 = self._select_start_x, self._select_start_y
            x2, y2 = event.x, event.y
            self._select_rect_id = self.canvas.create_rectangle(
                x1, y1, x2, y2,
                outline="#0078d4",
                width=2,
                dash=(5, 5),
                fill="#0078d4",
                stipple="gray25"
            )
            return

        # 处理resize
        if self._resizing_node_id is not None:
            node = self.mind_map.get_node(self._resizing_node_id)
            initial_width, initial_height = self._resize_initial_size
            initial_x, initial_y = self._resize_initial_pos

            # 计算鼠标相对初始位置的偏移
            delta_x = world_x - initial_x
            delta_y = world_y - initial_y

            new_width = initial_width
            new_height = initial_height
            new_x = initial_x
            new_y = initial_y

            # 根据handle类型计算新尺寸和位置
            handle = self._resize_handle
            if 'e' in handle:  # 右边
                new_width = initial_width + delta_x * 2
            if 'w' in handle:  # 左边
                new_width = initial_width - delta_x * 2
            if 's' in handle:  # 下边
                new_height = initial_height + delta_y * 2
            if 'n' in handle:  # 上边
                new_height = initial_height - delta_y * 2

            # 限制最小尺寸
            min_width = 40
            min_height = 30
            new_width = max(new_width, min_width)
            new_height = max(new_height, min_height)

            # 更新节点尺寸
            node.width = new_width
            node.height = new_height
            node.x = new_x
            node.y = new_y

            self._dragged = True
            self.refresh(draw_selection=False)
            return

        # 处理拖拽
        if self.dragging_node_id is None:
            return

        new_x = world_x + self.drag_offset_x
        new_y = world_y + self.drag_offset_y
        if self._drag_initial_positions is None:
            self.mind_map.move_node(self.dragging_node_id, new_x, new_y)
        else:
            base_x, base_y = self._drag_initial_positions[self.dragging_node_id]
            delta_x = new_x - base_x
            delta_y = new_y - base_y
            for nid, (orig_x, orig_y) in self._drag_initial_positions.items():
                self.mind_map.move_node(nid, orig_x + delta_x, orig_y + delta_y)
        self._dragged = True
        self.refresh(draw_selection=False)

    def on_canvas_double_click(self, event: tk.Event[tk.Canvas]) -> str:
        world_x, world_y = self.to_world(event.x, event.y)
        node_id = self._find_node_at(world_x, world_y)
        if node_id is None:
            # 双击空白：创建独立节点
            self._save_state()
            node = self.mind_map.create_independent_node("", world_x, world_y)
            self.selected_node_id = node.id
            self.refresh()
            self._mark_dirty()
            self.start_inline_edit(node.id, select_all=True)
            return "break"  # 阻止事件传播
        self.selected_node_id = node_id
        self.refresh()
        self.start_inline_edit(node_id, select_all=True)
        return "break"  # 阻止事件传播

    def on_canvas_release(self, event: tk.Event[tk.Canvas]) -> None:
        # 处理框选结束
        if self._selecting:
            self._selecting = False

            # 删除选择框
            if self._select_rect_id is not None:
                self.canvas.delete(self._select_rect_id)
                self._select_rect_id = None

            # 计算选择框的世界坐标范围
            x1, y1 = self._select_start_x, self._select_start_y
            x2, y2 = event.x, event.y

            # 转换为世界坐标
            wx1, wy1 = self.to_world(min(x1, x2), min(y1, y2))
            wx2, wy2 = self.to_world(max(x1, x2), max(y1, y2))

            # 找出所有在框内的节点
            self._selected_nodes.clear()
            for node in self.mind_map.nodes():
                if node.id in self._visible_node_ids:
                    # 检查节点是否在选择框内
                    if wx1 <= node.x <= wx2 and wy1 <= node.y <= wy2:
                        self._selected_nodes.add(node.id)

            # 如果只选中一个节点，设为当前选中节点
            if len(self._selected_nodes) == 1:
                self.selected_node_id = list(self._selected_nodes)[0]
                self._selected_nodes.clear()

            self.refresh()
            return

        # 处理resize结束
        if self._resizing_node_id is not None:
            if self._dragged and self._pre_drag_snapshot is not None:
                self._history.append(self._pre_drag_snapshot)
                if len(self._history) > MAX_HISTORY:
                    self._history.pop(0)
                self._redo_stack.clear()
                self._pre_drag_snapshot = None
                self._mark_dirty()
            self._resizing_node_id = None
            self._resize_handle = None
            self._resize_initial_size = None
            self._resize_initial_pos = None
            self.canvas.config(cursor="")  # 恢复光标
            return

        # 处理拖拽结束
        if self.dragging_node_id is not None and self._dragged and self._pre_drag_snapshot is not None:
            self._history.append(self._pre_drag_snapshot)
            if len(self._history) > MAX_HISTORY:
                self._history.pop(0)
            self._redo_stack.clear()
            self._pre_drag_snapshot = None
            self._mark_dirty()
        self.dragging_node_id = None
        self._drag_initial_positions = None

    def show_context_menu(self, event: tk.Event[tk.Canvas]) -> None:
        world_x, world_y = self.to_world(event.x, event.y)
        node_id = self._find_node_at(world_x, world_y)
        self._context_menu_world = (world_x, world_y)
        if node_id is not None:
            self.selected_node_id = node_id
            self.refresh(draw_selection=False)
        if self.selected_node_id is not None:
            node = self.mind_map.get_node(self.selected_node_id)
            self.context_menu.entryconfig("添加子节点", state=tk.NORMAL)
            self.context_menu.entryconfig("添加兄弟节点", state=tk.NORMAL)
            state = tk.NORMAL if node.attachment else tk.DISABLED
            self.context_menu.entryconfig("打开附件", state=state)
            self.context_menu.entryconfig("移除附件", state=state)
            self.context_menu.entryconfig("复制", state=tk.NORMAL)
            paste_state = tk.NORMAL if self._clipboard_data is not None else tk.DISABLED
            self.context_menu.entryconfig("粘贴", state=paste_state)
            self.context_menu.entryconfig("重命名", state=tk.NORMAL)
            self.context_menu.entryconfig("删除", state=tk.NORMAL)
        else:
            self.context_menu.entryconfig("添加子节点", state=tk.DISABLED)
            self.context_menu.entryconfig("添加兄弟节点", state=tk.DISABLED)
            self.context_menu.entryconfig("打开附件", state=tk.DISABLED)
            self.context_menu.entryconfig("移除附件", state=tk.DISABLED)
            self.context_menu.entryconfig("复制", state=tk.DISABLED)
            self.context_menu.entryconfig("粘贴", state=tk.DISABLED if self._clipboard_data is None else tk.NORMAL)
            self.context_menu.entryconfig("重命名", state=tk.DISABLED)
            self.context_menu.entryconfig("删除", state=tk.DISABLED)
        self.context_menu.entryconfig("创建关联线", state=tk.NORMAL if self.selected_node_id is not None else tk.DISABLED)
        self.context_menu.entryconfig("添加独立节点", state=tk.NORMAL)
        try:
            self.context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.context_menu.grab_release()

    def focus_search(self, _event: tk.Event | None = None) -> None:
        self._search_entry.focus_set()

    def set_color(self, color: str) -> None:
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请选择一个节点")
            return
        self._save_state()
        self.mind_map.update_color(self.selected_node_id, color)
        self.refresh()
        self._update_default_style(border_color=color)
        self._mark_dirty()

    def set_fill_color(self, color: str) -> None:
        """设置节点填充颜色"""
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请选择一个节点")
            return
        self._save_state()
        node = self.mind_map.get_node(self.selected_node_id)
        node.fill_color = color
        self.refresh()
        self._update_default_style(fill_color=color)
        self._mark_dirty()

    def choose_fill_color(self) -> None:
        """打开颜色选择对话框选择填充颜色"""
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请选择一个节点")
            return
        node = self.mind_map.get_node(self.selected_node_id)
        initial = node.fill_color if node.fill_color else "#ffffff"
        color = colorchooser.askcolor(color=initial, title="选择填充颜色")
        if color and color[1]:
            self.set_fill_color(color[1])

    def update_border_style(self) -> None:
        """更新边框样式"""
        if self.selected_node_id is None:
            return
        self._save_state()
        node = self.mind_map.get_node(self.selected_node_id)
        node.border_style = self.border_style_var.get()
        self._update_default_style(border_style=node.border_style)
        self.auto_layout(save_state=False)
        self._mark_dirty()
        self._request_layout_after_style_change()

    def update_border_width(self) -> None:
        """更新边框宽度"""
        if self.selected_node_id is None:
            return
        self._save_state()
        width = self.border_width_var.get()
        self.border_width_label.config(text=str(width))
        node = self.mind_map.get_node(self.selected_node_id)
        node.border_width = width
        self._update_default_style(border_width=width)
        self.auto_layout(save_state=False)
        self._mark_dirty()
        self._request_layout_after_style_change()

    def update_corner_radius(self) -> None:
        """更新圆角半径"""
        if self.selected_node_id is None:
            return
        self._save_state()
        radius = self.corner_radius_var.get()
        self.corner_radius_label.config(text=str(radius))
        node = self.mind_map.get_node(self.selected_node_id)
        node.corner_radius = radius
        self._update_default_style(corner_radius=radius)
        self.auto_layout(save_state=False)
        self._mark_dirty()
        self._request_layout_after_style_change()

    def reset_node_to_auto_size(self) -> None:
        """重置节点为自动大小（根据文本内容自动计算）"""
        if self.selected_node_id is None:
            return
        self._save_state()
        node = self.mind_map.get_node(self.selected_node_id)
        # 将width和height设置为None，触发自动计算
        node.width = None
        node.height = None
        # 更新状态标签
        self.auto_size_status.config(
            text="✓ 自动适配文本大小",
            fg="#059669"
        )
        # 触发自动布局以调整间距
        self.refresh()
        self._request_layout_after_style_change()
        self._mark_dirty()

    def update_font_size(self) -> None:
        """更新字体大小"""
        if self.selected_node_id is None:
            return
        self._save_state()
        size = self.font_size_var.get()
        self.font_size_label.config(text=str(size))
        node = self.mind_map.get_node(self.selected_node_id)
        node.font_size = size
        self.refresh()
        self._update_default_style(font_size=size)
        self._request_layout_after_style_change()
        self._mark_dirty()

    def update_font_family(self) -> None:
        """更新字体名称"""
        if self.selected_node_id is None:
            return
        self._save_state()
        font_family = self.font_family_var.get()
        node = self.mind_map.get_node(self.selected_node_id)
        node.font_family = font_family
        self.refresh()
        self._update_default_style(font_family=font_family)
        self._request_layout_after_style_change()
        self._mark_dirty()

    def select_font_color(self) -> None:
        """选择字体颜色"""
        if self.selected_node_id is None:
            messagebox.showinfo("提示", "请先选择一个节点")
            return
        node = self.mind_map.get_node(self.selected_node_id)
        current_color = node.font_color if hasattr(node, 'font_color') else "#000000"
        color = colorchooser.askcolor(initialcolor=current_color, title="选择字体颜色")
        if color[1]:
            self._save_state()
            node.font_color = color[1]
            self.font_color_preview.config(fg=color[1])
            self.refresh()
            self._update_default_style(font_color=color[1])
            self._mark_dirty()

    def update_font_style(self) -> None:
        """更新字体样式"""
        if self.selected_node_id is None:
            return
        self._save_state()
        node = self.mind_map.get_node(self.selected_node_id)
        node.font_bold = self.font_bold_var.get()
        node.font_italic = self.font_italic_var.get()
        node.font_underline = self.font_underline_var.get()
        node.font_strikethrough = self.font_strikethrough_var.get()
        self.refresh()
        self._update_default_style(
            font_bold=node.font_bold,
            font_italic=node.font_italic,
            font_underline=node.font_underline,
            font_strikethrough=node.font_strikethrough,
        )
        self._request_layout_after_style_change()
        self._mark_dirty()

    def update_branch_style(self) -> None:
        """更新分支样式"""
        if self.selected_node_id is None:
            return
        self._save_state()
        node = self.mind_map.get_node(self.selected_node_id)
        node.branch_style = self.branch_style_var.get()
        self.refresh()
        self._update_default_style(branch_style=node.branch_style)
        self._mark_dirty()

    def _update_style_controls(self, node) -> None:
        """根据选中节点的样式更新UI控件状态"""
        # 更新边框样式
        self.border_style_var.set(node.border_style)

        # 更新边框宽度
        self.border_width_var.set(node.border_width)
        self.border_width_label.config(text=str(node.border_width))

        # 更新圆角半径
        self.corner_radius_var.set(node.corner_radius)
        self.corner_radius_label.config(text=str(node.corner_radius))

        # 更新字体名称
        font_family = node.font_family if hasattr(node, 'font_family') else "Arial"
        self.font_family_var.set(font_family)

        # 更新字体颜色
        font_color = node.font_color if hasattr(node, 'font_color') else "#000000"
        self.font_color_preview.config(fg=font_color)

        # 更新字体大小
        self.font_size_var.set(node.font_size)
        self.font_size_label.config(text=str(node.font_size))

        # 更新字体样式
        self.font_bold_var.set(node.font_bold)
        self.font_italic_var.set(node.font_italic)
        self.font_underline_var.set(node.font_underline)
        self.font_strikethrough_var.set(node.font_strikethrough)

        # 更新分支样式
        branch_style = node.branch_style if hasattr(node, 'branch_style') else "curve"
        self.branch_style_var.set(branch_style)

    def on_note_focus_out(self, _event: tk.Event | None = None) -> None:
        if self._updating_note or self.selected_node_id is None:
            return
        note = self.note_text.get("1.0", tk.END).rstrip()
        node = self.mind_map.get_node(self.selected_node_id)
        if note == node.note:
            return
        self._save_state()
        self.mind_map.update_note(self.selected_node_id, note)
        self.refresh(draw_selection=False)
        self._mark_dirty()

    def undo(self, _event: tk.Event | None = None) -> None:
        if not self._history:
            return
        self._cancel_association_mode(refresh=False)
        self._redo_stack.append(copy.deepcopy(self.mind_map.to_dict()))
        state = self._history.pop()
        self.mind_map = MindMap.from_dict(copy.deepcopy(state))
        self.selected_node_id = self.mind_map.root_id
        self.refresh()
        self._mark_dirty()

    def redo(self, _event: tk.Event | None = None) -> None:
        if not self._redo_stack:
            return
        self._cancel_association_mode(refresh=False)
        self._history.append(copy.deepcopy(self.mind_map.to_dict()))
        state = self._redo_stack.pop()
        self.mind_map = MindMap.from_dict(copy.deepcopy(state))
        self.selected_node_id = self.mind_map.root_id
        self.refresh()
        self._mark_dirty()

    def new_map(self, _event: tk.Event | None = None) -> None:
        if self.mind_map.nodes() and not messagebox.askyesno("确认", "确定要新建并丢失当前更改吗？"):
            return
        self._cancel_association_mode(refresh=False)
        self.mind_map = MindMap()
        self._apply_saved_node_style()

        # 应用默认设置
        self.mind_map.background_type = self.default_settings["background_type"]
        self.mind_map.background = self.default_settings["background"]
        self.mind_map.background_image = self.default_settings["background_image"]
        self.mind_map.background_gradient = self.default_settings["background_gradient"]
        self.mind_map.background_pattern = self.default_settings["background_pattern"]
        self.mind_map.layout_type = self.default_settings["layout_type"]

        self.selected_node_id = None
        self._history.clear()
        self._redo_stack.clear()
        self._ensure_root()
        self.current_file_path = None
        self._dirty = False
        self._cancel_autosave()
        self._update_window_title()

    def auto_layout(
        self,
        _event: tk.Event | None = None,
        *,
        save_state: bool = True,
        preserve_view: bool = True,
        ensure_visible: int | None = None,
    ) -> None:
        """根据当前布局类型自动排版"""
        if self.mind_map.root_id is None:
            return
        if self._pending_layout_after_id is not None:
            self.root.after_cancel(self._pending_layout_after_id)
            self._pending_layout_after_id = None
        if save_state:
            self._save_state()
        if ensure_visible is None:
            ensure_visible = self.selected_node_id
        center_point: tuple[float, float] | None = None
        if preserve_view:
            canvas_width = max(self.canvas.winfo_width(), 1)
            canvas_height = max(self.canvas.winfo_height(), 1)
            center_point = self.to_world(canvas_width / 2, canvas_height / 2)
        layout_type = self.mind_map.layout_type
        if layout_type == "logic_right":
            self._layout_logic_right()
        elif layout_type == "logic_left":
            self._layout_logic_left()
        elif layout_type == "logic_both":
            self._layout_logic_both()
        elif layout_type == "org_chart":
            self._layout_org_chart()
        elif layout_type == "timeline":
            self._layout_timeline()
        elif layout_type == "fishbone":
            self._layout_fishbone()
        else:
            self._layout_logic_right()  # 默认使用右侧布局

        if preserve_view and center_point is not None:
            self._set_view_center(*center_point)
        else:
            focus_id = ensure_visible or self.selected_node_id or self.mind_map.root_id
            if focus_id is not None:
                self._center_on_node(focus_id)
        self.refresh()
        if ensure_visible is not None and not preserve_view:
            self._ensure_node_visible(ensure_visible)
        self._mark_dirty()

    def _layout_logic_right(self) -> None:
        """逻辑图 - 右侧分布（每层左端严格对齐，层间距=前层末尾到本层前端）"""
        # 层间距配置：前一层末尾到本层前端的固定间隙
        layer_gap = 80 if self._compact_mode else 120  # 层与层之间的固定间隙
        min_v_gap = 20 if self._compact_mode else 30   # 垂直最小间隙
        start_offset = 60 if self._compact_mode else 100  # 起始偏移

        # 第一遍：收集每一层的最大宽度
        layer_max_width: dict[int, float] = {}

        def collect_widths(node_id: int, depth: int) -> None:
            """收集每一层的最大节点宽度"""
            node = self.mind_map.get_node(node_id)
            node_width, _ = self._get_node_size(node)

            # 更新该层的最大宽度
            if depth not in layer_max_width:
                layer_max_width[depth] = node_width
            else:
                layer_max_width[depth] = max(layer_max_width[depth], node_width)

            # 递归处理子节点
            for child_id in node.children:
                collect_widths(child_id, depth + 1)

        # 收集宽度
        collect_widths(self.mind_map.root_id, 0)

        # 计算每一层的左边缘位置（确保层间距=前层末尾到本层前端）
        layer_left_edge: dict[int, float] = {}
        layer_left_edge[0] = 240  # 根节点层起始位置

        # 从第1层开始计算
        max_depth = max(layer_max_width.keys()) if layer_max_width else 0
        for depth in range(1, max_depth + 1):
            # 前一层的最大宽度
            prev_max_width = layer_max_width.get(depth - 1, 0)
            # 前一层的右边界 = 前一层左边缘 + 前一层最大宽度
            prev_right_edge = layer_left_edge[depth - 1] + prev_max_width
            # 当前层左边缘 = 前一层右边界 + 固定间隙
            # 这样确保：层间距 = 前层末尾到本层前端的距离
            layer_left_edge[depth] = prev_right_edge + layer_gap

        # 第二遍：实际布局
        def layout(node_id: int, depth: int, y_offset: float) -> float:
            node = self.mind_map.get_node(node_id)

            # 获取节点实际大小
            node_width, node_height = self._get_node_size(node)

            # 水平位置：使用预计算的左边缘
            left_edge = layer_left_edge.get(depth, 240)

            # 节点中心位置 = 左边缘 + 节点宽度的一半
            x_position = left_edge + node_width / 2

            children = node.children
            if not children:
                # 叶子节点
                node.x = x_position
                node.y = y_offset
                return y_offset + node_height + min_v_gap

            # 有子节点：先布局所有子节点
            start_y = y_offset
            for child_id in children:
                y_offset = layout(child_id, depth + 1, y_offset)

            # 父节点位于第一个和最后一个子节点的中心
            end_y = y_offset - min_v_gap
            node.x = x_position
            node.y = (start_y + end_y) / 2

            # 确保父节点下方有足够空间
            parent_bottom = node.y + node_height / 2
            if parent_bottom > end_y:
                return parent_bottom + min_v_gap

            return y_offset

        layout(self.mind_map.root_id, 0, start_offset)

    def _layout_logic_left(self) -> None:
        """逻辑图 - 左侧分布（每层右端严格对齐，层间距=前层末尾到本层前端）"""
        # 层间距配置：前一层末尾到本层前端的固定间隙
        layer_gap = 80 if self._compact_mode else 120  # 层与层之间的固定间隙
        min_v_gap = 20 if self._compact_mode else 30   # 垂直最小间隙
        start_offset = 60 if self._compact_mode else 100  # 起始偏移

        # 第一遍：收集每一层的最大宽度
        layer_max_width: dict[int, float] = {}

        def collect_widths(node_id: int, depth: int) -> None:
            """收集每一层的最大节点宽度"""
            node = self.mind_map.get_node(node_id)
            node_width, _ = self._get_node_size(node)

            # 更新该层的最大宽度
            if depth not in layer_max_width:
                layer_max_width[depth] = node_width
            else:
                layer_max_width[depth] = max(layer_max_width[depth], node_width)

            # 递归处理子节点
            for child_id in node.children:
                collect_widths(child_id, depth + 1)

        # 收集宽度
        collect_widths(self.mind_map.root_id, 0)

        # 计算每一层的右边缘位置（确保层间距=前层末尾到本层前端）
        layer_right_edge: dict[int, float] = {}
        layer_right_edge[0] = 1000  # 根节点层起始位置

        # 从第1层开始计算
        max_depth = max(layer_max_width.keys()) if layer_max_width else 0
        for depth in range(1, max_depth + 1):
            # 前一层的最大宽度
            prev_max_width = layer_max_width.get(depth - 1, 0)
            # 前一层的左边界 = 前一层右边缘 - 前一层最大宽度
            prev_left_edge = layer_right_edge[depth - 1] - prev_max_width
            # 当前层右边缘 = 前一层左边界 - 固定间隙
            # 这样确保：层间距 = 前层末尾到本层前端的距离
            layer_right_edge[depth] = prev_left_edge - layer_gap

        # 第二遍：实际布局
        def layout(node_id: int, depth: int, y_offset: float) -> float:
            node = self.mind_map.get_node(node_id)

            # 获取节点实际大小
            node_width, node_height = self._get_node_size(node)

            # 水平位置：使用预计算的右边缘
            right_edge = layer_right_edge.get(depth, 1000)

            # 节点中心位置 = 右边缘 - 节点宽度的一半
            x_position = right_edge - node_width / 2

            children = node.children
            if not children:
                # 叶子节点
                node.x = x_position
                node.y = y_offset
                return y_offset + node_height + min_v_gap

            # 有子节点：先布局所有子节点
            start_y = y_offset
            for child_id in children:
                y_offset = layout(child_id, depth + 1, y_offset)

            # 父节点位于第一个和最后一个子节点的中心
            end_y = y_offset - min_v_gap
            node.x = x_position
            node.y = (start_y + end_y) / 2

            # 确保父节点下方有足够空间
            parent_bottom = node.y + node_height / 2
            if parent_bottom > end_y:
                return parent_bottom + min_v_gap

            return y_offset

        layout(self.mind_map.root_id, 0, start_offset)

    def _layout_logic_both(self) -> None:
        """逻辑图 - 左右分布（经典思维导图）"""
        # 根据compact_mode调整间距（60%）
        h_spacing = 144 if self._compact_mode else 240  # 水平间距
        v_spacing = 84 if self._compact_mode else 140   # 垂直间距
        start_offset = 96 if self._compact_mode else 160  # 起始偏移

        root = self.mind_map.get_node(self.mind_map.root_id)
        root.x = 600
        root.y = 400

        children = root.children
        if not children:
            return

        # 将子节点分为左右两组
        half = len(children) // 2
        left_children = children[:half]
        right_children = children[half:]

        def layout_side(node_ids: list[int], x_dir: int, start_y: float) -> None:
            """布局一侧的子树, x_dir: 1=右侧, -1=左侧"""
            y_offset = start_y
            for node_id in node_ids:
                y_offset = layout_subtree(node_id, 1, x_dir, y_offset)

        def layout_subtree(node_id: int, depth: int, x_dir: int, y_offset: float) -> float:
            node = self.mind_map.get_node(node_id)
            x_position = 600 + x_dir * depth * h_spacing
            children = node.children
            if not children:
                node.x = x_position
                node.y = y_offset
                return y_offset + v_spacing
            start_y = y_offset
            for child_id in children:
                y_offset = layout_subtree(child_id, depth + 1, x_dir, y_offset)
            end_y = y_offset - v_spacing
            node.x = x_position
            node.y = (start_y + end_y) / 2
            return y_offset

        # 布局右侧
        layout_side(right_children, 1, start_offset)
        # 布局左侧
        layout_side(left_children, -1, start_offset)

    def _layout_org_chart(self) -> None:
        """组织结构图 - 上下树形"""
        # 根据compact_mode调整间距（60%）
        v_spacing = 96 if self._compact_mode else 160   # 垂直间距
        h_spacing = 120 if self._compact_mode else 200  # 水平间距（最小节点宽度）
        start_offset = 96 if self._compact_mode else 160  # 起始偏移

        def layout(node_id: int, depth: int, x_offset: float) -> tuple[float, float]:
            """返回 (子树宽度, 子树中心x坐标)"""
            node = self.mind_map.get_node(node_id)
            node.y = start_offset + depth * v_spacing
            children = node.children

            if not children:
                node.x = x_offset
                return h_spacing, x_offset

            # 递归布局所有子节点
            child_positions = []
            total_width = 0
            for child_id in children:
                child_width, child_center = layout(child_id, depth + 1, x_offset + total_width)
                child_positions.append((child_center, child_width))
                total_width += child_width

            # 父节点居中
            if child_positions:
                first_center = child_positions[0][0]
                last_center = child_positions[-1][0]
                node.x = (first_center + last_center) / 2
            else:
                node.x = x_offset

            return total_width, node.x

        layout(self.mind_map.root_id, 0, h_spacing)

    def _layout_timeline(self) -> None:
        """时间轴 - 水平线性布局"""
        # 根据compact_mode调整间距（60%）
        h_spacing = 144 if self._compact_mode else 240  # 水平间距
        v_offset = 72 if self._compact_mode else 120    # 垂直偏移
        start_offset = 120 if self._compact_mode else 200  # 起始偏移

        def collect_nodes(node_id: int, nodes: list[int]) -> None:
            nodes.append(node_id)
            node = self.mind_map.get_node(node_id)
            for child_id in node.children:
                collect_nodes(child_id, nodes)

        all_nodes = []
        collect_nodes(self.mind_map.root_id, all_nodes)

        # 横向排列所有节点
        y_base = 400
        for i, node_id in enumerate(all_nodes):
            node = self.mind_map.get_node(node_id)
            node.x = start_offset + i * h_spacing
            # 根节点在中线，子节点交替上下
            if node_id == self.mind_map.root_id:
                node.y = y_base
            else:
                node.y = y_base + (v_offset if i % 2 == 0 else -v_offset)

    def _layout_fishbone(self) -> None:
        """鱼骨图（Ishikawa diagram）"""
        # 根据compact_mode调整间距（60%）
        h_spacing = 120 if self._compact_mode else 200  # 水平间距（主干）
        v_offset = 90 if self._compact_mode else 150    # 垂直偏移（主分支）
        h_grandchild = 72 if self._compact_mode else 120  # 水平间距（孙节点）
        v_grandchild = 60 if self._compact_mode else 100  # 垂直偏移（孙节点）
        start_offset = 120 if self._compact_mode else 200  # 起始偏移

        root = self.mind_map.get_node(self.mind_map.root_id)
        root.x = 900  # 鱼头在右侧
        root.y = 400

        children = root.children
        if not children:
            return

        # 主干线从左到右
        spine_y = 400

        # 将子节点分配到上下两侧
        for i, child_id in enumerate(children):
            child = self.mind_map.get_node(child_id)
            is_top = i % 2 == 0

            # 子节点沿主干线分布
            x_pos = start_offset + (i // 2) * h_spacing
            y_pos = spine_y + (v_offset if is_top else -v_offset)

            child.x = x_pos
            child.y = y_pos

            # 布局孙节点
            for j, grandchild_id in enumerate(child.children):
                grandchild = self.mind_map.get_node(grandchild_id)
                grandchild.x = x_pos + (j - len(child.children) / 2) * h_grandchild
                grandchild.y = y_pos + (v_grandchild if is_top else -v_grandchild)

    def set_layout(self, layout_type: str) -> None:
        """设置布局类型并重新排版"""
        self._save_state()
        self.mind_map.set_layout_type(layout_type)
        target_id = self.selected_node_id or self.mind_map.root_id
        self.auto_layout(save_state=False, preserve_view=True, ensure_visible=target_id)
        self._mark_dirty()

    def apply_theme(self, theme_name: str) -> None:
        """应用主题方案"""
        if theme_name not in THEMES:
            return

        self._save_state()
        theme = THEMES[theme_name]

        # 设置背景颜色
        self.mind_map.set_background(theme["background"])
        self.mind_map.set_theme(theme_name)

        # 为所有节点应用主题颜色
        depths = self._compute_depths()
        for node in self.mind_map.nodes():
            # 根据深度循环使用颜色
            depth = depths.get(node.id, 0)
            color_index = depth % len(theme["node_colors"])
            self.mind_map.update_color(node.id, theme["node_colors"][color_index])

        self.refresh()
        self._mark_dirty()

    def choose_custom_color(self) -> None:
        initial = "#ffffff"
        if self.selected_node_id is not None:
            node = self.mind_map.get_node(self.selected_node_id)
            initial = node.color or initial
        color = colorchooser.askcolor(color=initial, title="选择颜色")
        if color and color[1]:
            self.set_color(color[1])

    def change_background(self) -> None:
        color = colorchooser.askcolor(color=self.mind_map.background, title="选择背景颜色")
        if not color or not color[1]:
            return
        self._save_state()
        self.mind_map.background_type = "color"
        self.mind_map.set_background(color[1])
        self.refresh()
        self._mark_dirty()

    def change_background_image(self) -> None:
        """设置背景图片"""
        file_path = filedialog.askopenfilename(
            title="选择背景图片",
            filetypes=[("图片文件", "*.png *.jpg *.jpeg *.gif *.bmp"), ("所有文件", "*.*")]
        )
        if not file_path:
            return
        self._save_state()
        self.mind_map.background_type = "image"
        self.mind_map.background_image = file_path
        self.refresh()
        self._mark_dirty()

    def remove_background_image(self) -> None:
        """移除背景图片，恢复纯色"""
        self._save_state()
        self.mind_map.background_type = "color"
        self.mind_map.background_image = None
        self.refresh()
        self._mark_dirty()

    def set_background_gradient(self) -> None:
        """设置渐变背景"""
        # 创建渐变设置对话框
        dialog = tk.Toplevel(self.root)
        dialog.title("设置渐变背景")
        dialog.geometry("400x300")
        dialog.transient(self.root)
        dialog.grab_set()

        # 起始颜色
        start_color = tk.StringVar(value="#ffffff")
        tk.Label(dialog, text="起始颜色:").pack(pady=(20, 5))
        start_frame = tk.Frame(dialog)
        start_frame.pack()
        tk.Entry(start_frame, textvariable=start_color, width=15).pack(side=tk.LEFT, padx=5)
        tk.Button(start_frame, text="选择颜色", command=lambda: self._pick_color(start_color)).pack(side=tk.LEFT)

        # 结束颜色
        end_color = tk.StringVar(value="#000000")
        tk.Label(dialog, text="结束颜色:").pack(pady=(20, 5))
        end_frame = tk.Frame(dialog)
        end_frame.pack()
        tk.Entry(end_frame, textvariable=end_color, width=15).pack(side=tk.LEFT, padx=5)
        tk.Button(end_frame, text="选择颜色", command=lambda: self._pick_color(end_color)).pack(side=tk.LEFT)

        # 方向选择
        direction = tk.StringVar(value="vertical")
        tk.Label(dialog, text="渐变方向:").pack(pady=(20, 5))
        tk.Radiobutton(dialog, text="垂直", variable=direction, value="vertical").pack()
        tk.Radiobutton(dialog, text="水平", variable=direction, value="horizontal").pack()
        tk.Radiobutton(dialog, text="对角线（左上到右下）", variable=direction, value="diagonal").pack()

        # 确认按钮
        def apply_gradient():
            self._save_state()
            self.mind_map.background_type = "gradient"
            self.mind_map.background_gradient = {
                "start": start_color.get(),
                "end": end_color.get(),
                "direction": direction.get()
            }
            self.refresh()
            self._mark_dirty()
            dialog.destroy()

        tk.Button(dialog, text="应用", command=apply_gradient, bg="#4CAF50", fg="white", padx=20, pady=5).pack(pady=20)

    def _pick_color(self, color_var: tk.StringVar) -> None:
        """颜色选择辅助方法"""
        color = colorchooser.askcolor(color=color_var.get(), title="选择颜色")
        if color and color[1]:
            color_var.set(color[1])

    def set_background_pattern(self) -> None:
        """设置纹理背景"""
        # 创建纹理选择对话框
        dialog = tk.Toplevel(self.root)
        dialog.title("设置纹理背景")
        dialog.geometry("350x350")
        dialog.transient(self.root)
        dialog.grab_set()

        tk.Label(dialog, text="选择纹理类型:", font=("Helvetica", 12, "bold")).pack(pady=20)

        pattern_type = tk.StringVar(value="grid")
        patterns = [
            ("网格", "grid"),
            ("圆点", "dots"),
            ("横线", "lines_h"),
            ("竖线", "lines_v"),
            ("六边形", "hexagon")
        ]

        for label, value in patterns:
            tk.Radiobutton(dialog, text=label, variable=pattern_type, value=value, font=("Helvetica", 11)).pack(pady=5)

        # 背景颜色选择
        bg_color = tk.StringVar(value="#f2f3f5")
        tk.Label(dialog, text="背景颜色:", font=("Helvetica", 10)).pack(pady=(20, 5))
        color_frame = tk.Frame(dialog)
        color_frame.pack()
        tk.Entry(color_frame, textvariable=bg_color, width=12).pack(side=tk.LEFT, padx=5)
        tk.Button(color_frame, text="选择", command=lambda: self._pick_color(bg_color)).pack(side=tk.LEFT)

        # 确认按钮
        def apply_pattern():
            self._save_state()
            self.mind_map.background_type = "pattern"
            self.mind_map.background_pattern = pattern_type.get()
            self.mind_map.background = bg_color.get()  # 使用背景色作为基础色
            self.refresh()
            self._mark_dirty()
            dialog.destroy()

        tk.Button(dialog, text="应用", command=apply_pattern, bg="#2196F3", fg="white", padx=20, pady=5).pack(pady=20)

    def save_current_as_default_background(self) -> None:
        """将当前背景设置为默认"""
        self.default_settings["background_type"] = self.mind_map.background_type
        self.default_settings["background"] = self.mind_map.background
        self.default_settings["background_image"] = self.mind_map.background_image
        self.default_settings["background_gradient"] = self.mind_map.background_gradient
        self.default_settings["background_pattern"] = self.mind_map.background_pattern
        self._save_defaults()
        messagebox.showinfo("成功", "当前背景已设置为默认背景")

    def save_current_as_default_layout(self) -> None:
        """将当前布局设置为默认"""
        self.default_settings["layout_type"] = self.mind_map.layout_type
        self._save_defaults()
        messagebox.showinfo("成功", f"当前布局（{self.mind_map.layout_type}）已设置为默认布局")

    def _create_gradient_image(self, width: int, height: int, gradient_config: dict) -> Image.Image:
        """创建渐变图片"""
        start_color = gradient_config.get("start", "#ffffff")
        end_color = gradient_config.get("end", "#000000")
        direction = gradient_config.get("direction", "vertical")

        # 解析颜色
        def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
            hex_color = hex_color.lstrip("#")
            return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

        start_rgb = hex_to_rgb(start_color)
        end_rgb = hex_to_rgb(end_color)

        # 创建渐变图片
        img = Image.new("RGB", (width, height))
        pixels = img.load()

        for y in range(height):
            for x in range(width):
                if direction == "vertical":
                    ratio = y / max(height - 1, 1)
                elif direction == "horizontal":
                    ratio = x / max(width - 1, 1)
                else:  # diagonal
                    ratio = (x + y) / max(width + height - 2, 1)

                r = int(start_rgb[0] + (end_rgb[0] - start_rgb[0]) * ratio)
                g = int(start_rgb[1] + (end_rgb[1] - start_rgb[1]) * ratio)
                b = int(start_rgb[2] + (end_rgb[2] - start_rgb[2]) * ratio)
                pixels[x, y] = (r, g, b)

        return img

    def _draw_pattern(self, width: int, height: int, pattern_type: str) -> None:
        """绘制纹理图案"""
        pattern_color = "#d0d0d0"  # 纹理颜色

        if pattern_type == "grid":
            # 网格纹理
            spacing = 40
            for i in range(0, width, spacing):
                self.canvas.create_line(i, 0, i, height, fill=pattern_color, width=1, tags="background")
            for i in range(0, height, spacing):
                self.canvas.create_line(0, i, width, i, fill=pattern_color, width=1, tags="background")

        elif pattern_type == "dots":
            # 圆点纹理
            spacing = 30
            radius = 2
            for y in range(0, height, spacing):
                for x in range(0, width, spacing):
                    self.canvas.create_oval(
                        x - radius, y - radius, x + radius, y + radius,
                        fill=pattern_color, outline="", tags="background"
                    )

        elif pattern_type == "lines_h":
            # 横线纹理
            spacing = 20
            for i in range(0, height, spacing):
                self.canvas.create_line(0, i, width, i, fill=pattern_color, width=1, tags="background")

        elif pattern_type == "lines_v":
            # 竖线纹理
            spacing = 20
            for i in range(0, width, spacing):
                self.canvas.create_line(i, 0, i, height, fill=pattern_color, width=1, tags="background")

        elif pattern_type == "hexagon":
            # 六边形纹理（简化版，使用小圆圈模拟）
            spacing = 35
            radius = 3
            for row_idx, y in enumerate(range(0, height + spacing, spacing)):
                offset = (spacing // 2) if row_idx % 2 == 1 else 0
                for x in range(-spacing + offset, width + spacing, spacing):
                    if 0 <= x < width and 0 <= y < height:
                        self.canvas.create_oval(
                            x - radius, y - radius, x + radius, y + radius,
                            fill=pattern_color, outline="", tags="background"
                        )

    def prompt_depth_limit(self) -> None:
        if self.mind_map.root_id is None:
            return
        depths = self._compute_depths()
        max_depth = max(depths.values(), default=0)
        kwargs: dict[str, int] = {"minvalue": 0}
        if max_depth > 0:
            kwargs["maxvalue"] = max_depth
        value = simpledialog.askinteger(
            "展开层级",
            "请输入要展开的最大层级（0 表示仅根节点）：",
            parent=self.root,
            **kwargs,
        )
        if value is None:
            return
        self.set_depth_limit(value)

    def set_depth_limit(self, depth: int | None) -> None:
        if depth is not None and depth < 0:
            depth = None
        self._depth_limit = depth
        self.refresh()

    def _ensure_depth_visible(self, node_id: int) -> None:
        if self._depth_limit is None:
            return
        depths = self._compute_depths()
        node_depth = depths.get(node_id)
        if node_depth is not None and node_depth > self._depth_limit:
            self._depth_limit = node_depth

    def _compute_depths(self) -> dict[int, int]:
        depths: dict[int, int] = {}
        visited: set[int] = set()

        def traverse(start_id: int, start_depth: int) -> None:
            queue: deque[tuple[int, int]] = deque([(start_id, start_depth)])
            while queue:
                node_id, depth = queue.popleft()
                if node_id in visited:
                    continue
                if node_id not in self.mind_map._nodes:
                    continue
                visited.add(node_id)
                depths[node_id] = depth
                node = self.mind_map.get_node(node_id)
                if not node.collapsed:
                    for child_id in node.children:
                        queue.append((child_id, depth + 1))

        if self.mind_map.root_id is not None:
            traverse(self.mind_map.root_id, 0)

        # 处理独立节点或其他未访问的节点，使其也能出现在画布上
        for node in self.mind_map.nodes():
            if node.id in visited:
                continue
                        if node.parent_id is None or node.parent_id not in self.mind_map._nodes:
                traverse(node.id, 0)

        return depths

    def _render_background(self, canvas_width: int, canvas_height: int) -> None:
        """渲染背景（图片、渐变或纹理）"""
        if self.mind_map.background_type == "image" and self.mind_map.background_image and PIL_AVAILABLE:
            try:
                # 加载并调整图片大小到画布尺寸
                img = Image.open(self.mind_map.background_image)
                if canvas_width > 1 and canvas_height > 1:  # 确保画布已初始化
                    img_resized = img.resize((canvas_width, canvas_height), Image.LANCZOS)
                    self._bg_image = ImageTk.PhotoImage(img_resized)
                    self.canvas.create_image(0, 0, image=self._bg_image, anchor="nw", tags="background")
                    self.canvas.config(bg=self.mind_map.background)  # 设置后备颜色
                else:
                    self.canvas.config(bg=self.mind_map.background)
            except Exception:
                # 图片加载失败，回退到纯色背景
                self.canvas.config(bg=self.mind_map.background)
        elif self.mind_map.background_type == "gradient" and self.mind_map.background_gradient and PIL_AVAILABLE:
            try:
                # 渲染渐变背景
                if canvas_width > 1 and canvas_height > 1:
                    gradient_img = self._create_gradient_image(
                        canvas_width,
                        canvas_height,
                        self.mind_map.background_gradient
                    )
                    self._bg_image = ImageTk.PhotoImage(gradient_img)
                    self.canvas.create_image(0, 0, image=self._bg_image, anchor="nw", tags="background")
                    self.canvas.config(bg=self.mind_map.background)
                else:
                    self.canvas.config(bg=self.mind_map.background)
            except Exception:
                self.canvas.config(bg=self.mind_map.background)
        elif self.mind_map.background_type == "pattern" and self.mind_map.background_pattern:
            # 渲染纹理背景
            self.canvas.config(bg=self.mind_map.background)
            self._draw_pattern(canvas_width, canvas_height, self.mind_map.background_pattern)
        else:
            # 纯色背景
            self.canvas.config(bg=self.mind_map.background)

    def refresh(self, *, draw_selection: bool = True) -> None:
        self._clear_inline_editor()
        self.canvas.delete("all")

        # 获取画布尺寸
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        # 构建当前背景配置
        current_bg_config = {
            "type": self.mind_map.background_type,
            "background": self.mind_map.background,
            "image": self.mind_map.background_image,
            "gradient": self.mind_map.background_gradient,
            "pattern": self.mind_map.background_pattern,
        }

        # 检查是否需要重新渲染背景
        bg_changed = (self._cached_bg_config != current_bg_config or
                      self._cached_bg_size != (canvas_width, canvas_height))

        if bg_changed:
            # 背景已改变，需要重新渲染
            self._render_background(canvas_width, canvas_height)
            # 更新缓存
            self._cached_bg_config = current_bg_config.copy()
            self._cached_bg_size = (canvas_width, canvas_height)
        else:
            # 使用缓存的背景
            if self.mind_map.background_type in ("image", "gradient") and self._bg_image:
                self.canvas.create_image(0, 0, image=self._bg_image, anchor="nw", tags="background")
            elif self.mind_map.background_type == "pattern" and self.mind_map.background_pattern:
                self._draw_pattern(canvas_width, canvas_height, self.mind_map.background_pattern)
            self.canvas.config(bg=self.mind_map.background)

        depths = self._compute_depths()
        if self._depth_limit is None:
            visible_ids = set(depths.keys())
        else:
            visible_ids = {node_id for node_id, depth in depths.items() if depth <= self._depth_limit}
            if self.mind_map.root_id is not None:
                visible_ids.add(self.mind_map.root_id)
        self._visible_node_ids = visible_ids
        if self.selected_node_id is not None and self.selected_node_id not in visible_ids:
            current = self.selected_node_id
            while current is not None and current not in visible_ids:
                current_node = self.mind_map.get_node(current)
                current = current_node.parent_id
            self.selected_node_id = current

        search_text = self.search_var.get().strip().lower()
        highlighted: set[int] = set()
        if search_text:
            for node in self.mind_map.nodes():
                if search_text in node.label.lower() or search_text in node.note.lower():
                    highlighted.add(node.id)

        # 绘制连接线：连接到节点边框的中心点，并使用曲线
        for node in self.mind_map.nodes():
            if node.id not in self._visible_node_ids:
                continue
            if node.parent_id is not None and node.parent_id in self._visible_node_ids:
                parent = self.mind_map.get_node(node.parent_id)

                # 节点边框半径（世界坐标，考虑自定义尺寸）
                parent_radius_x = parent.width / 2 if parent.width else NODE_RADIUS_X
                parent_radius_y = parent.height / 2 if parent.height else NODE_RADIUS_Y
                node_radius_x = node.width / 2 if node.width else NODE_RADIUS_X
                node_radius_y = node.height / 2 if node.height else NODE_RADIUS_Y

                # 判断子节点在父节点的哪一侧
                if node.x < parent.x:
                    # 子节点在左侧
                    px = parent.x - parent_radius_x  # 父节点左边框中心
                    cx = node.x + node_radius_x      # 子节点右边框中心
                else:
                    # 子节点在右侧
                    px = parent.x + parent_radius_x  # 父节点右边框中心
                    cx = node.x - node_radius_x      # 子节点左边框中心

                # 转换到屏幕坐标（会自动应用缩放）
                px_screen, py_screen = self.to_screen(px, parent.y)
                cx_screen, cy_screen = self.to_screen(cx, node.y)

                # 获取分支样式
                branch_style = node.branch_style if hasattr(node, 'branch_style') else "curve"

                # 根据分支样式绘制连接线
                if branch_style == "straight":
                    # 直线
                    self.canvas.create_line(
                        px_screen, py_screen,
                        cx_screen, cy_screen,
                        fill="#a0a0a0",
                        width=2
                    )
                elif branch_style == "elbow":
                    # 折线（直角）
                    mid_x = (px_screen + cx_screen) / 2
                    self.canvas.create_line(
                        px_screen, py_screen,
                        mid_x, py_screen,
                        mid_x, cy_screen,
                        cx_screen, cy_screen,
                        fill="#a0a0a0",
                        width=2
                    )
                else:
                    # 曲线（默认）
                    mid_x = (px_screen + cx_screen) / 2
                    control_offset = abs(cx_screen - px_screen) * 0.3
                    self.canvas.create_line(
                        px_screen, py_screen,
                        mid_x - control_offset, py_screen,
                        mid_x + control_offset, cy_screen,
                        cx_screen, cy_screen,
                        fill="#a0a0a0",
                        width=2,
                        smooth=True,
                        splinesteps=20
                    )

        association_color = "#6366f1"
        for assoc_id, assoc in self.mind_map.get_associations().items():
            from_id = assoc.get("from")
            to_id = assoc.get("to")
            if from_id is None or to_id is None:
                continue
            if from_id not in self._visible_node_ids or to_id not in self._visible_node_ids:
                continue
            if from_id not in self.mind_map._nodes or to_id not in self.mind_map._nodes:
                continue
            start_node = self.mind_map.get_node(from_id)
            end_node = self.mind_map.get_node(to_id)
            start_x, start_y = self._node_edge_point(start_node, end_node.x, end_node.y)
            end_x, end_y = self._node_edge_point(end_node, start_node.x, start_node.y)
            sx, sy = self.to_screen(start_x, start_y)
            ex, ey = self.to_screen(end_x, end_y)
            dx = ex - sx
            dy = ey - sy
            length = (dx * dx + dy * dy) ** 0.5 or 1.0
            offset = min(max(length * 0.2, 30), 120)
            norm_x = -dy / length
            norm_y = dx / length
            control_x = (sx + ex) / 2 + norm_x * offset
            control_y = (sy + ey) / 2 + norm_y * offset
            style = assoc.get("style", "dashed")
            dash = (8, 6) if style == "dashed" else None
            width = 2 if style != "bold" else 3
            self.canvas.create_line(
                sx,
                sy,
                control_x,
                control_y,
                ex,
                ey,
                fill=association_color,
                width=width,
                smooth=True,
                splinesteps=24,
                dash=dash,
            )
            label = assoc.get("label", "").strip()
            if label:
                self.canvas.create_text(
                    control_x,
                    control_y,
                    text=label,
                    font=("Arial", max(int(10 * self.scale), 6), "italic"),
                    fill=association_color,
                    tags=f"assoc_label_{assoc_id}",
                )

        # 绘制节点（支持自定义样式）
        for node in self.mind_map.nodes():
            if node.id not in self._visible_node_ids:
                continue
            center_x, center_y = self.to_screen(node.x, node.y)

            # 计算边框宽度（用于后续绘制）
            effective_border_width = node.border_width
            if node.border_style == "bold":
                effective_border_width = node.border_width * 2
            elif node.border_style == "none":
                effective_border_width = 0

            # 根据边框宽度调整padding（用于文本位置计算）
            border_padding = max(effective_border_width * 2, 10)

            # 使用统一的方法获取节点大小（自动计算或用户自定义）
            node_width, node_height = self._get_node_size(node)
            radius_x = node_width / 2 * self.scale
            radius_y = node_height / 2 * self.scale

            x0 = center_x - radius_x
            y0 = center_y - radius_y
            x1 = center_x + radius_x
            y1 = center_y + radius_y

            # 边框颜色：选中/框选/高亮/普通
            outline = node.color  # 使用节点的颜色属性作为边框颜色
            if node.id == self.selected_node_id:
                outline = "#ef476f"
            elif node.id in self._selected_nodes:
                outline = "#ff9500"  # 橙色表示框选
            elif node.id in highlighted:
                outline = "#118ab2"

            # 填充颜色
            fill = node.fill_color if node.fill_color else ""

            # 边框样式
            border_width = effective_border_width
            dash = None
            if node.border_style == "dashed":
                dash = (5, 5)

            # 绘制节点形状（支持圆角）
            if node.corner_radius > 0:
                self._draw_rounded_rectangle(x0, y0, x1, y1, node.corner_radius * self.scale,
                                            fill, outline, border_width, dash)
            else:
                self.canvas.create_rectangle(x0, y0, x1, y1, fill=fill, outline=outline,
                                            width=border_width, dash=dash)

            # 字体样式
            font_size = max(int(node.font_size * self.scale), 6)
            font_style = []
            if node.font_bold:
                font_style.append("bold")
            if node.font_italic:
                font_style.append("italic")
            font_family = node.font_family if hasattr(node, 'font_family') and node.font_family else "Arial"
            font_tuple = (font_family, font_size, " ".join(font_style) if font_style else "normal")

            # 字体颜色
            font_color = node.font_color if hasattr(node, 'font_color') and node.font_color else "#000000"

            # 计算文本可用宽度（考虑边框和内边距）
            # 边框宽度、圆角、内边距都会占用空间
            text_padding = border_padding + effective_border_width
            if node.corner_radius > 0:
                # 圆角会进一步减少可用空间
                text_padding += node.corner_radius * self.scale * 0.3

            text_width = max(radius_x * 2 - text_padding, 40)

            # 绘制文本
            text_id = self.canvas.create_text(
                center_x,
                center_y,
                text=node.label if node.label else " ",
                font=font_tuple,
                fill=font_color,
                width=text_width,
            )

            # 文本装饰（下划线和删除线）
            if node.font_underline or node.font_strikethrough:
                bbox = self.canvas.bbox(text_id)
                if bbox:
                    text_x0, text_y0, text_x1, text_y1 = bbox
                    if node.font_underline:
                        # 绘制下划线
                        self.canvas.create_line(text_x0, text_y1, text_x1, text_y1, fill=outline, width=1)
                    if node.font_strikethrough:
                        # 绘制删除线
                        mid_y = (text_y0 + text_y1) / 2
                        self.canvas.create_line(text_x0, mid_y, text_x1, mid_y, fill=outline, width=1)

            # 附件图标
            icon_y_offset = y1 + 14
            if node.attachment:
                self.canvas.create_text(
                    center_x,
                    icon_y_offset,
                    text="📎",
                    font=("Helvetica", max(int(12 * self.scale), 8)),
                )
                icon_y_offset += 16

            # 图标和表情
            if hasattr(node, 'icons') and node.icons:
                icons_text = " ".join(node.icons[:5])  # 最多显示5个图标
                self.canvas.create_text(
                    center_x,
                    y0 - 16,
                    text=icons_text,
                    font=("Segoe UI Emoji", max(int(14 * self.scale), 8)),
                )

            # 链接指示器
            if hasattr(node, 'hyperlink') and node.hyperlink:
                self.canvas.create_text(
                    x1 - 12,
                    y0 + 8,
                    text="🔗",
                    font=("Segoe UI Emoji", max(int(10 * self.scale), 6)),
                )

            # 标签显示
            if hasattr(node, 'tags') and node.tags:
                tags_text = " ".join(f"#{tag}" for tag in node.tags[:3])  # 最多显示3个标签
                self.canvas.create_text(
                    center_x,
                    icon_y_offset,
                    text=tags_text,
                    font=("Arial", max(int(9 * self.scale), 6)),
                    fill="#666666",
                )

            # 折叠/展开按钮（只有有子节点的节点才显示）
            if node.children:
                button_x = x1 + 2  # 节点右边框外侧
                button_y = center_y
                button_size = 10 * self.scale

                # 绘制按钮圆圈
                self.canvas.create_oval(
                    button_x - button_size,
                    button_y - button_size,
                    button_x + button_size,
                    button_y + button_size,
                    fill="#ffffff",
                    outline=outline,
                    width=2,
                )

                if node.collapsed:
                    # 显示子节点数量
                    child_count = len(node.children)
                    self.canvas.create_text(
                        button_x,
                        button_y,
                        text=str(child_count),
                        font=("Helvetica", max(int(10 * self.scale), 6), "bold"),
                        fill=outline,
                    )
                else:
                    # 显示➕
                    line_len = button_size * 0.5
                    self.canvas.create_line(
                        button_x - line_len, button_y,
                        button_x + line_len, button_y,
                        fill=outline,
                        width=2,
                    )
                    self.canvas.create_line(
                        button_x, button_y - line_len,
                        button_x, button_y + line_len,
                        fill=outline,
                        width=2,
                    )

        if self._association_start_id is not None and self._association_start_id in self._visible_node_ids:
            start_node = self.mind_map.get_node(self._association_start_id)
            center_x, center_y = self.to_screen(start_node.x, start_node.y)
            width, height = self._get_node_size(start_node)
            radius_x = width * self.scale / 2 + 10
            radius_y = height * self.scale / 2 + 10
            self.canvas.create_oval(
                center_x - radius_x,
                center_y - radius_y,
                center_x + radius_x,
                center_y + radius_y,
                outline="#6366f1",
                width=2,
                dash=(6, 4),
            )

        if self._association_start_id is not None and self._association_start_id in self._visible_node_ids:
            start_node = self.mind_map.get_node(self._association_start_id)
            center_x, center_y = self.to_screen(start_node.x, start_node.y)
            width, height = self._get_node_size(start_node)
            node_width, node_height = self._get_node_size(node)
            radius_x = node_width * self.scale / 2 + 4
            radius_y = node_height * self.scale / 2 + 4
            self.canvas.create_oval(
                center_x - radius_x,
                center_y - radius_y,
                center_x + radius_x,
                center_y + radius_y,
                outline="#6366f1",
                width=2,
                dash=(6, 4),
            )

        if draw_selection and self.selected_node_id is not None:
            node = self.mind_map.get_node(self.selected_node_id)
            if self.selected_node_id in self._visible_node_ids:
                center_x, center_y = self.to_screen(node.x, node.y)
                radius_x = NODE_RADIUS_X * self.scale
                radius_y = NODE_RADIUS_Y * self.scale
                self.canvas.create_oval(
                    center_x - radius_x - 4,
                    center_y - radius_y - 4,
                    center_x + radius_x + 4,
                    center_y + radius_y + 4,
                    outline="#118ab2",
                    width=2,
                    dash=(4, 2),
                )
            self._updating_note = True
            self.note_text.delete("1.0", tk.END)
            self.note_text.insert(tk.END, node.note)
            self._updating_note = False
            if node.attachment:
                self.attachment_var.set(f"附件：{node.attachment}")
            else:
                self.attachment_var.set("附件：无")
            # 更新样式UI控件
            self._update_style_controls(node)
        elif self.selected_node_id is not None and not draw_selection:
            node = self.mind_map.get_node(self.selected_node_id)
            self._updating_note = True
            self.note_text.delete("1.0", tk.END)
            self.note_text.insert(tk.END, node.note)
            self._updating_note = False
            if node.attachment:
                self.attachment_var.set(f"附件：{node.attachment}")
            else:
                self.attachment_var.set("附件：无")
            # 更新样式UI控件
            self._update_style_controls(node)
        else:
            self._updating_note = True
            self.note_text.delete("1.0", tk.END)
            self._updating_note = False
            self.attachment_var.set("附件：无")

    def _find_node_at(self, x: float, y: float) -> int | None:
        for node in reversed(self.mind_map.nodes()):
            if self._visible_node_ids and node.id not in self._visible_node_ids:
                continue
            if abs(node.x - x) <= NODE_RADIUS_X and abs(node.y - y) <= NODE_RADIUS_Y:
                return node.id
        return None

    def _get_resize_handle(self, x: float, y: float, node_id: int) -> str | None:
        """检测鼠标是否在节点的resize handle上

        返回值:
            'n', 's', 'e', 'w' - 四边
            'ne', 'nw', 'se', 'sw' - 四角
            None - 不在resize区域
        """
        node = self.mind_map.get_node(node_id)

        # 获取节点尺寸
        radius_x = (node.width / 2 if node.width else NODE_RADIUS_X)
        radius_y = (node.height / 2 if node.height else NODE_RADIUS_Y)

        # 计算节点边界
        left = node.x - radius_x
        right = node.x + radius_x
        top = node.y - radius_y
        bottom = node.y + radius_y

        # resize handle的检测区域大小（世界坐标）
        handle_size = 8 / self.scale  # 8像素

        # 检测是否在边缘
        at_left = abs(x - left) < handle_size
        at_right = abs(x - right) < handle_size
        at_top = abs(y - top) < handle_size
        at_bottom = abs(y - bottom) < handle_size

        # 检测是否在节点内部或边缘
        in_horizontal = left - handle_size <= x <= right + handle_size
        in_vertical = top - handle_size <= y <= bottom + handle_size

        if not (in_horizontal and in_vertical):
            return None

        # 优先检测四角
        if at_top and at_left:
            return "nw"
        elif at_top and at_right:
            return "ne"
        elif at_bottom and at_left:
            return "sw"
        elif at_bottom and at_right:
            return "se"
        # 然后检测四边
        elif at_top:
            return "n"
        elif at_bottom:
            return "s"
        elif at_left:
            return "w"
        elif at_right:
            return "e"

        return None

    def _get_cursor_for_handle(self, handle: str | None) -> str:
        """根据resize handle返回相应的光标样式"""
        if handle is None:
            return ""
        cursor_map = {
            "n": "top_side",
            "s": "bottom_side",
            "e": "right_side",
            "w": "left_side",
            "ne": "top_right_corner",
            "nw": "top_left_corner",
            "se": "bottom_right_corner",
            "sw": "bottom_left_corner",
        }
        return cursor_map.get(handle, "")

    def _is_on_collapse_button(self, x: float, y: float, node_id: int) -> bool:
        """检测鼠标是否在节点的折叠/展开按钮上"""
        node = self.mind_map.get_node(node_id)

        # 只有有子节点的节点才显示按钮
        if not node.children:
            return False

        # 获取节点尺寸
        radius_x = (node.width / 2 if node.width else NODE_RADIUS_X)

        # 按钮位置：节点右边框外侧（世界坐标）
        # 绘制时是 x1 + 2（屏幕坐标），转换回世界坐标就是 radius_x + 2/scale
        button_offset = 2 / self.scale
        button_x = node.x + radius_x + button_offset
        button_y = node.y

        # 按钮半径（世界坐标）
        button_radius = 12 / self.scale  # 稍微增大检测区域，更容易点击

        # 检测鼠标是否在按钮圆形区域内
        distance = ((x - button_x) ** 2 + (y - button_y) ** 2) ** 0.5
        return distance < button_radius

    def center_view(self, _event: tk.Event | None = None) -> None:
        """跳转至中心主题，重置视图到根节点"""
        if self.mind_map.root_id is None:
            return

        # 重置缩放和偏移
        self.scale = 1.0
        root = self.mind_map.get_node(self.mind_map.root_id)

        # 计算画布中心
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        # 设置偏移让根节点居中
        self.offset_x = canvas_width / 2 - root.x * self.scale
        self.offset_y = canvas_height / 2 - root.y * self.scale

        # 选中根节点
        self.selected_node_id = self.mind_map.root_id
        self.refresh()

    def _center_on_node(self, node_id: int) -> None:
        """将视图中心对准指定节点（不重置缩放）"""
        if node_id not in self.mind_map._nodes:
            return

        node = self.mind_map.get_node(node_id)

        # 计算画布中心
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        # 设置偏移让指定节点居中
        self.offset_x = canvas_width / 2 - node.x * self.scale
        self.offset_y = canvas_height / 2 - node.y * self.scale

    def toggle_sidebar(self, _event: tk.Event | None = None) -> None:
        """切换侧边栏显示/隐藏"""
        if self._sidebar_visible:
            # 隐藏侧边栏
            self.paned.forget(self.paned.panes()[1])
            self._sidebar_visible = False
        else:
            # 显示侧边栏
            # sidebar -> sidebar_canvas -> sidebar_wrapper
            sidebar_wrapper = self.sidebar_canvas.master
            self.paned.add(sidebar_wrapper, minsize=250, width=280)
            self._sidebar_visible = True

    def toggle_compact_layout(self, _event: tk.Event | None = None) -> None:
        """切换紧凑/宽松布局"""
        self._compact_mode = not self._compact_mode
        mode_text = "紧凑" if self._compact_mode else "宽松"
        # 重新应用布局
        self.auto_layout()
        # 简单提示，不影响操作
        self.root.title(f"{self._base_title} - {mode_text}布局")

    def on_space_press(self, event: tk.Event) -> str:
        """空格键按下，准备平移画布"""
        # 检查焦点是否在输入框中
        focus_widget = self.root.focus_get()
        if focus_widget and isinstance(focus_widget, (tk.Entry, tk.Text)):
            return "break"  # 在输入框中，让空格正常工作

        # 改变鼠标光标为手型
        self.canvas.config(cursor="hand2")
        return "break"

    def on_space_release(self, event: tk.Event) -> str:
        """空格键释放，恢复正常光标"""
        self.canvas.config(cursor="")
        self._panning = False
        return "break"

    def navigate_left(self, event: tk.Event) -> str:
        """左方向键：跳转到左侧最近的节点"""
        return self._navigate_direction("left")

    def navigate_right(self, event: tk.Event) -> str:
        """右方向键：跳转到右侧最近的节点"""
        return self._navigate_direction("right")

    def navigate_up(self, event: tk.Event) -> str:
        """上方向键：跳转到上方最近的节点"""
        return self._navigate_direction("up")

    def navigate_down(self, event: tk.Event) -> str:
        """下方向键：跳转到下方最近的节点"""
        return self._navigate_direction("down")

    def _navigate_direction(self, direction: str) -> str:
        """根据方向导航到相邻节点"""
        # 检查焦点是否在输入框中
        focus_widget = self.root.focus_get()
        if focus_widget and isinstance(focus_widget, (tk.Entry, tk.Text)):
            return ""  # 在输入框中，让方向键正常工作

        # 如果没有选中节点，选择根节点
        if self.selected_node_id is None:
            if self.mind_map.root_id:
                self.selected_node_id = self.mind_map.root_id
                self.refresh()
            return "break"

        current_node = self.mind_map.get_node(self.selected_node_id)
        current_x, current_y = current_node.x, current_node.y

        # 找到所有可见节点
        visible_nodes = [
            self.mind_map.get_node(node_id)
            for node_id in self._visible_node_ids
            if node_id != self.selected_node_id
        ]

        if not visible_nodes:
            return "break"

        # 根据方向筛选候选节点
        candidates = []

        if direction == "left":
            # 左侧节点：x < current_x
            candidates = [n for n in visible_nodes if n.x < current_x]
            # 按距离排序（优先x距离，其次y距离）
            if candidates:
                candidates.sort(key=lambda n: (current_x - n.x, abs(n.y - current_y)))

        elif direction == "right":
            # 右侧节点：x > current_x
            candidates = [n for n in visible_nodes if n.x > current_x]
            if candidates:
                candidates.sort(key=lambda n: (n.x - current_x, abs(n.y - current_y)))

        elif direction == "up":
            # 上方节点：y < current_y（屏幕坐标系，y向下增大）
            candidates = [n for n in visible_nodes if n.y < current_y]
            if candidates:
                candidates.sort(key=lambda n: (current_y - n.y, abs(n.x - current_x)))

        elif direction == "down":
            # 下方节点：y > current_y
            candidates = [n for n in visible_nodes if n.y > current_y]
            if candidates:
                candidates.sort(key=lambda n: (n.y - current_y, abs(n.x - current_x)))

        # 选择最近的节点
        if candidates:
            self.selected_node_id = candidates[0].id
            self.refresh()

            # 确保选中的节点可见（移动视图）
            self._ensure_node_visible(self.selected_node_id)

        return "break"

    def _ensure_node_visible(self, node_id: int) -> None:
        """确保指定节点在视图中可见"""
        node = self.mind_map.get_node(node_id)

        # 转换为屏幕坐标
        screen_x = self.canvas.winfo_width() / 2 + (node.x - self._center_x) * self._zoom
        screen_y = self.canvas.winfo_height() / 2 + (node.y - self._center_y) * self._zoom

        # 检查是否在视图范围内
        margin = 100  # 边距
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        # 如果节点不在视图中，移动视图
        if screen_x < margin:
            # 节点在左侧外面
            self._center_x = node.x - (margin - canvas_width / 2) / self._zoom
            self.refresh()
        elif screen_x > canvas_width - margin:
            # 节点在右侧外面
            self._center_x = node.x + (margin - canvas_width / 2) / self._zoom
            self.refresh()

        if screen_y < margin:
            # 节点在上方外面
            self._center_y = node.y - (margin - canvas_height / 2) / self._zoom
            self.refresh()
        elif screen_y > canvas_height - margin:
            # 节点在下方外面
            self._center_y = node.y + (margin - canvas_height / 2) / self._zoom
            self.refresh()

    def on_pan_start(self, event: tk.Event) -> None:
        """开始平移画布（鼠标中键）"""
        self._panning = True
        self._pan_start_x = event.x
        self._pan_start_y = event.y
        self.canvas.config(cursor="fleur")

    def on_pan_drag(self, event: tk.Event) -> None:
        """拖拽平移画布"""
        if not self._panning:
            return

        dx = event.x - self._pan_start_x
        dy = event.y - self._pan_start_y

        self.offset_x += dx
        self.offset_y += dy

        self._pan_start_x = event.x
        self._pan_start_y = event.y

        self.refresh(draw_selection=False)

    def on_pan_end(self, event: tk.Event) -> None:
        """结束平移画布"""
        self._panning = False
        self.canvas.config(cursor="")

    def show_outline_view(self) -> None:
        """显示大纲模式视图"""
        if self.mind_map.root_id is None:
            messagebox.showinfo("提示", "当前没有内容可显示")
            return

        # 创建大纲窗口
        outline_window = tk.Toplevel(self.root)
        outline_window.title("大纲模式")
        outline_window.geometry("500x600")

        # 创建框架和滚动条
        frame = tk.Frame(outline_window)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # 创建Treeview
        from tkinter import ttk
        tree = ttk.Treeview(frame, show="tree")
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 添加滚动条
        scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        tree.configure(yscrollcommand=scrollbar.set)

        # 递归构建树
        def build_tree(node_id: int, parent_item: str = "") -> None:
            node = self.mind_map.get_node(node_id)
            # 显示节点标签和备注（如果有）
            display_text = node.label
            if node.note:
                display_text += f" ({node.note[:20]}...)" if len(node.note) > 20 else f" ({node.note})"

            item = tree.insert(parent_item, tk.END, text=display_text, tags=(str(node_id),))

            # 递归添加子节点
            for child_id in node.children:
                build_tree(child_id, item)

        # 从根节点开始构建
        build_tree(self.mind_map.root_id)

        # 展开所有节点
        def expand_all(item=""):
            children = tree.get_children(item)
            for child in children:
                tree.item(child, open=True)
                expand_all(child)

        expand_all()

        # 双击节点跳转到对应节点
        def on_item_double_click(event):
            item = tree.selection()[0]
            tags = tree.item(item, "tags")
            if tags:
                node_id = int(tags[0])
                self.selected_node_id = node_id
                # 居中显示该节点
                node = self.mind_map.get_node(node_id)
                canvas_width = self.canvas.winfo_width()
                canvas_height = self.canvas.winfo_height()
                self.offset_x = canvas_width / 2 - node.x * self.scale
                self.offset_y = canvas_height / 2 - node.y * self.scale
                self.refresh()

        tree.bind("<Double-1>", on_item_double_click)

        # 添加说明
        info_label = tk.Label(
            outline_window,
            text="双击节点可在画布中定位",
            font=("Helvetica", 10),
            fg="#666666"
        )
        info_label.pack(pady=5)

    def show_statistics(self) -> None:
        """显示思维导图统计信息"""
        stats = self.mind_map.get_statistics()

        # 创建统计信息窗口
        stats_window = tk.Toplevel(self.root)
        stats_window.title("统计信息")
        stats_window.geometry("400x300")
        stats_window.transient(self.root)
        stats_window.grab_set()

        # 标题
        title_label = tk.Label(
            stats_window,
            text="思维导图统计信息",
            font=("Helvetica", 16, "bold"),
            fg="#2c3e50"
        )
        title_label.pack(pady=20)

        # 统计信息容器
        stats_frame = tk.Frame(stats_window, bg="#f5f5f5")
        stats_frame.pack(fill=tk.BOTH, expand=True, padx=30, pady=10)

        # 节点数量
        node_frame = tk.Frame(stats_frame, bg="#f5f5f5")
        node_frame.pack(fill=tk.X, pady=10)
        tk.Label(
            node_frame,
            text="节点数量:",
            font=("Helvetica", 12),
            bg="#f5f5f5",
            anchor="w"
        ).pack(side=tk.LEFT, padx=10)
        tk.Label(
            node_frame,
            text=f"{stats['total_nodes']} 个",
            font=("Helvetica", 14, "bold"),
            fg="#3498db",
            bg="#f5f5f5",
            anchor="e"
        ).pack(side=tk.RIGHT, padx=10)

        # 总字符数
        char_frame = tk.Frame(stats_frame, bg="#f5f5f5")
        char_frame.pack(fill=tk.X, pady=10)
        tk.Label(
            char_frame,
            text="总字符数:",
            font=("Helvetica", 12),
            bg="#f5f5f5",
            anchor="w"
        ).pack(side=tk.LEFT, padx=10)
        tk.Label(
            char_frame,
            text=f"{stats['total_chars']} 字符",
            font=("Helvetica", 14, "bold"),
            fg="#2ecc71",
            bg="#f5f5f5",
            anchor="e"
        ).pack(side=tk.RIGHT, padx=10)

        # 总词数
        word_frame = tk.Frame(stats_frame, bg="#f5f5f5")
        word_frame.pack(fill=tk.X, pady=10)
        tk.Label(
            word_frame,
            text="总词数:",
            font=("Helvetica", 12),
            bg="#f5f5f5",
            anchor="w"
        ).pack(side=tk.LEFT, padx=10)
        tk.Label(
            word_frame,
            text=f"{stats['total_words']} 词",
            font=("Helvetica", 14, "bold"),
            fg="#e74c3c",
            bg="#f5f5f5",
            anchor="e"
        ).pack(side=tk.RIGHT, padx=10)

        # 平均每节点字符数
        if stats['total_nodes'] > 0:
            avg_chars = stats['total_chars'] / stats['total_nodes']
            avg_frame = tk.Frame(stats_frame, bg="#f5f5f5")
            avg_frame.pack(fill=tk.X, pady=10)
            tk.Label(
                avg_frame,
                text="平均字符/节点:",
                font=("Helvetica", 12),
                bg="#f5f5f5",
                anchor="w"
            ).pack(side=tk.LEFT, padx=10)
            tk.Label(
                avg_frame,
                text=f"{avg_chars:.1f} 字符",
                font=("Helvetica", 14, "bold"),
                fg="#9b59b6",
                bg="#f5f5f5",
                anchor="e"
            ).pack(side=tk.RIGHT, padx=10)

        # 关闭按钮
        close_btn = tk.Button(
            stats_window,
            text="关闭",
            command=stats_window.destroy,
            font=("Helvetica", 11),
            bg="#34495e",
            fg="white",
            padx=30,
            pady=8
        )
        close_btn.pack(pady=20)


def run() -> None:
    root = tk.Tk()
    app = MindMapApp(root)
    root.mainloop()


if __name__ == "__main__":
    run()
