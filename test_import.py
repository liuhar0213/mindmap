"""测试导入功能"""
import sys
import os
from pathlib import Path
import tempfile

# 设置UTF-8编码
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# 确保可以导入mindmap模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mindmap.model import MindMap

def test_freemind_format():
    """测试FreeMind格式"""
    print("1. 测试FreeMind格式...")

    # 创建测试文件
    test_content = '''<?xml version="1.0" encoding="UTF-8"?>
<map version="1.0.1">
    <node TEXT="根节点">
        <node TEXT="子节点1">
            <node TEXT="孙节点1"/>
        </node>
        <node TEXT="子节点2"/>
    </node>
</map>'''

    with tempfile.NamedTemporaryFile(mode='w', suffix='.mm', delete=False, encoding='utf-8') as f:
        f.write(test_content)
        test_file = f.name

    try:
        # 测试解析
        import xml.etree.ElementTree as ET
        tree = ET.parse(test_file)
        root_element = tree.getroot()

        # 创建思维导图
        mind_map = MindMap()

        def parse_node(node_elem, parent_id=None):
            label = node_elem.get('TEXT', '节点')

            if parent_id is None:
                node = mind_map.create_root(label)
            else:
                node = mind_map.add_child(parent_id, label)

            for child_elem in node_elem.findall('node'):
                parse_node(child_elem, node.id)

            return node

        root_node = root_element.find('node')
        if root_node is not None:
            parse_node(root_node)

        # 验证
        assert mind_map.root_id is not None, "根节点未创建"
        root = mind_map.get_node(mind_map.root_id)
        assert root.label == "根节点", f"根节点标签错误: {root.label}"
        assert len(root.children) == 2, f"子节点数量错误: {len(root.children)}"

        print("   ✓ FreeMind格式解析成功")

    finally:
        os.unlink(test_file)

def test_opml_format():
    """测试OPML格式"""
    print("2. 测试OPML格式...")

    # 创建测试文件
    test_content = '''<?xml version="1.0" encoding="UTF-8"?>
<opml version="2.0">
    <head>
        <title>测试思维导图</title>
    </head>
    <body>
        <outline text="根节点">
            <outline text="子节点1">
                <outline text="孙节点1"/>
            </outline>
            <outline text="子节点2"/>
        </outline>
    </body>
</opml>'''

    with tempfile.NamedTemporaryFile(mode='w', suffix='.opml', delete=False, encoding='utf-8') as f:
        f.write(test_content)
        test_file = f.name

    try:
        # 测试解析
        import xml.etree.ElementTree as ET
        tree = ET.parse(test_file)
        root_element = tree.getroot()

        # 创建思维导图
        mind_map = MindMap()

        body = root_element.find('body')
        assert body is not None, "未找到body元素"

        def parse_outline(outline_elem, parent_id=None):
            label = outline_elem.get('text', '大纲')

            if parent_id is None:
                node = mind_map.create_root(label)
            else:
                node = mind_map.add_child(parent_id, label)

            for child_elem in outline_elem.findall('outline'):
                parse_outline(child_elem, node.id)

            return node

        first_outline = body.find('outline')
        if first_outline is not None:
            parse_outline(first_outline)

        # 验证
        assert mind_map.root_id is not None, "根节点未创建"
        root = mind_map.get_node(mind_map.root_id)
        assert root.label == "根节点", f"根节点标签错误: {root.label}"
        assert len(root.children) == 2, f"子节点数量错误: {len(root.children)}"

        print("   ✓ OPML格式解析成功")

    finally:
        os.unlink(test_file)

