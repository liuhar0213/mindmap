#!/usr/bin/env python
"""测试快捷键绑定的诊断脚本"""

import tkinter as tk
from mindmap.app import MindMapApp

def main():
    root = tk.Tk()
    app = MindMapApp(root)

    print("=" * 60)
    print("快捷键绑定诊断")
    print("=" * 60)

    # 打印配置的快捷键
    print("\n1. 配置的快捷键:")
    for action, shortcut in app.shortcuts.items():
        if 'add' in action or 'sibling' in action:
            print(f"   {action:20s} -> {shortcut}")

    # 打印已绑定的快捷键
    print("\n2. 已绑定的快捷键:")
    for action, shortcut in app._bound_shortcuts.items():
        if 'add' in action or 'sibling' in action:
            print(f"   {action:20s} -> {shortcut}")

    # 检查处理器
    print("\n3. 快捷键处理器:")
    for action in ['add_child', 'add_sibling', 'quick_add_child', 'quick_add_sibling']:
        handler = app._get_shortcut_handler(action)
        print(f"   {action:20s} -> {handler.__name__ if handler else 'None'}")

    # 检查全局快捷键
    from mindmap.app import GLOBAL_SHORTCUT_ACTIONS
    print(f"\n4. 全局快捷键列表: {GLOBAL_SHORTCUT_ACTIONS}")

    print("\n" + "=" * 60)
    print("请手动测试快捷键:")
    print("  - Enter: 添加兄弟节点")
    print("  - Ctrl+Down: 添加子节点")
    print("  - Tab: 快速添加子节点")
    print("  - Shift+Enter: 快速添加兄弟节点")
    print("=" * 60)

    # 5秒后自动关闭
    root.after(10000, root.quit)
    root.mainloop()

if __name__ == "__main__":
    main()
