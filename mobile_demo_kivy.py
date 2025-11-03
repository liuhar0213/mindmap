"""
Kivy版本的思维导图示例
这是一个简化的演示，展示如何将MindMap移植到移动端

安装: pip install kivy

运行: python mobile_demo_kivy.py

支持平台: Windows, Linux, macOS, Android, iOS
"""

from kivy.app import App
from kivy.uix.widget import Widget
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.core.window import Window

# 复用原有的数据模型
try:
    from mindmap.model import MindMap, Node
except ImportError:
    print("警告: 无法导入mindmap.model，使用模拟数据")
    # 这里可以定义简化的数据结构


class MindMapCanvas(Widget):
    """思维导图画布（移动端版本）"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.mind_map = MindMap()
        self.mind_map.create_root("移动端演示")

        # 添加一些测试节点
        child1 = self.mind_map.add_child(self.mind_map.root_id, "功能1")
        child2 = self.mind_map.add_child(self.mind_map.root_id, "功能2")
        self.mind_map.add_child(child1.id, "子功能1-1")

        # 触摸相关
        self.selected_node_id = None
        self.drag_node_id = None
        self.touch_start_pos = None

        # 视图相关
        self.offset_x = 0
        self.offset_y = 0
        self.scale = 1.0

        # 绑定重绘
        self.bind(size=self.draw_mind_map, pos=self.draw_mind_map)

        # 初始绘制
        self.draw_mind_map()

    def draw_mind_map(self, *args):
        """绘制思维导图"""
        self.canvas.clear()

        with self.canvas:
            # 背景
            Color(0.95, 0.95, 0.96, 1)
            Rectangle(pos=self.pos, size=self.size)

            # 绘制所有节点
            if self.mind_map.root_id:
                self._draw_node(self.mind_map.root_id)

    def _draw_node(self, node_id, parent_pos=None):
        """递归绘制节点"""
        node = self.mind_map.get_node(node_id)

        # 转换坐标到屏幕空间
        screen_x = self.center_x + (node.x + self.offset_x) * self.scale
        screen_y = self.center_y + (node.y + self.offset_y) * self.scale

        # 如果有父节点，绘制连接线
        if parent_pos:
            with self.canvas:
                Color(0.7, 0.7, 0.7, 1)
                Line(points=[parent_pos[0], parent_pos[1], screen_x, screen_y], width=2)

        # 绘制节点
        node_width = max(150, len(node.label) * 15)
        node_height = 50

        with self.canvas:
            # 节点背景
            if node_id == self.selected_node_id:
                Color(0.2, 0.6, 0.9, 1)  # 选中颜色
            else:
                Color(1, 1, 1, 1)  # 白色背景

            Rectangle(
                pos=(screen_x - node_width/2, screen_y - node_height/2),
                size=(node_width, node_height)
            )

            # 节点边框
            Color(0.3, 0.3, 0.3, 1)
            Line(
                rectangle=(screen_x - node_width/2, screen_y - node_height/2,
                          node_width, node_height),
                width=2
            )

        # 递归绘制子节点
        for child_id in node.children:
            self._draw_node(child_id, (screen_x, screen_y))

    def on_touch_down(self, touch):
        """触摸开始"""
        self.touch_start_pos = touch.pos

        # 检测是否点击了节点
        node_id = self._get_node_at_pos(touch.pos)
        if node_id:
            self.selected_node_id = node_id
            self.drag_node_id = node_id
            self.draw_mind_map()
            return True

        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        """触摸移动（拖拽）"""
        if self.drag_node_id and self.touch_start_pos:
            # 移动节点
            dx = (touch.pos[0] - self.touch_start_pos[0]) / self.scale
            dy = (touch.pos[1] - self.touch_start_pos[1]) / self.scale

            node = self.mind_map.get_node(self.drag_node_id)
            self.mind_map.move_node(self.drag_node_id, node.x + dx, node.y + dy)

            self.touch_start_pos = touch.pos
            self.draw_mind_map()
            return True

        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        """触摸结束"""
        self.drag_node_id = None
        self.touch_start_pos = None
        return super().on_touch_up(touch)

    def _get_node_at_pos(self, pos):
        """获取指定位置的节点"""
        # 简化版本：检查所有节点
        for node in self.mind_map.nodes():
            screen_x = self.center_x + (node.x + self.offset_x) * self.scale
            screen_y = self.center_y + (node.y + self.offset_y) * self.scale

            node_width = max(150, len(node.label) * 15)
            node_height = 50

            if (abs(pos[0] - screen_x) < node_width/2 and
                abs(pos[1] - screen_y) < node_height/2):
                return node.id

        return None

    def add_child_node(self):
        """添加子节点"""
        if self.selected_node_id:
            new_node = self.mind_map.add_child(self.selected_node_id, "新节点")
            self.selected_node_id = new_node.id
            self.draw_mind_map()

    def delete_selected_node(self):
        """删除选中节点"""
        if self.selected_node_id and self.selected_node_id != self.mind_map.root_id:
            self.mind_map.delete_node(self.selected_node_id)
            self.selected_node_id = self.mind_map.root_id
            self.draw_mind_map()


class MindMapMobileApp(App):
    """移动端思维导图应用"""

    def build(self):
        """构建UI"""
        # 主布局
        root = BoxLayout(orientation='vertical')

        # 顶部工具栏
        toolbar = BoxLayout(size_hint_y=0.1, spacing=5, padding=5)

        # 按钮
        btn_add = Button(text='添加子节点')
        btn_add.bind(on_press=lambda x: self.canvas.add_child_node())
        toolbar.add_widget(btn_add)

        btn_delete = Button(text='删除节点')
        btn_delete.bind(on_press=lambda x: self.canvas.delete_selected_node())
        toolbar.add_widget(btn_delete)

        btn_edit = Button(text='编辑')
        btn_edit.bind(on_press=self.edit_selected_node)
        toolbar.add_widget(btn_edit)

        root.add_widget(toolbar)

        # 画布
        self.canvas = MindMapCanvas()
        root.add_widget(self.canvas)

        # 底部信息栏
        info_bar = BoxLayout(size_hint_y=0.08, padding=5)
        info_label = Label(
            text='触摸节点选择，拖拽移动，使用工具栏添加/删除节点',
            size_hint_y=None,
            height=40
        )
        info_bar.add_widget(info_label)
        root.add_widget(info_bar)

        return root

    def edit_selected_node(self, instance):
        """编辑选中的节点"""
        if not self.canvas.selected_node_id:
            return

        node = self.canvas.mind_map.get_node(self.canvas.selected_node_id)

        # 创建弹出窗口
        content = BoxLayout(orientation='vertical', padding=10, spacing=10)

        # 文本输入
        text_input = TextInput(
            text=node.label,
            multiline=False,
            size_hint_y=None,
            height=40
        )
        content.add_widget(text_input)

        # 按钮
        btn_layout = BoxLayout(size_hint_y=None, height=40, spacing=10)

        btn_ok = Button(text='确定')
        btn_cancel = Button(text='取消')

        btn_layout.add_widget(btn_ok)
        btn_layout.add_widget(btn_cancel)
        content.add_widget(btn_layout)

        # 创建弹出窗口
        popup = Popup(
            title='编辑节点',
            content=content,
            size_hint=(0.8, 0.3)
        )

        def save_edit(instance):
            self.canvas.mind_map.rename_node(
                self.canvas.selected_node_id,
                text_input.text
            )
            self.canvas.draw_mind_map()
            popup.dismiss()

        btn_ok.bind(on_press=save_edit)
        btn_cancel.bind(on_press=popup.dismiss)

        popup.open()


if __name__ == '__main__':
    # 设置窗口大小（开发测试用）
    Window.size = (800, 600)

    # 运行应用
    MindMapMobileApp().run()
