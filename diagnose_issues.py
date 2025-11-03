"""诊断当前问题"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk
from mindmap.app import MindMapApp

def diagnose():
    print("="*60)
    print("问题诊断")
    print("="*60)

    root = tk.Tk()
    root.title("MindMap 诊断")

    try:
        app = MindMapApp(root)
        print("\n1. 应用创建: OK")

        # 检查快捷键绑定
        print("\n2. 检查快捷键方法:")
        methods = ['quick_add_child', 'quick_add_sibling', 'navigate_left', '_get_node_size']
        for method in methods:
            if hasattr(app, method):
                print(f"   OK - {method}")
            else:
                print(f"   MISSING - {method}")

        # 检查_apply_shortcuts是否被调用
        print("\n3. 检查快捷键绑定:")
        print(f"   _bound_shortcuts 存在: {hasattr(app, '_bound_shortcuts')}")
        if hasattr(app, '_bound_shortcuts'):
            print(f"   绑定数量: {len(app._bound_shortcuts)}")

        # 测试节点创建
        print("\n4. 测试节点创建:")
        root_node = app.mind_map.get_node(app.mind_map.root_id)
        print(f"   根节点: {root_node.label}")

        child1 = app.mind_map.add_child(root_node.id, "测试节点")
        print(f"   子节点1: {child1.label}")
        print(f"   位置: x={child1.x}, y={child1.y}")
        print(f"   尺寸: width={child1.width}, height={child1.height}")

        # 测试_get_node_size
        print("\n5. 测试_get_node_size:")
        try:
            w, h = app._get_node_size(child1)
            print(f"   计算结果: {w:.1f} x {h:.1f}")
            print("   OK - _get_node_size工作正常")
        except Exception as e:
            print(f"   ERROR - {e}")
            import traceback
            traceback.print_exc()

        # 测试inline编辑器
        print("\n6. 测试inline编辑器:")
        try:
            app.selected_node_id = child1.id
            app._create_label_editor()
            print("   OK - inline编辑器创建成功")

            # 检查编辑器是否存在
            if hasattr(app, '_label_editor_entry'):
                print(f"   编辑器存在: {app._label_editor_entry is not None}")

            # 清理
            app._clear_inline_editor()
        except Exception as e:
            print(f"   ERROR - {e}")
            import traceback
            traceback.print_exc()

        # 测试refresh
        print("\n7. 测试refresh:")
        try:
            app.refresh()
            print("   OK - refresh成功")
        except Exception as e:
            print(f"   ERROR - {e}")
            import traceback
            traceback.print_exc()

        print("\n"+"="*60)
        print("诊断完成")
        print("="*60)

    except Exception as e:
        print(f"\nFATAL ERROR: {e}")
        import traceback
        traceback.print_exc()
    finally:
        root.destroy()

if __name__ == "__main__":
    diagnose()
