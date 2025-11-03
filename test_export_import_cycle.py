"""测试导出和导入的完整循环"""
import sys
import os
from pathlib import Path
import tempfile
import json
import zipfile

# 设置UTF-8编码
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# 确保可以导入mindmap模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mindmap.model import MindMap

def create_test_mindmap():
    """创建一个测试思维导图"""
    mind_map = MindMap()
    root = mind_map.create_root("测试根节点")

    child1 = mind_map.add_child(root.id, "子节点1")
    child2 = mind_map.add_child(root.id, "子节点2")
    child3 = mind_map.add_child(root.id, "子节点3")

    grandchild1 = mind_map.add_child(child1.id, "孙节点1-1")
    grandchild2 = mind_map.add_child(child1.id, "孙节点1-2")

    return mind_map

def test_json_cycle():
    """测试JSON格式的导出和导入"""
    print("1. 测试JSON格式...")

    # 创建测试思维导图
    original = create_test_mindmap()
    original_data = original.to_dict()

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(original_data, f, indent=2)
        test_file = f.name

    try:
        # 导入
        data = json.loads(Path(test_file).read_text(encoding='utf-8'))
        imported = MindMap.from_dict(data)

        # 验证
        assert imported.root_id is not None, "根节点未导入"
        root = imported.get_node(imported.root_id)
        assert root.label == "测试根节点", f"根节点标签错误: {root.label}"
        assert len(root.children) == 3, f"子节点数量错误: {len(root.children)}"

        # 验证第一个子节点
        child1 = imported.get_node(root.children[0])
        assert child1.label == "子节点1", f"子节点1标签错误: {child1.label}"
        assert len(child1.children) == 2, f"孙节点数量错误: {len(child1.children)}"

        print("   ✓ JSON导出导入循环成功")
        return True

    finally:
        os.unlink(test_file)

def test_freemind_cycle():
    """测试FreeMind格式的导出和导入"""
    print("2. 测试FreeMind格式...")

    # 创建测试思维导图
    original = create_test_mindmap()

    # 导出
    with tempfile.NamedTemporaryFile(mode='w', suffix='.mm', delete=False, encoding='utf-8') as f:
        test_file = f.name

    try:
        # 手动生成FreeMind格式
        xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>']
        xml_lines.append('<map version="1.0.1">')

        def node_to_freemind(node_id, depth):
            node = original.get_node(node_id)
            indent = "    " * depth
            label = node.label.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')

            if node.children:
                xml_lines.append(f'{indent}<node TEXT="{label}">')
                for child_id in node.children:
                    node_to_freemind(child_id, depth + 1)
                xml_lines.append(f'{indent}</node>')
            else:
                xml_lines.append(f'{indent}<node TEXT="{label}"/>')

        if original.root_id:
            node_to_freemind(original.root_id, 1)

        xml_lines.append('</map>')
        Path(test_file).write_text('\n'.join(xml_lines), encoding='utf-8')

        # 导入
        import xml.etree.ElementTree as ET
        tree = ET.parse(test_file)
        root_element = tree.getroot()

        imported = MindMap()

        def parse_node(node_elem, parent_id=None):
            label = node_elem.get('TEXT', '节点')

            if parent_id is None:
                node = imported.create_root(label)
            else:
                node = imported.add_child(parent_id, label)

            for child_elem in node_elem.findall('node'):
                parse_node(child_elem, node.id)

            return node

        root_node = root_element.find('node')
        if root_node is not None:
            parse_node(root_node)

        # 验证
        assert imported.root_id is not None, "根节点未导入"
        root = imported.get_node(imported.root_id)
        assert root.label == "测试根节点", f"根节点标签错误: {root.label}"
        assert len(root.children) == 3, f"子节点数量错误: {len(root.children)}"

        print("   ✓ FreeMind导出导入循环成功")
        return True

    finally:
        os.unlink(test_file)

def test_opml_cycle():
    """测试OPML格式的导出和导入"""
    print("3. 测试OPML格式...")

    # 创建测试思维导图
    original = create_test_mindmap()

    # 导出
    with tempfile.NamedTemporaryFile(mode='w', suffix='.opml', delete=False, encoding='utf-8') as f:
        test_file = f.name

    try:
        # 手动生成OPML格式
        xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>']
        xml_lines.append('<opml version="2.0">')
        xml_lines.append('    <head>')
        xml_lines.append('        <title>思维导图</title>')
        xml_lines.append('    </head>')
        xml_lines.append('    <body>')

        def node_to_opml(node_id, depth):
            node = original.get_node(node_id)
            indent = "        " * depth
            label = node.label.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')

            if node.children:
                xml_lines.append(f'{indent}<outline text="{label}">')
                for child_id in node.children:
                    node_to_opml(child_id, depth + 1)
                xml_lines.append(f'{indent}</outline>')
            else:
                xml_lines.append(f'{indent}<outline text="{label}"/>')

        if original.root_id:
            node_to_opml(original.root_id, 2)

        xml_lines.append('    </body>')
        xml_lines.append('</opml>')
        Path(test_file).write_text('\n'.join(xml_lines), encoding='utf-8')

        # 导入
        import xml.etree.ElementTree as ET
        tree = ET.parse(test_file)
        root_element = tree.getroot()

        imported = MindMap()

        body = root_element.find('body')
        assert body is not None, "未找到body元素"

        def parse_outline(outline_elem, parent_id=None):
            label = outline_elem.get('text', '大纲')

            if parent_id is None:
                node = imported.create_root(label)
            else:
                node = imported.add_child(parent_id, label)

            for child_elem in outline_elem.findall('outline'):
                parse_outline(child_elem, node.id)

            return node

        first_outline = body.find('outline')
        if first_outline is not None:
            parse_outline(first_outline)

        # 验证
        assert imported.root_id is not None, "根节点未导入"
        root = imported.get_node(imported.root_id)
        assert root.label == "测试根节点", f"根节点标签错误: {root.label}"
        assert len(root.children) == 3, f"子节点数量错误: {len(root.children)}"

        print("   ✓ OPML导出导入循环成功")
        return True

    finally:
        os.unlink(test_file)

