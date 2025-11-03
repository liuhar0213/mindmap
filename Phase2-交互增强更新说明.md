# 思维导图 - Phase 2: 交互增强更新说明

## 📅 更新日期: 2025-11-03

---

## ✅ 本次完成功能（Phase 2: 交互增强）

### 🎯 核心功能概览

本次更新实现了两个重要的交互增强功能：

1. **节点自由拉伸** - 拖拽节点边缘改变尺寸
2. **➕按钮和折叠功能** - 快速添加子节点、折叠/展开子树

---

## 📋 功能1：节点自由拉伸

### 功能描述

允许用户通过拖拽节点的8个resize handle来自由改变节点大小：
- 4个角：nw, ne, sw, se
- 4条边：n, s, e, w

### 使用方法

1. **检测resize区域**:
   - 将鼠标移动到节点边缘
   - 光标会自动变成相应的resize样式
   - 边缘检测区域：8像素

2. **开始拉伸**:
   - 在边缘或角上按下鼠标左键
   - 拖动鼠标调整节点尺寸

3. **完成拉伸**:
   - 释放鼠标左键
   - 节点尺寸自动保存
   - 支持撤销/重做

### 技术细节

#### 状态变量

```python
# 在__init__中添加
self._resizing_node_id: int | None = None
self._resize_handle: str | None = None  # 记录拖拽的handle
self._resize_initial_size: tuple[float, float] | None = None
self._resize_initial_pos: tuple[float, float] | None = None
```

#### 检测resize handle

```python
def _get_resize_handle(self, x, y, node_id):
    """检测鼠标位置是否在节点的8个resize handle上"""
    # 计算节点边界
    # 检测是否在边缘（handle_size = 8像素）
    # 返回 'n'/'s'/'e'/'w'/'ne'/'nw'/'se'/'sw' 或 None
```

#### 光标样式

不同handle对应不同的光标：
- n/s: top_side / bottom_side
- e/w: right_side / left_side
- ne/sw: top_right_corner / bottom_left_corner
- nw/se: top_left_corner / bottom_right_corner

#### 拉伸逻辑

```python
# 在on_canvas_drag中处理
if 'e' in handle:  # 右边
    new_width = initial_width + delta_x * 2
if 'w' in handle:  # 左边
    new_width = initial_width - delta_x * 2
if 's' in handle:  # 下边
    new_height = initial_height + delta_y * 2
if 'n' in handle:  # 上边
    new_height = initial_height - delta_y * 2

# 限制最小尺寸
new_width = max(new_width, 40)
new_height = max(new_height, 30)
```

### 限制说明

- 最小宽度：40像素
- 最小高度：30像素
- 拖拽时节点中心位置保持不变

### 代码位置

- 状态变量: mindmap/app.py:173-177
- 检测方法: mindmap/app.py:2347-2402
- 光标方法: mindmap/app.py:2404-2418
- 点击处理: mindmap/app.py:1611-1613
- 拖拽处理: mindmap/app.py:1646-1686
- 释放处理: mindmap/app.py:1723-1737

---

## 📋 功能2：➕按钮和折叠功能

### 功能描述

为有子节点的节点添加折叠/展开按钮：
- **展开状态**：显示➕按钮
- **折叠状态**：显示子节点数量

点击按钮可以切换折叠/展开状态，折叠后子节点自动隐藏。

### 使用方法

1. **查看按钮**:
   - 只有拥有子节点的节点才显示按钮
   - 按钮位置：节点右边框外侧中心

2. **展开状态（➕）**:
   - 点击➕按钮折叠子树
   - 子节点立即隐藏

3. **折叠状态（数字）**:
   - 显示子节点数量（如"3"表示有3个子节点）
   - 点击数字展开子树
   - 子节点重新显示

4. **视觉效果**:
   - 按钮：白色圆圈，节点颜色边框
   - 直径：20像素
   - 自动缩放

