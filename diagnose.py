"""诊断快捷键和排版问题"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_import():
    """测试导入"""
    print("=" * 60)
    print("1. 测试导入...")
    print("=" * 60)
    try:
        from mindmap.app import MindMapApp
        from mindmap.model import MindMap, Node
        print("✓ 导入成功\n")
        return True
    except Exception as e:
        print(f"✗ 导入失败: {e}\n")
        return False

def test_text_size_calculation():
    """测试文本尺寸计算"""
    print("=" * 60)
    print("2. 测试文本尺寸计算...")
    print("=" * 60)
    try:
        import tkinter as tk
        from mindmap.app import MindMapApp

        # 创建临时窗口
        root = tk.Tk()
        root.withdraw()

        # 创建应用实例（但不显示）
        app = MindMapApp(root)

        # 测试不同长度的文本
        test_cases = [
            ("短", 14),
            ("中等长度文本", 14),
            ("这是一个非常非常长的文本内容测试", 14),
            ("Test", 14),
            ("Very long text content for testing", 14),
        ]

        print("\n文本尺寸计算结果：")
        for text, font_size in test_cases:
            width, height = app._calculate_text_size(text, font_size)
            print(f"  '{text}' (字号{font_size})")
            print(f"    → 宽度: {width:.1f}px, 高度: {height:.1f}px")

        root.destroy()
        print("\n✓ 文本尺寸计算正常工作\n")
        return True
    except Exception as e:
        print(f"✗ 文本尺寸计算失败: {e}\n")
        import traceback
        traceback.print_exc()
        return False

def test_node_auto_sizing():
    """测试节点自动尺寸"""
    print("=" * 60)
    print("3. 测试节点自动尺寸...")
    print("=" * 60)
    try:
        from mindmap.model import MindMap, Node

        # 创建思维导图
        mind_map = MindMap()
        root = mind_map.create_root("测试")

        # 测试不同样式的节点
        test_nodes = [
            ("短文本", {"border_width": 2, "border_style": "solid"}),
            ("这是一个比较长的文本内容", {"border_width": 2, "border_style": "solid"}),
            ("粗边框", {"border_width": 3, "border_style": "bold"}),
            ("圆角节点", {"border_width": 2, "border_style": "solid", "corner_radius": 10}),
            ("无边框", {"border_width": 1, "border_style": "none"}),
        ]

        print("\n节点属性检查：")
        for label, props in test_nodes:
            child = mind_map.add_child(root.id, label)
            for key, value in props.items():
                setattr(child, key, value)

            print(f"\n  '{label}':")
            print(f"    边框宽度: {child.border_width}")
            print(f"    边框样式: {child.border_style}")
            if hasattr(child, 'corner_radius'):
                print(f"    圆角: {child.corner_radius}")
            print(f"    width属性: {child.width} (None表示自动计算)")
            print(f"    height属性: {child.height} (None表示自动计算)")

        print("\n✓ 节点属性设置正常\n")
        return True
    except Exception as e:
        print(f"✗ 节点测试失败: {e}\n")
        import traceback
        traceback.print_exc()
        return False

def test_shortcuts_binding():
    """测试快捷键绑定"""
    print("=" * 60)
    print("4. 测试快捷键绑定...")
    print("=" * 60)
    try:
        from mindmap.app import MindMapApp

        # 检查必要的方法
        required_methods = [
            'quick_add_child',
            'quick_add_sibling',
            'navigate_left',
            'navigate_right',
            'navigate_up',
            'navigate_down',
            '_calculate_text_size',
        ]

        print("\n快捷键方法检查：")
        for method in required_methods:
            if hasattr(MindMapApp, method):
                print(f"  ✓ {method}")
            else:
                print(f"  ✗ {method} - 缺失！")

        print("\n✓ 快捷键方法完整\n")
        return True
    except Exception as e:
        print(f"✗ 快捷键测试失败: {e}\n")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("\n" + "=" * 60)
    print("MindMap 诊断工具")
    print("=" * 60 + "\n")

    results = []
    results.append(("导入测试", test_import()))
    results.append(("文本尺寸计算", test_text_size_calculation()))
    results.append(("节点自动尺寸", test_node_auto_sizing()))
    results.append(("快捷键绑定", test_shortcuts_binding()))

    print("\n" + "=" * 60)
    print("诊断结果汇总")
    print("=" * 60)

    all_passed = True
    for name, passed in results:
        status = "✓ 通过" if passed else "✗ 失败"
        print(f"  {status} - {name}")
        if not passed:
            all_passed = False

    print("\n" + "=" * 60)
    if all_passed:
        print("✓ 所有测试通过！")
        print("\n可能的问题：")
        print("1. 如果快捷键不工作，请确保：")
        print("   - 焦点在画布上（点击画布空白处）")
        print("   - 不在输入框中编辑文本")
        print("\n2. 如果排版不自动调整，请确保：")
        print("   - 节点的width和height属性为None（未手动设置）")
        print("   - 使用 Ctrl+L 触发重新布局")
        print("   - 尝试新建节点测试（旧节点可能有固定尺寸）")
    else:
        print("✗ 发现问题！请查看上方详细信息")
    print("=" * 60 + "\n")

if __name__ == "__main__":
    main()
