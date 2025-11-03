"""Mind map data structures and serialization utilities."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Node:
    """A single node in the mind map."""

    id: int
    label: str
    x: float
    y: float
    parent_id: Optional[int] = None
    children: List[int] = field(default_factory=list)
    color: str = "#ffffff"  # 边框颜色（向后兼容）
    note: str = ""
    attachment: Optional[str] = None

    # 新增样式属性
    fill_color: str = ""  # 填充颜色，空字符串表示透明
    border_style: str = "solid"  # solid, dashed, none, bold
    border_width: int = 2  # 边框宽度
    corner_radius: int = 0  # 圆角半径，0表示直角
    font_size: int = 12  # 字体大小
    font_family: str = "Arial"  # 字体名称
    font_color: str = "#000000"  # 字体颜色
    font_bold: bool = True  # 是否加粗
    font_italic: bool = False  # 是否斜体
    font_underline: bool = False  # 是否下划线
    font_strikethrough: bool = False  # 是否删除线
    width: Optional[float] = None  # 自定义宽度，None表示使用默认
    height: Optional[float] = None  # 自定义高度，None表示使用默认
    collapsed: bool = False  # 是否折叠子节点

    # 扩展功能属性
    hyperlink: str = ""  # 超链接URL
    latex_formula: str = ""  # LaTeX公式
    tags: List[str] = field(default_factory=list)  # 标签列表
    icons: List[str] = field(default_factory=list)  # 图标列表（图标名称或emoji）
    branch_style: str = "curve"  # 分支连接线样式：curve, straight, elbow


class MindMap:
    """Simple in-memory representation of a mind map."""

    def __init__(self) -> None:
        self._nodes: Dict[int, Node] = {}
        self._next_id = 1
        self._next_association_id = 1
        self.root_id: Optional[int] = None
        self.background: str = "#f2f3f5"
        self.layout_type: str = "logic_left"  # logic_left, logic_right, logic_both, org_chart, timeline, fishbone
        self.theme: str = "default"  # default, pure_color, black_white, red_black, hand_drawn, business, art, academic
        # 背景扩展属性
        self.background_type: str = "color"  # color, image, gradient, pattern
        self.background_image: Optional[str] = None  # 图片路径
        self.background_gradient: Optional[Dict] = None  # 渐变配置 {"start": "#color1", "end": "#color2", "direction": "vertical/horizontal"}
        self.background_pattern: Optional[str] = None  # 纹理类型: grid, dots, lines, hexagon
        # 关联线（非父子关系的连接）
        self.associations: Dict[int, Dict] = {}  # {id: {"from": node_id, "to": node_id, "label": "", "style": "dashed"}}
        # 默认样式设置
        self.default_node_style: Dict = {
            "font_family": "Arial",
            "font_size": 12,
            "font_color": "#000000",
            "font_bold": True,
            "fill_color": "",
            "border_style": "solid",
            "border_width": 2,
            "corner_radius": 0,
        }

    def create_root(self, label: str = "") -> Node:
        if self.root_id is not None:
            raise ValueError("Root node already exists")
        node = self._create_node(label, 400, 300, None)
        self.root_id = node.id
        return node

    def add_child(self, parent_id: int, label: str = "") -> Node:
        parent = self._nodes[parent_id]
        # 所有子节点都添加到左侧
        x_offset = -160
        y_offset = (len(parent.children) + 1) * 80
        node = self._create_node(label, parent.x + x_offset, parent.y + y_offset, parent_id)
        parent.children.append(node.id)
        return node

    def add_sibling(self, node_id: int, label: str = "") -> Node:
        node = self._nodes[node_id]
        if node.parent_id is None:
            raise ValueError("Root node cannot have siblings added automatically")
        return self.add_child(node.parent_id, label)

    def create_independent_node(self, label: str = "", x: float = 0, y: float = 0) -> Node:
        """创建独立节点（没有父节点的节点）"""
        node = self._create_node(label, x, y, None)
        return node

    def delete_node(self, node_id: int) -> None:
        if node_id not in self._nodes:
            return
        if node_id == self.root_id:
            raise ValueError("Cannot delete the root node")

        node = self._nodes[node_id]
        parent = self._nodes.get(node.parent_id) if node.parent_id else None
        if parent:
            parent.children = [child for child in parent.children if child != node_id]

        # Recursively delete descendants
        for child_id in list(node.children):
            self.delete_node(child_id)

        del self._nodes[node_id]

    def move_node(self, node_id: int, x: float, y: float) -> None:
        self._nodes[node_id].x = x
        self._nodes[node_id].y = y

    def subtree_node_ids(self, node_id: int) -> List[int]:
        result: List[int] = []

        def visit(current_id: int) -> None:
            result.append(current_id)
            for child_id in self._nodes[current_id].children:
                visit(child_id)

        visit(node_id)
        return result

    def rename_node(self, node_id: int, label: str) -> None:
        self._nodes[node_id].label = label

    def update_color(self, node_id: int, color: str) -> None:
        self._nodes[node_id].color = color

    def update_note(self, node_id: int, note: str) -> None:
        self._nodes[node_id].note = note

    def update_attachment(self, node_id: int, attachment: Optional[str]) -> None:
        self._nodes[node_id].attachment = attachment

    def set_background(self, color: str) -> None:
        self.background = color

    def set_layout_type(self, layout_type: str) -> None:
        self.layout_type = layout_type

    def set_theme(self, theme: str) -> None:
        self.theme = theme

    def toggle_collapse(self, node_id: int) -> None:
        """切换节点的折叠状态"""
        node = self._nodes[node_id]
        node.collapsed = not node.collapsed

    def add_association(self, from_node_id: int, to_node_id: int, label: str = "", style: str = "dashed") -> int:
        """添加关联线"""
        assoc_id = self._next_association_id
        self._next_association_id += 1
        self.associations[assoc_id] = {
            "from": from_node_id,
            "to": to_node_id,
            "label": label,
            "style": style,
        }
        return assoc_id

    def remove_association(self, assoc_id: int) -> None:
        """移除关联线"""
        if assoc_id in self.associations:
            del self.associations[assoc_id]

    def get_associations(self) -> Dict[int, Dict]:
        """获取所有关联线"""
        return self.associations

    def get_node(self, node_id: int) -> Node:
        return self._nodes[node_id]

    def nodes(self) -> List[Node]:
        return list(self._nodes.values())

    def get_statistics(self) -> Dict[str, int]:
        """获取思维导图的统计信息"""
        total_nodes = len(self._nodes)
        total_chars = 0
        total_words = 0

        for node in self._nodes.values():
            # 统计标签文字
            total_chars += len(node.label)
            if node.label.strip():
                # 简单的单词统计（按空格和标点分割）
                total_words += len(node.label.split())

            # 统计备注文字
            total_chars += len(node.note)
            if node.note.strip():
                total_words += len(node.note.split())

        return {
            "total_nodes": total_nodes,
            "total_chars": total_chars,
            "total_words": total_words,
        }

    def serialize_subtree(self, node_id: int) -> Dict:
        node = self._nodes[node_id]
        return {
            "label": node.label,
            "x": node.x,
            "y": node.y,
            "color": node.color,
            "note": node.note,
            "attachment": node.attachment,
            "children": [self.serialize_subtree(child_id) for child_id in node.children],
        }

    def insert_subtree(self, parent_id: int, subtree: Dict, offset_x: float, offset_y: float) -> Node:
        def create(data: Dict, parent: Optional[int]) -> Node:
            node = self._create_node(
                data.get("label", ""),
                data.get("x", 0.0) + offset_x,
                data.get("y", 0.0) + offset_y,
                parent,
            )
            node.color = data.get("color", "#ffffff")
            node.note = data.get("note", "")
            node.attachment = data.get("attachment")
            if parent is not None:
                self._nodes[parent].children.append(node.id)
            for child in data.get("children", []):
                create(child, node.id)
            return node

        return create(subtree, parent_id)

    def to_dict(self) -> Dict:
        return {
            "root_id": self.root_id,
            "next_id": self._next_id,
            "next_association_id": self._next_association_id,
            "background": self.background,
            "layout_type": self.layout_type,
            "theme": self.theme,
            # 背景扩展属性
            "background_type": self.background_type,
            "background_image": self.background_image,
            "background_gradient": self.background_gradient,
            "background_pattern": self.background_pattern,
            # 关联线
            "associations": self.associations,
            # 默认样式
            "default_node_style": self.default_node_style,
            "nodes": {
                node_id: {
                    "label": node.label,
                    "x": node.x,
                    "y": node.y,
                    "parent_id": node.parent_id,
                    "children": node.children,
                    "color": node.color,
                    "note": node.note,
                    "attachment": node.attachment,
                    # 样式属性
                    "fill_color": node.fill_color,
                    "border_style": node.border_style,
                    "border_width": node.border_width,
                    "corner_radius": node.corner_radius,
                    "font_size": node.font_size,
                    "font_family": node.font_family,
                    "font_color": node.font_color,
                    "font_bold": node.font_bold,
                    "font_italic": node.font_italic,
                    "font_underline": node.font_underline,
                    "font_strikethrough": node.font_strikethrough,
                    "width": node.width,
                    "height": node.height,
                    "collapsed": node.collapsed,
                    # 扩展功能属性
                    "hyperlink": node.hyperlink,
                    "latex_formula": node.latex_formula,
                    "tags": node.tags,
                    "icons": node.icons,
                    "branch_style": node.branch_style,
                }
                for node_id, node in self._nodes.items()
            },
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "MindMap":
        instance = cls()
        instance.root_id = data.get("root_id")
        instance._next_id = data.get("next_id", 1)
        instance._next_association_id = data.get("next_association_id", 1)
        instance.background = data.get("background", "#f2f3f5")
        instance.layout_type = data.get("layout_type", "logic_right")
        instance.theme = data.get("theme", "default")
        # 背景扩展属性（向后兼容）
        instance.background_type = data.get("background_type", "color")
        instance.background_image = data.get("background_image")
        instance.background_gradient = data.get("background_gradient")
        instance.background_pattern = data.get("background_pattern")
        # 关联线和默认样式
        instance.associations = data.get("associations", {})
        instance.default_node_style = data.get("default_node_style", instance.default_node_style)

        nodes: Dict[int, Node] = {}
        for node_id_str, node_data in data.get("nodes", {}).items():
            node_id = int(node_id_str)
            nodes[node_id] = Node(
                id=node_id,
                label=node_data["label"],
                x=node_data["x"],
                y=node_data["y"],
                parent_id=node_data.get("parent_id"),
                children=list(node_data.get("children", [])),
                color=node_data.get("color", "#ffffff"),
                note=node_data.get("note", ""),
                attachment=node_data.get("attachment"),
                # 样式属性（带默认值，保证向后兼容）
                fill_color=node_data.get("fill_color", ""),
                border_style=node_data.get("border_style", "solid"),
                border_width=node_data.get("border_width", 2),
                corner_radius=node_data.get("corner_radius", 0),
                font_size=node_data.get("font_size", 12),
                font_family=node_data.get("font_family", "Arial"),
                font_color=node_data.get("font_color", "#000000"),
                font_bold=node_data.get("font_bold", True),
                font_italic=node_data.get("font_italic", False),
                font_underline=node_data.get("font_underline", False),
                font_strikethrough=node_data.get("font_strikethrough", False),
                width=node_data.get("width"),
                height=node_data.get("height"),
                collapsed=node_data.get("collapsed", False),
                # 扩展功能属性
                hyperlink=node_data.get("hyperlink", ""),
                latex_formula=node_data.get("latex_formula", ""),
                tags=node_data.get("tags", []),
                icons=node_data.get("icons", []),
                branch_style=node_data.get("branch_style", "curve"),
            )

        instance._nodes = nodes
        return instance

    def _create_node(self, label: str, x: float, y: float, parent_id: Optional[int]) -> Node:
        node_id = self._next_id
        self._next_id += 1
        node = Node(
            id=node_id,
            label=label,
            x=x,
            y=y,
            parent_id=parent_id,
            # 应用默认样式
            font_family=self.default_node_style.get("font_family", "Arial"),
            font_size=self.default_node_style.get("font_size", 12),
            font_color=self.default_node_style.get("font_color", "#000000"),
            font_bold=self.default_node_style.get("font_bold", True),
            fill_color=self.default_node_style.get("fill_color", ""),
            border_style=self.default_node_style.get("border_style", "solid"),
            border_width=self.default_node_style.get("border_width", 2),
            corner_radius=self.default_node_style.get("corner_radius", 0),
        )
        self._nodes[node_id] = node
        return node