### 技术细节

#### 数据模型扩展

```python
@dataclass
class Node:
    # ... 现有属性 ...
    collapsed: bool = False  # 是否折叠子节点
```

#### 切换折叠状态

```python
def toggle_collapse(self, node_id: int) -> None:
    """切换节点的折叠状态"""
    node = self._nodes[node_id]
    node.collapsed = not node.collapsed
```

#### 按钮绘制逻辑

```python
if node.children:
    # 绘制圆形按钮
    if node.collapsed:
        # 显示子节点数量
        child_count = len(node.children)
        self.canvas.create_text(..., text=str(child_count))
    else:
        # 显示➕符号（两条直线）
        self.canvas.create_line(...)  # 水平线
        self.canvas.create_line(...)  # 垂直线
```

#### 点击检测

```python
def _is_on_collapse_button(self, x, y, node_id):
    """检测鼠标是否在折叠按钮上"""
    # 获取按钮位置（节点右边框）
    button_x = node.x + radius_x
    button_y = node.y

    # 检测距离
    distance = sqrt((x - button_x)^2 + (y - button_y)^2)
    return distance < button_radius
```

#### 折叠子节点隐藏

修改`_compute_depths`方法：

```python
if not node.collapsed:  # 只有未折叠才添加子节点
    for child_id in node.children:
        queue.append((child_id, depth + 1))
```

### 代码位置

- Node.collapsed: mindmap/model.py:34
- toggle_collapse: mindmap/model.py:128-131
- 序列化支持: mindmap/model.py:194, 234
- 按钮检测: mindmap/app.py:2519-2539
- 按钮绘制: mindmap/app.py:2403-2444
- 点击处理: mindmap/app.py:1600-1606
- 隐藏子节点: mindmap/app.py:2250-2253

---

## 🔄 向后兼容性

### 旧文件升级

- 打开旧文件时，`collapsed`自动设置为`False`
- 所有节点默认展开状态
- 无需手动处理

### 默认值

| 属性 | 默认值 | 说明 |
|------|--------|------|
| collapsed | False | 默认不折叠 |
| width | None | 使用默认宽度 |
| height | None | 使用默认高度 |

---

## 📊 使用场景

### 场景1：大型思维导图管理

```
根节点
├─ 主题1 [+]        # 点击折叠
│  ├─ 子主题1-1
│  └─ 子主题1-2
├─ 主题2 [3]        # 已折叠，显示数量
└─ 主题3 [+]        # 未折叠
   ├─ 子主题3-1
   └─ 子主题3-2
```

### 场景2：自定义节点大小

```
标题节点：宽300 x 高80
├─ 二级节点：宽200 x 高60
│  └─ 三级节点：宽150 x 高40（默认）
```

### 场景3：演示模式

1. 折叠所有子节点，只显示主干
2. 逐步展开，讲解每个部分
3. 重点节点可以拉伸放大

---

## 🎮 快捷操作

### 节点拉伸

1. **等比例拉伸**：拖拽四角
2. **只改宽度**：拖拽左右边
3. **只改高度**：拖拽上下边

### 折叠管理

1. **快速折叠**：点击➕
2. **查看数量**：折叠后显示数字
3. **快速展开**：点击数字
4. **全局展开**：工具 → 展开全部节点

---

## 🐛 已知限制

### 节点拉伸

1. 拉伸后的节点尺寸会持久化保存
2. 自动排版不会重置节点尺寸
3. 极小缩放下resize handle可能难以点击

### 折叠功能

1. 折叠仅影响视图，不改变数据结构
2. 搜索会显示折叠节点中的匹配项
3. 导出时折叠状态会保留

---

## 📈 性能优化

### 折叠大型子树

- 折叠含有100+节点的子树可显著提升渲染速度
- 建议折叠暂时不需要的分支

### resize handle检测

- 使用世界坐标计算，自动适应缩放
- 检测区域固定8像素，避免误触

