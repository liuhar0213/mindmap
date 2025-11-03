"""测试自动排版功能"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk
from mindmap.app import MindMapApp
from mindmap.model import MindMap, Node

def test_auto_layout():
    """测试自动排版"""
    print("=" * 60)
    print("测试自动排版功能")
    print("=" * 60)

    # 创建Tkinter窗口
    root = tk.Tk()
    root.title("MindMap 自动排版测试")

    # 创建应用
    app = MindMapApp(root)

    # 创建测试节点
    print("\n创建测试节点...")
    # 应用已经创建了根节点，直接获取
    root_node = app.mind_map.get_node(app.mind_map.root_id)

    # 测试1: 短文本节点
    child1 = app.mind_map.add_child(root_node.id, "短")
    print(f"\n节点1 - '短':")
    print(f"  width: {child1.width}")
    print(f"  height: {child1.height}")

    # 使用_get_node_size计算
    w1, h1 = app._get_node_size(child1)
    print(f"  计算结果: {w1:.1f} x {h1:.1f}")

    # 测试2: 长文本节点
    child2 = app.mind_map.add_child(root_node.id, "这是一个非常非常长的文本内容")
    print(f"\n节点2 - '这是一个非常非常长的文本内容':")
    print(f"  width: {child2.width}")
    print(f"  height: {child2.height}")

    w2, h2 = app._get_node_size(child2)
    print(f"  计算结果: {w2:.1f} x {h2:.1f}")

    # 测试3: 粗边框节点
    child3 = app.mind_map.add_child(root_node.id, "粗边框")
    child3.border_style = "bold"
    child3.border_width = 3
    print(f"\n节点3 - '粗边框' (bold, width=3):")
    print(f"  width: {child3.width}")
    print(f"  height: {child3.height}")

    w3, h3 = app._get_node_size(child3)
    print(f"  计算结果: {w3:.1f} x {h3:.1f}")

    # 测试4: 圆角节点
    child4 = app.mind_map.add_child(root_node.id, "圆角节点")
    child4.corner_radius = 15
    print(f"\n节点4 - '圆角节点' (corner_radius=15):")
    print(f"  width: {child4.width}")
    print(f"  height: {child4.height}")

    w4, h4 = app._get_node_size(child4)
    print(f"  计算结果: {w4:.1f} x {h4:.1f}")

    # 测试5: 手动设置尺寸的节点
    child5 = app.mind_map.add_child(root_node.id, "固定大小")
    child5.width = 200
    child5.height = 100
    print(f"\n节点5 - '固定大小' (width=200, height=100):")
    print(f"  width: {child5.width}")
    print(f"  height: {child5.height}")

    w5, h5 = app._get_node_size(child5)
    print(f"  计算结果: {w5:.1f} x {h5:.1f} (应该是200.0 x 100.0)")

    # 验证
    print("\n" + "=" * 60)
    print("验证结果:")
    print("=" * 60)

    # 短文本应该比长文本小
    if w1 < w2:
        print("✓ 短文本节点宽度 < 长文本节点宽度")
    else:
        print("✗ 短文本节点宽度应该更小！")

    # 粗边框应该更大
    if w3 > w1:
        print("✓ 粗边框节点 > 普通节点")
    else:
        print("✗ 粗边框节点应该更大！")

    # 圆角应该更大
    if w4 > w1:
        print("✓ 圆角节点 > 普通节点")
    else:
        print("✗ 圆角节点应该更大！")

    # 固定尺寸应该准确
    if w5 == 200 and h5 == 100:
        print("✓ 固定尺寸节点准确")
    else:
        print(f"✗ 固定尺寸错误：得到 {w5} x {h5}，期望 200 x 100")

    print("\n" + "=" * 60)
    print("启动GUI测试（5秒后自动关闭）...")
    print("=" * 60)

    # 刷新显示
    app.refresh()

    # 5秒后自动关闭
    root.after(5000, root.destroy)

    # 启动主循环
    root.mainloop()

    print("\n测试完成！")

if __name__ == "__main__":
    test_auto_layout()
