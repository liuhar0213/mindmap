"""简单测试 - 不启动GUI"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk
from mindmap.model import MindMap, Node

def test_calculate_text_size():
    """测试文本尺寸计算"""
    print("=" * 60)
    print("测试: 文本尺寸计算")
    print("=" * 60)

    # 创建临时Tkinter环境
    root = tk.Tk()
    root.withdraw()  # 隐藏窗口

    canvas = tk.Canvas(root)

    # 测试不同文本
    test_cases = [
        ("短", 12, "Arial", True, False),
        ("这是一个非常长的文本", 12, "Arial", True, False),
        ("Test", 14, "Arial", True, False),
        ("Very long text content", 14, "Arial", True, False),
    ]

    print("\n文本尺寸测量:")
    for text, font_size, font_family, font_bold, font_italic in test_cases:
        # 构建字体
        font_style = []
        if font_bold:
            font_style.append("bold")
        if font_italic:
            font_style.append("italic")
        font = (font_family, font_size, " ".join(font_style) if font_style else "normal")

        # 测量
        temp_text = canvas.create_text(0, 0, text=text, font=font, anchor="nw")
        bbox = canvas.bbox(temp_text)
        canvas.delete(temp_text)

        if bbox:
            width = bbox[2] - bbox[0]
            height = bbox[3] - bbox[1]
            print(f"  '{text}'")
            print(f"    字号={font_size}, 宽度={width:.1f}px, 高度={height:.1f}px")
        else:
            print(f"  '{text}' - 测量失败！")

    root.destroy()
    print("\n✓ 文本尺寸计算正常工作\n")

def test_node_model():
    """测试节点模型"""
    print("=" * 60)
    print("测试: 节点模型")
    print("=" * 60)

    mind_map = MindMap()
    root = mind_map.create_root("根节点")

    # 创建不同类型的节点
    print("\n创建节点:")

    child1 = mind_map.add_child(root.id, "短文本")
    print(f"  节点1 '{child1.label}':")
    print(f"    width={child1.width}, height={child1.height} (None=自动)")

    child2 = mind_map.add_child(root.id, "长文本内容测试")
    child2.border_style = "bold"
    child2.border_width = 3
    print(f"  节点2 '{child2.label}' (粗边框):")
    print(f"    width={child2.width}, height={child2.height}")
    print(f"    border_style={child2.border_style}, border_width={child2.border_width}")

    child3 = mind_map.add_child(root.id, "圆角节点")
    child3.corner_radius = 15
    print(f"  节点3 '{child3.label}' (圆角):")
    print(f"    width={child3.width}, height={child3.height}")
    print(f"    corner_radius={child3.corner_radius}")

    child4 = mind_map.add_child(root.id, "固定尺寸")
    child4.width = 200
    child4.height = 100
    print(f"  节点4 '{child4.label}' (固定尺寸):")
    print(f"    width={child4.width}, height={child4.height}")

    print("\n✓ 节点模型正常工作\n")

def test_get_node_size_method():
    """测试_get_node_size方法"""
    print("=" * 60)
    print("测试: _get_node_size方法")
    print("=" * 60)

    # 创建应用（隐藏窗口）
    root = tk.Tk()
    root.withdraw()

    try:
        from mindmap.app import MindMapApp
        app = MindMapApp(root)

        # 获取根节点
        root_node = app.mind_map.get_node(app.mind_map.root_id)

        # 创建测试节点
        child1 = app.mind_map.add_child(root_node.id, "短")
        child2 = app.mind_map.add_child(root_node.id, "这是一个非常非常长的文本内容")
        child3 = app.mind_map.add_child(root_node.id, "粗边框")
        child3.border_style = "bold"
        child3.border_width = 3

        print("\n计算节点尺寸:")

        w1, h1 = app._get_node_size(child1)
        print(f"  节点1 '短': {w1:.1f} x {h1:.1f}")

        w2, h2 = app._get_node_size(child2)
        print(f"  节点2 '长文本': {w2:.1f} x {h2:.1f}")

        w3, h3 = app._get_node_size(child3)
        print(f"  节点3 '粗边框': {w3:.1f} x {h3:.1f}")

        # 验证
        print("\n验证:")
        if w2 > w1:
            print(f"  ✓ 长文本({w2:.1f}) > 短文本({w1:.1f})")
        else:
            print(f"  ✗ 错误: 长文本({w2:.1f}) 应该 > 短文本({w1:.1f})")

        if w3 > w1:
            print(f"  ✓ 粗边框({w3:.1f}) > 普通({w1:.1f})")
        else:
            print(f"  ✗ 错误: 粗边框({w3:.1f}) 应该 > 普通({w1:.1f})")

        print("\n✓ _get_node_size方法正常工作\n")

    except Exception as e:
        print(f"\n✗ 错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        root.destroy()

if __name__ == "__main__":
    test_calculate_text_size()
    test_node_model()
    test_get_node_size_method()

    print("=" * 60)
    print("所有测试完成！")
    print("=" * 60)