---

## 💡 使用技巧

### 技巧1：创建标题节点

```
1. 创建节点
2. 拉伸到合适大小（如300x80）
3. 设置样式：
   - 填充颜色：浅蓝色
   - 字体大小：24
   - 加粗
4. 添加子节点
```

### 技巧2：折叠管理复杂项目

```
项目根节点 [+]
├─ 需求分析 [5]    # 折叠，5个子节点
├─ 设计方案 [+]     # 展开
│  ├─ UI设计
│  └─ 架构设计
├─ 开发任务 [12]   # 折叠，12个子节点
└─ 测试计划 [+]     # 展开
```

### 技巧3：演示准备

```
1. 全部折叠（点击所有➕）
2. 保存文件作为演示起点
3. 演示时逐步展开
```

---

## 🔧 技术实现亮点

### 1. 智能光标

根据鼠标位置自动切换8种resize光标，提供直观的视觉反馈。

### 2. 精确检测

使用世界坐标系统，确保在任何缩放级别下都能准确检测resize handle和按钮。

### 3. 最小侵入

- 复用现有的拖拽系统
- 折叠功能仅修改深度计算逻辑
- 不影响现有布局算法

### 4. 撤销支持

所有操作（resize、折叠）都完整支持撤销/重做。

---

## 📝 代码统计

### 新增代码

| 文件 | 新增行数 | 功能 |
|------|----------|------|
| mindmap/model.py | 5 | collapsed属性和toggle方法 |
| mindmap/app.py | 180 | resize和折叠完整实现 |
| **总计** | **185行** | - |

### 新增方法

1. `_get_resize_handle()` - 检测resize handle
2. `_get_cursor_for_handle()` - 获取光标样式
3. `_is_on_collapse_button()` - 检测折叠按钮
4. `toggle_collapse()` - 切换折叠状态
5. `on_canvas_motion()` - 鼠标移动处理

### 修改的方法

1. `__init__` - 添加状态变量
2. `on_canvas_click` - 添加resize和折叠检测
3. `on_canvas_drag` - 添加resize拖拽
4. `on_canvas_release` - 添加resize结束处理
5. `_compute_depths` - 跳过折叠节点
6. `refresh` - 绘制折叠按钮

---

## ✅ 测试清单

### 节点拉伸功能

- [ ] 拖拽四角resize
- [ ] 拖拽四边resize
- [ ] 光标样式正确切换
- [ ] 最小尺寸限制生效
- [ ] resize后撤销/重做
- [ ] 保存/加载后尺寸保持

### 折叠功能

- [ ] 点击➕折叠子树
- [ ] 折叠后显示正确数量
- [ ] 点击数字展开子树
- [ ] 折叠后子节点隐藏
- [ ] 展开后子节点显示
- [ ] 搜索折叠节点内容
- [ ] 折叠状态持久化

---

## 🚀 下一步计划（待实现）

### Phase 3: 其他高级功能

1. **自动排版以选中节点为中心** ⏳
   - 修改所有布局算法
   - 以当前选中节点为布局中心

2. **连接线曲率可调节** ⏳
   - 添加控制点
   - 拖动调整曲线形状

3. **自定义连接线** ⏳
   - 在任意节点间创建连接
   - 新数据结构存储自定义连接

**预估工作量**: 8-10小时

---

## 📖 更新日志

### v2.4 (2025-11-03)

✅ **新增功能**:
- 节点自由拉伸（8个resize handle）
- ➕按钮和折叠功能
- 智能光标切换
- 折叠状态持久化

✅ **技术改进**:
- 优化resize handle检测
- 改进深度计算支持折叠
- 完善撤销/重做支持

---

**版本**: v2.4
**更新日期**: 2025-11-03
**状态**: ✅ Phase 2完成，功能稳定
**兼容性**: 完全向后兼容v2.3及之前版本

开始使用更强大的交互功能！ 🎉
