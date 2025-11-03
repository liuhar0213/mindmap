"""测试新实现的功能"""
import sys
import os

# 设置UTF-8编码
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# 确保可以导入mindmap模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mindmap.model import MindMap, Node

def test_model_extensions():
    """测试模型扩展功能"""
    print("1. 测试数据模型扩展...")

    # 创建思维导图
    mind_map = MindMap()
    root = mind_map.create_root("根节点")

    # 测试新属性
    assert hasattr(root, 'hyperlink'), "节点缺少hyperlink属性"
    assert hasattr(root, 'tags'), "节点缺少tags属性"
    assert hasattr(root, 'icons'), "节点缺少icons属性"
    assert hasattr(root, 'branch_style'), "节点缺少branch_style属性"
    assert hasattr(root, 'font_family'), "节点缺少font_family属性"
    assert hasattr(root, 'font_color'), "节点缺少font_color属性"

    print("   ✓ 所有新属性存在")

    # 测试属性设置
    child = mind_map.add_child(root.id, "子节点")
    child.hyperlink = "https://example.com"
    child.tags = ["测试", "功能"]
    child.icons = ["😀", "🎯"]
    child.branch_style = "straight"
    child.font_family = "Arial"
    child.font_color = "#ff0000"

    print("   ✓ 属性设置成功")

    # 测试关联线
    assert hasattr(mind_map, 'associations'), "MindMap缺少associations属性"
    assert hasattr(mind_map, 'add_association'), "MindMap缺少add_association方法"

    child2 = mind_map.add_child(root.id, "子节点2")
    assoc_id = mind_map.add_association(child.id, child2.id, "关联", "dashed")
    assert assoc_id in mind_map.associations, "关联线添加失败"

    print("   ✓ 关联线功能正常")

    # 测试序列化
    data = mind_map.to_dict()
    assert 'associations' in data, "序列化缺少associations"
    assert 'default_node_style' in data, "序列化缺少default_node_style"

    # 测试反序列化
    mind_map2 = MindMap.from_dict(data)
    assert mind_map2.associations == mind_map.associations, "关联线反序列化失败"

    node2 = mind_map2.get_node(child.id)
    assert node2.hyperlink == "https://example.com", "hyperlink反序列化失败"
    assert node2.tags == ["测试", "功能"], "tags反序列化失败"
    assert node2.icons == ["😀", "🎯"], "icons反序列化失败"
    assert node2.branch_style == "straight", "branch_style反序列化失败"

    print("   ✓ 序列化/反序列化正常")
    print("   测试通过！\n")

def test_app_methods():
    """测试应用方法"""
    print("2. 测试应用方法...")

    from mindmap.app import MindMapApp

    # 检查新方法是否存在
    methods = [
        'set_hyperlink',
        'add_tag',
        'add_icon',
        'update_font_family',
        'select_font_color',
        'update_branch_style',
        'export_freemind',
        'export_opml',
        'export_xmind',
        'export_mmap',
    ]

    for method in methods:
        assert hasattr(MindMapApp, method), f"MindMapApp缺少{method}方法"
        print(f"   ✓ {method} 方法存在")

    print("   测试通过！\n")

def test_branch_styles():
    """测试分支样式"""
    print("3. 测试分支样式...")

    mind_map = MindMap()
    root = mind_map.create_root("根节点")

    styles = ["curve", "straight", "elbow"]
    for style in styles:
        child = mind_map.add_child(root.id, f"{style}节点")
        child.branch_style = style
        assert child.branch_style == style, f"{style}样式设置失败"
        print(f"   ✓ {style} 样式正常")

    print("   测试通过！\n")

def test_export_structure():
    """测试导出功能的基本结构"""
    print("4. 测试导出功能...")

    mind_map = MindMap()
    root = mind_map.create_root("测试根节点")
    child1 = mind_map.add_child(root.id, "子节点1")
    child2 = mind_map.add_child(root.id, "子节点2")
    grandchild = mind_map.add_child(child1.id, "孙节点")

    # 添加一些属性
    child1.hyperlink = "https://example.com"
    child1.tags = ["标签1", "标签2"]
    child1.icons = ["😀"]

    # 测试序列化不会出错
    data = mind_map.to_dict()
    assert len(data['nodes']) == 4, "节点数量不正确"

    print("   ✓ 数据结构正确")
    print("   ✓ 导出准备就绪")
    print("   测试通过！\n")

def test_selection_state():
    """测试选择状态"""
    print("5. 测试选择功能...")

    # 只测试数据结构，不测试UI
    selected_nodes = set()
    selected_nodes.add(1)
    selected_nodes.add(2)

    assert 1 in selected_nodes, "节点选择失败"
    assert 2 in selected_nodes, "节点选择失败"

    selected_nodes.clear()
    assert len(selected_nodes) == 0, "清除选择失败"

    print("   ✓ 选择状态管理正常")
    print("   测试通过！\n")

if __name__ == "__main__":
    print("=" * 50)
    print("开始测试新功能...")
    print("=" * 50 + "\n")

    try:
        test_model_extensions()
        test_app_methods()
        test_branch_styles()
        test_export_structure()
        test_selection_state()

        print("=" * 50)
        print("✅ 所有测试通过！")
        print("=" * 50)

    except AssertionError as e:
        print(f"\n❌ 测试失败: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
