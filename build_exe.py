"""
构建Windows EXE可执行文件
使用PyInstaller打包MindMap应用
"""
import subprocess
import sys
import os
from pathlib import Path

def check_pyinstaller():
    """检查PyInstaller是否已安装"""
    try:
        import PyInstaller
        print(f"✓ PyInstaller已安装 (版本 {PyInstaller.__version__})")
        return True
    except ImportError:
        print("✗ PyInstaller未安装")
        print("正在安装PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        print("✓ PyInstaller安装完成")
        return True

def build_exe():
    """构建EXE文件"""
    print("\n" + "="*50)
    print("开始构建MindMap Windows应用程序")
    print("="*50 + "\n")

    # 检查PyInstaller
    if not check_pyinstaller():
        return False

    # 确定工作目录
    base_dir = Path(__file__).parent
    os.chdir(base_dir)

    # PyInstaller命令
    cmd = [
        "pyinstaller",
        "--name=MindMap",                    # 应用名称
        "--windowed",                        # 不显示控制台窗口
        "--onefile",                         # 打包成单个exe文件
        "--clean",                           # 清理临时文件
        "--noconfirm",                       # 覆盖输出目录而不询问
        # "--icon=icon.ico",                 # 如果有图标文件可以添加
        "--add-data=mindmap;mindmap",        # 包含mindmap包
        "--hidden-import=tkinter",           # 确保包含tkinter
        "--hidden-import=tkinter.filedialog",
        "--hidden-import=tkinter.messagebox",
        "--hidden-import=tkinter.colorchooser",
        "--hidden-import=xml.etree.ElementTree",
        "--hidden-import=zipfile",
        "--hidden-import=json",
        "--hidden-import=pathlib",
        "mindmap/__main__.py",               # 入口文件
    ]

    print("执行命令:")
    print(" ".join(cmd))
    print()

    try:
        # 执行打包
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)

        print("\n" + "="*50)
        print("✓ 构建成功！")
        print("="*50)
        print(f"\nEXE文件位置: {base_dir / 'dist' / 'MindMap.exe'}")
        print(f"文件大小: {(base_dir / 'dist' / 'MindMap.exe').stat().st_size / 1024 / 1024:.2f} MB")
        print("\n可以将dist目录下的MindMap.exe分发给其他用户使用")

        return True

    except subprocess.CalledProcessError as e:
        print("\n✗ 构建失败")
        print(f"错误信息: {e}")
        if e.stderr:
            print(f"详细错误:\n{e.stderr}")
        return False

def create_main_entry():
    """创建应用入口文件"""
    main_file = Path(__file__).parent / "mindmap" / "__main__.py"

    if not main_file.exists():
        print("创建入口文件 __main__.py...")
        content = '''#!/usr/bin/env python3
"""MindMap应用程序入口"""
import sys
from pathlib import Path

# 确保可以找到mindmap模块
if getattr(sys, 'frozen', False):
    # 打包后的环境
    application_path = Path(sys.executable).parent
else:
    # 开发环境
    application_path = Path(__file__).parent.parent

sys.path.insert(0, str(application_path))

from mindmap.app import run

if __name__ == "__main__":
    run()
'''
        main_file.write_text(content, encoding='utf-8')
        print("✓ 入口文件创建完成")
    else:
        print("✓ 入口文件已存在")

if __name__ == "__main__":
    print("MindMap Windows EXE构建工具")
    print("-" * 50)

    # 创建入口文件
    create_main_entry()

    # 构建EXE
    success = build_exe()

    if success:
        print("\n提示:")
        print("1. 第一次运行可能需要几秒钟启动")
        print("2. 可以创建桌面快捷方式方便使用")
        print("3. 如需更小的文件大小，可以使用--onedir模式")
        sys.exit(0)
    else:
        print("\n构建失败，请检查错误信息")
        sys.exit(1)
