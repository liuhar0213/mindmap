"""测试编辑器功能"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk
from mindmap.app import MindMapApp

root = tk.Tk()
root.title("Test Edit")

app = MindMapApp(root)

# 获取根节点
root_node = app.mind_map.get_node(app.mind_map.root_id)

# 添加子节点
child1 = app.mind_map.add_child(root_node.id, "Test")
print(f"Created node: {child1.label}")
print(f"  width={child1.width}, height={child1.height}")

# 计算尺寸
w, h = app._get_node_size(child1)
print(f"  calculated size: {w:.1f} x {h:.1f}")

# 刷新显示
app.refresh()

#选择节点
app.selected_node_id = child1.id

# 启动编辑
print("\nStarting inline edit...")
try:
    app.start_inline_edit(child1.id, select_all=True)
    print("OK - inline edit started")

    # 检查编辑器
    if app._label_editor_entry:
        print(f"  Editor exists: {app._label_editor_entry}")
        print(f"  Editor value: {app._label_editor_var.get()}")
    else:
        print("  ERROR - no editor created!")

except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

print("\nTest will close in 3 seconds...")
root.after(3000, root.destroy)
root.mainloop()
