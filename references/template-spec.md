# 模板开发规范

## 概述

视频模板是纯 HTML+CSS 文件，通过 Playwright headless 浏览器渲染为 PNG 帧画面。模板使用 `{{variable}}` 语法进行变量替换。

## 目录结构

```
templates/
└── template_name/
    ├── template.html      # 必需：HTML 模板文件
    └── preview.png        # 可选：模板预览图
```

命名规范：
- 目录名格式：`template_N_style`，N 为编号，style 为风格描述
- 使用小写字母、数字和下划线

## HTML 模板规范

### Meta 标签

每个模板必须在 `<head>` 中声明媒体尺寸：

```html
<meta name="template:media-width" content="1024">
<meta name="template:media-height" content="1024">
```

### 变量 DSL

| 语法 | 说明 | 示例 |
|------|------|------|
| `{{sentence}}` | 当前句子文案 | 必需 |
| `{{image_path}}` | 配图本地路径（file:// URL） | 必需（图片类模板） |
| `{{author}}` | 作者名 | 可选，默认空 |
| `{{brand}}` | 品牌名 | 可选，默认空 |
| `{{frame_index}}` | 当前帧序号 | 自动注入 |
| `{{width}}` | 视频宽度 | 自动注入 |
| `{{height}}` | 视频高度 | 自动注入 |
| `{{font_path_serif}}` | 思源宋体路径（file:// URL） | 自动注入 |
| `{{font_path_sans}}` | 思源黑体路径（file:// URL） | 自动注入 |
| `{{font_path_din}}` | DIN Alternate 路径（file:// URL） | 自动注入 |

### 变量替换规则

1. `{{image_path}}` 替换为 `file://` 绝对路径，用于 `<img src>` 
2. `{{sentence}}` 直接替换为文案文本
3. `{{author}}` 和 `{{brand}}` 如未提供则替换为空字符串
4. `{{width}}` 和 `{{height}}` 根据 orientation 参数自动注入

### 模板示例

```html
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="template:media-width" content="1024">
<meta name="template:media-height" content="1024">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    width: {{width}}px;
    height: {{height}}px;
    overflow: hidden;
    font-family: 'SourceHanSerifSC', serif;
  }
  .container {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
  }
  .image {
    width: 100%;
    height: 70%;
    object-fit: cover;
  }
  .text {
    padding: 40px;
    font-size: 36px;
    line-height: 1.6;
    text-align: center;
    color: #333;
  }
</style>
</head>
<body>
  <div class="container">
    <img class="image" src="{{image_path}}" alt="">
    <div class="text">{{sentence}}</div>
  </div>
</body>
</html>
```

## 横屏/竖屏自适应

模板通过 `{{width}}` 和 `{{height}}` 变量自适应尺寸：

| Orientation | Width | Height |
|-------------|-------|--------|
| portrait | 1080 | 1920 |
| landscape | 1920 | 1080 |

CSS 建议：
- 使用 `{{width}}px` 和 `{{height}}px` 设置 body 尺寸
- 使用 flexbox/grid 布局，避免固定定位
- 文字大小使用相对单位或根据方向调整
- 图片使用 `object-fit: cover` 确保填充

## 字体规范

内置字体位于 `assets/fonts/`：

| 字体 | 文件 | 适用风格 |
|------|------|----------|
| 思源宋体 | SourceHanSerifSC-Regular.otf | 文艺、情感类 |
| 思源黑体 | SourceHanSansSC-Regular.otf | 商务、专业类 |
| DIN Alternate | DINAlternate-Bold.otf | 现代、简约类 |

CSS 引用方式：

```css
@font-face {
  font-family: 'SourceHanSerifSC';
  src: url('file:///path/to/assets/fonts/SourceHanSerifSC-Regular.otf');
  font-weight: normal;
}
```

注意：渲染时字体路径会被替换为绝对路径。

## 设计建议

1. **文字可读性**：确保文字与背景有足够对比度
2. **安全区域**：重要内容避免放在边缘（可能被裁切）
3. **图片占位**：图片区域使用 `object-fit: cover`，确保无空白
4. **文字长度**：设计时考虑 15-30 字的文案长度
5. **避免动画**：模板渲染为静态 PNG，CSS 动画无效
6. **背景色**：始终设置 body 背景色，避免透明