def test_xmind_cycle():
    """测试XMind格式的导出和导入"""
    print("4. 测试XMind格式...")

    # 创建测试思维导图
    original = create_test_mindmap()

    # 导出
    with tempfile.NamedTemporaryFile(suffix='.xmind', delete=False) as f:
        test_file = f.name

    try:
        # 手动生成XMind格式
        xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>']
        xml_lines.append('<xmap-content xmlns="urn:xmind:xmap:xmlns:content:2.0">')
        xml_lines.append('    <sheet id="sheet1">')

        def node_to_xmind(node_id, depth, is_root=False):
            node = original.get_node(node_id)
            indent = "        " * depth
            label = node.label.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

            xml_lines.append(f'{indent}<topic id="topic{node_id}">')
            xml_lines.append(f'{indent}    <title>{label}</title>')

            if node.children:
                xml_lines.append(f'{indent}    <children>')
                xml_lines.append(f'{indent}        <topics type="attached">')
                for child_id in node.children:
                    node_to_xmind(child_id, depth + 3)
                xml_lines.append(f'{indent}        </topics>')
                xml_lines.append(f'{indent}    </children>')

            xml_lines.append(f'{indent}</topic>')

        if original.root_id:
            node_to_xmind(original.root_id, 2, True)

        xml_lines.append('    </sheet>')
        xml_lines.append('</xmap-content>')

        # 创建ZIP文件
        content_xml = '\n'.join(xml_lines)
        manifest_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<manifest xmlns="urn:xmind:xmap:xmlns:manifest:1.0">
    <file-entry full-path="content.xml" media-type="text/xml"/>
</manifest>'''

        with zipfile.ZipFile(test_file, 'w') as zipf:
            zipf.writestr('content.xml', content_xml)
            zipf.writestr('META-INF/manifest.xml', manifest_xml)

        # 导入
        import xml.etree.ElementTree as ET

        with zipfile.ZipFile(test_file, 'r') as zipf:
            content = zipf.read('content.xml').decode('utf-8')

        root_element = ET.fromstring(content)

        imported = MindMap()

        sheet = root_element.find('.//{urn:xmind:xmap:xmlns:content:2.0}sheet')
        assert sheet is not None, "未找到sheet元素"

        root_topic = sheet.find('.//{urn:xmind:xmap:xmlns:content:2.0}topic')
        assert root_topic is not None, "未找到根主题"

        def parse_topic(topic_elem, parent_id=None):
            title_elem = topic_elem.find('{urn:xmind:xmap:xmlns:content:2.0}title')
            label = title_elem.text if title_elem is not None and title_elem.text else "主题"

            if parent_id is None:
                node = imported.create_root(label)
            else:
                node = imported.add_child(parent_id, label)

            children_elem = topic_elem.find('{urn:xmind:xmap:xmlns:content:2.0}children')
            if children_elem is not None:
                topics_elem = children_elem.find('{urn:xmind:xmap:xmlns:content:2.0}topics')
                if topics_elem is not None:
                    for child_topic in topics_elem.findall('{urn:xmind:xmap:xmlns:content:2.0}topic'):
                        parse_topic(child_topic, node.id)

            return node

        parse_topic(root_topic)

        # 验证
        assert imported.root_id is not None, "根节点未导入"
        root = imported.get_node(imported.root_id)
        assert root.label == "测试根节点", f"根节点标签错误: {root.label}"
        assert len(root.children) == 3, f"子节点数量错误: {len(root.children)}"

        print("   ✓ XMind导出导入循环成功")
        return True

    finally:
        os.unlink(test_file)

if __name__ == "__main__":
    print("=" * 50)
    print("开始测试导出导入完整循环...")
    print("=" * 50 + "\n")

    try:
        test_json_cycle()
        test_freemind_cycle()
        test_opml_cycle()
        test_xmind_cycle()

        print("\n" + "=" * 50)
        print("✅ 所有导出导入循环测试通过！")
        print("=" * 50)

    except AssertionError as e:
        print(f"\n❌ 测试失败: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