def test_xmind_format():
    """测试XMind格式"""
    print("3. 测试XMind格式...")

    # 创建测试内容
    test_content = '''<?xml version="1.0" encoding="UTF-8"?>
<xmap-content xmlns="urn:xmind:xmap:xmlns:content:2.0">
    <sheet>
        <topic id="root">
            <title>根节点</title>
            <children>
                <topics type="attached">
                    <topic id="topic1">
                        <title>子节点1</title>
                        <children>
                            <topics type="attached">
                                <topic id="topic11">
                                    <title>孙节点1</title>
                                </topic>
                            </topics>
                        </children>
                    </topic>
                    <topic id="topic2">
                        <title>子节点2</title>
                    </topic>
                </topics>
            </children>
        </topic>
    </sheet>
</xmap-content>'''

    import zipfile
    with tempfile.NamedTemporaryFile(suffix='.xmind', delete=False) as f:
        test_file = f.name

    try:
        # 创建XMind压缩包
        with zipfile.ZipFile(test_file, 'w') as zipf:
            zipf.writestr('content.xml', test_content)

        # 测试解析
        import xml.etree.ElementTree as ET

        with zipfile.ZipFile(test_file, 'r') as zipf:
            content = zipf.read('content.xml').decode('utf-8')

        root_element = ET.fromstring(content)

        # 创建思维导图
        mind_map = MindMap()

        sheet = root_element.find('.//{urn:xmind:xmap:xmlns:content:2.0}sheet')
        assert sheet is not None, "未找到sheet元素"

        root_topic = sheet.find('.//{urn:xmind:xmap:xmlns:content:2.0}topic')
        assert root_topic is not None, "未找到根主题"

        def parse_topic(topic_elem, parent_id=None):
            title_elem = topic_elem.find('{urn:xmind:xmap:xmlns:content:2.0}title')
            label = title_elem.text if title_elem is not None and title_elem.text else "主题"

            if parent_id is None:
                node = mind_map.create_root(label)
            else:
                node = mind_map.add_child(parent_id, label)

            children_elem = topic_elem.find('{urn:xmind:xmap:xmlns:content:2.0}children')
            if children_elem is not None:
                topics_elem = children_elem.find('{urn:xmind:xmap:xmlns:content:2.0}topics')
                if topics_elem is not None:
                    for child_topic in topics_elem.findall('{urn:xmind:xmap:xmlns:content:2.0}topic'):
                        parse_topic(child_topic, node.id)

            return node

        parse_topic(root_topic)

        # 验证
        assert mind_map.root_id is not None, "根节点未创建"
        root = mind_map.get_node(mind_map.root_id)
        assert root.label == "根节点", f"根节点标签错误: {root.label}"
        assert len(root.children) == 2, f"子节点数量错误: {len(root.children)}"

        print("   ✓ XMind格式解析成功")

    finally:
        os.unlink(test_file)

def test_mmap_format():
    """测试MindManager格式"""
    print("4. 测试MindManager格式...")

    # 创建测试文件
    test_content = '''<?xml version="1.0" encoding="UTF-8"?>
<map xmlns="http://schemas.mindjet.com/MindManager/Application/2003" version="9.0">
    <CentralTopic>
        <Text>根节点</Text>
        <Topic>
            <Text>子节点1</Text>
            <Topic>
                <Text>孙节点1</Text>
            </Topic>
        </Topic>
        <Topic>
            <Text>子节点2</Text>
        </Topic>
    </CentralTopic>
</map>'''

    with tempfile.NamedTemporaryFile(mode='w', suffix='.mmap', delete=False, encoding='utf-8') as f:
        f.write(test_content)
        test_file = f.name

    try:
        # 测试解析
        import xml.etree.ElementTree as ET
        tree = ET.parse(test_file)
        root_element = tree.getroot()

        # 创建思维导图
        mind_map = MindMap()

        ns = {'mm': 'http://schemas.mindjet.com/MindManager/Application/2003'}

        def parse_topic(topic_elem, parent_id=None):
            text_elem = topic_elem.find('.//mm:Text', ns)
            if text_elem is not None and text_elem.text:
                label = text_elem.text
            else:
                label = topic_elem.get('Text', '主题')

            if parent_id is None:
                node = mind_map.create_root(label)
            else:
                node = mind_map.add_child(parent_id, label)

            for child_elem in topic_elem.findall('mm:Topic', ns):
                parse_topic(child_elem, node.id)

            return node

        central_topic = root_element.find('.//mm:CentralTopic', ns)
        assert central_topic is not None, "未找到中央主题"

        parse_topic(central_topic)

        # 验证
        assert mind_map.root_id is not None, "根节点未创建"
        root = mind_map.get_node(mind_map.root_id)
        assert root.label == "根节点", f"根节点标签错误: {root.label}"
        assert len(root.children) == 2, f"子节点数量错误: {len(root.children)}"

        print("   ✓ MindManager格式解析成功")

    finally:
        os.unlink(test_file)

if __name__ == "__main__":
    print("=" * 50)
    print("开始测试导入功能...")
    print("=" * 50 + "\n")

    try:
        test_freemind_format()
        test_opml_format()
        test_xmind_format()
        test_mmap_format()

        print("\n" + "=" * 50)
        print("✅ 所有导入测试通过！")
        print("=" * 50)

    except AssertionError as e:
        print(f"\n❌ 测试失败: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
