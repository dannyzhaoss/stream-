# 产品介绍页 (intro_robust.html) 编辑指南

本文件 (`intro_robust.html`) 采用了**邮件级 HTML (Email HTML)** 编码规范。这是为了确保内容在各种严格的 CMS（内容管理系统）、微信公众号编辑器或第三方发布平台中能保持样式不丢失、布局不崩坏。

如果您需要修改此文件，请务必遵守以下**核心原则**：

## 1. 核心原则：Inline Styles Only (仅内联样式)

❌ **严禁使用**：
- `<style>` 标签块（CMS 可能会直接过滤掉整个标签）。
- 外部 CSS 文件链接 (`<link rel="stylesheet">`)。
- CSS 类名选择器 (如 `.my-class { ... }`)。

✅ **必须使用**：
- 将所有样式直接写在元素的 `style="..."` 属性中。

**示例：**
```html
<!-- 错误写法 -->
<style>.title { color: red; }</style>
<div class="title">标题</div>

<!-- 正确写法 -->
<div style="color: red; font-size: 20px; font-weight: bold;">标题</div>
```

## 2. 布局原则：Table Layout (表格布局)

虽然现代网页推荐使用 Flexbox 或 Grid，但在富文本编辑器中，`<table>` 是兼容性最强的布局方式，尤其是多列布局。

- **多列布局**：使用 `<table>` + `<tr>` + `<td>`。
- **间距**：使用 `cellpadding` 或 `<td>` 的 `padding` 样式，尽量少用 `margin`（某些客户端对 margin 支持不佳）。
- **宽度**：尽量使用百分比 `%` (如 `width="33%"`) 以适配移动端。

**示例 (三列布局)：**
```html
<table width="100%" border="0" cellspacing="10" cellpadding="0">
    <tr>
        <td width="33%" valign="top" style="...">内容1</td>
        <td width="33%" valign="top" style="...">内容2</td>
        <td width="33%" valign="top" style="...">内容3</td>
    </tr>
</table>
```

## 3. 样式兼容性清单

为了确保“所见即所得”，请仅使用最基础的 CSS 属性：

| 属性类别 | ✅ 推荐使用 (安全) | ⚠️ 慎用/不推荐 (易丢失) |
| :--- | :--- | :--- |
| **文字** | `color`, `font-size`, `font-weight`, `line-height`, `text-align` | `text-shadow`, 复杂字体栈 |
| **盒模型** | `padding`, `border`, `width`, `background-color` | `margin` (尤其是负边距), `box-shadow` (部分支持) |
| **布局** | `display: block`, `display: inline-block` | `display: flex`, `display: grid`, `float`, `position` |
| **背景** | 纯色背景 (`#ffffff`) | 渐变 (`linear-gradient`), 背景图片 (`background-image`) |

## 4. 图片与图标

- **图片**：必须使用 `<img>` 标签，不要用 `background-image`。
- **图标**：推荐使用 Emoji (如 🚀, 🛡️) 或纯图片。不要依赖 FontAwesome 等字体图标库，因为无法引入外部字体文件。

## 5. 移动端适配

由于不能使用 `@media` 查询（媒体查询通常写在 `<style>` 中），我们需要通过“流式布局”来做简单的适配：

- 容器宽度不要写死 `800px`，而是写 `max-width: 800px; width: 100%;`。
- 表格宽度设为 `width="100%"`。

## 6. 总结：如何新增一个章节？

如果您想复制现有的格式新增一个章节，请遵循此模板：

```html
<!-- 章节标题 -->
<h3 style="border-left: 4px solid #1890ff; padding-left: 10px; color: #333; font-size: 20px; margin-top: 30px;">
    新章节标题
</h3>

<!-- 文本段落 -->
<p style="text-align: justify; color: #666; line-height: 1.6;">
    这里是正文内容。重点内容可以用 <strong style="color: #1890ff;">加粗变色</strong>。
</p>

<!-- 如果需要分列，复制上面的 table 结构 -->
```
