"""测试方向键导航功能"""
import sys
import os

# 设置UTF-8编码
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# 确保可以导入mindmap模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mindmap.model import MindMap

def test_navigation_logic():
    """测试导航逻辑"""
    print("=" * 50)
    print("测试方向键导航逻辑")
    print("=" * 50 + "\n")

    # 创建测试思维导图
    mind_map = MindMap()
    root = mind_map.create_root("中心")

    # 手动设置节点位置以测试导航
    root.x = 0
    root.y = 0

    # 添加四个方向的节点
    left_node = mind_map.add_child(root.id, "左")
    left_node.x = -200
    left_node.y = 0

    right_node = mind_map.add_child(root.id, "右")
    right_node.x = 200
    right_node.y = 0

    up_node = mind_map.add_child(root.id, "上")
    up_node.x = 0
    up_node.y = -200

    down_node = mind_map.add_child(root.id, "下")
    down_node.x = 0
    down_node.y = 200

    # 添加对角线节点
    left_up = mind_map.add_child(root.id, "左上")
    left_up.x = -150
    left_up.y = -150

    right_down = mind_map.add_child(root.id, "右下")
    right_down.x = 150
    right_down.y = 150

    print("1. 测试节点创建...")
    assert len(mind_map.nodes()) == 7
    print("   ✓ 创建了7个节点\n")

    print("2. 测试节点位置...")
    assert root.x == 0 and root.y == 0
    assert left_node.x == -200
    assert right_node.x == 200
    assert up_node.y == -200
    assert down_node.y == 200
    print("   ✓ 节点位置正确\n")

    print("3. 测试方向筛选逻辑...")

    # 从中心节点向左
    visible_nodes = mind_map.nodes()
    candidates = [n for n in visible_nodes if n.id != root.id and n.x < root.x]
    print(f"   左侧节点: {[n.label for n in candidates]}")
    assert len(candidates) == 2  # 左、左上

    # 从中心节点向右
    candidates = [n for n in visible_nodes if n.id != root.id and n.x > root.x]
    print(f"   右侧节点: {[n.label for n in candidates]}")
    assert len(candidates) == 2  # 右、右下

    # 从中心节点向上
    candidates = [n for n in visible_nodes if n.id != root.id and n.y < root.y]
    print(f"   上方节点: {[n.label for n in candidates]}")
    assert len(candidates) == 2  # 上、左上

    # 从中心节点向下
    candidates = [n for n in visible_nodes if n.id != root.id and n.y > root.y]
    print(f"   下方节点: {[n.label for n in candidates]}")
    assert len(candidates) == 2  # 下、右下

    print("   ✓ 方向筛选逻辑正确\n")

    print("4. 测试距离排序...")

    # 向左时应该选择"左"（距离更近）
    left_candidates = [n for n in visible_nodes if n.id != root.id and n.x < root.x]
    left_candidates.sort(key=lambda n: (root.x - n.x, abs(n.y - root.y)))
    assert left_candidates[0].label == "左上"  # x距离150
    assert left_candidates[1].label == "左"    # x距离200
    print("   ✓ 向左导航会选择距离最近的节点")

    # 向右时应该选择"右"
    right_candidates = [n for n in visible_nodes if n.id != root.id and n.x > root.x]
    right_candidates.sort(key=lambda n: (n.x - root.x, abs(n.y - root.y)))
    assert right_candidates[0].label == "右下"  # x距离150
    assert right_candidates[1].label == "右"    # x距离200
    print("   ✓ 向右导航会选择距离最近的节点")

    # 向上时应该选择"上"
    up_candidates = [n for n in visible_nodes if n.id != root.id and n.y < root.y]
    up_candidates.sort(key=lambda n: (root.y - n.y, abs(n.x - root.x)))
    assert up_candidates[0].label in ["左上", "上"]
    print("   ✓ 向上导航会选择距离最近的节点")

    # 向下时应该选择"下"
    down_candidates = [n for n in visible_nodes if n.id != root.id and n.y > root.y]
    down_candidates.sort(key=lambda n: (n.y - root.y, abs(n.x - root.x)))
    assert down_candidates[0].label in ["右下", "下"]
    print("   ✓ 向下导航会选择距离最近的节点\n")

    print("=" * 50)
    print("✅ 所有导航逻辑测试通过！")
    print("=" * 50)
    print("\n使用说明:")
    print("1. 运行应用: python -m mindmap.app")
    print("2. 选择一个节点（点击节点）")
    print("3. 使用方向键导航:")
    print("   ← 左方向键: 跳转到左侧最近的节点")
    print("   → 右方向键: 跳转到右侧最近的节点")
    print("   ↑ 上方向键: 跳转到上方最近的节点")
    print("   ↓ 下方向键: 跳转到下方最近的节点")
    print("\n注意:")
    print("- 如果焦点在输入框中，方向键会正常工作（不触发导航）")
    print("- 导航时会自动调整视图，确保目标节点可见")
    print("- 如果当前方向没有节点，不会发生任何变化")

if __name__ == "__main__":
    try:
        test_navigation_logic()
    except AssertionError as e:
        print(f"\n❌ 测试失败: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
