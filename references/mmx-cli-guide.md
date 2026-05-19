# mmx CLI 使用指南

mmx CLI 是 MiniMax API 的命令行工具，提供 AI 图片生成和语音合成能力。

## 安装与验证

```bash
# 验证安装
mmx --version

# 配置 API Key（首次使用）
mmx config set api-key <your-api-key>
```

## 图片生成

### 命令格式

```bash
mmx image generate \
  --prompt "<english prompt>" \
  --width <width> \
  --height <height> \
  --out <output_path>
```

### 参数说明

| 参数 | 必填 | 说明 |
|------|------|------|
| --prompt | 是 | 图片描述，建议使用英文，效果更好 |
| --width | 否 | 图片宽度，范围 512-2048，须为 8 的倍数 |
| --height | 否 | 图片高度，范围 512-2048，须为 8 的倍数 |
| --aspect-ratio | 否 | 宽高比（如 16:9, 1:1），被 --width/--height 覆盖 |
| --out | 否 | 保存到指定文件路径（单张图片） |
| --out-dir | 否 | 保存到指定目录 |
| --n | 否 | 生成数量，默认 1 |
| --seed | 否 | 随机种子，用于复现结果 |
| --prompt-optimizer | 否 | 自动优化 prompt 以获得更好效果 |
| --response-format | 否 | 响应格式：url（下载）或 base64（内嵌） |

### 示例

```bash
mmx image generate \
  --prompt "A serene mountain landscape at sunset, golden light, cinematic composition, 4k" \
  --width 1024 \
  --height 1024 \
  --out output/images/frame_001.png
```

### Prompt 编写建议

- 使用英文描述，AI 图片模型对英文理解更准确
- 包含场景、主体、光线、风格等要素
- 添加质量关键词：`cinematic`, `4k`, `detailed`, `professional`
- 避免过于抽象的描述，具体场景效果更好

## 语音合成 (TTS)

### 命令格式

```bash
mmx speech synthesize \
  --text "<text>" \
  --voice "<voice_id>" \
  --out <output_path>
```

### 参数说明

| 参数 | 必填 | 说明 |
|------|------|------|
| --text | 是 | 要合成的文本内容（最多 10k 字符） |
| --text-file | 否 | 从文件读取文本（- 表示 stdin） |
| --voice | 否 | 音色 ID，默认 English_expressive_narrator |
| --model | 否 | 模型：speech-2.8-hd / speech-2.6 / speech-02 |
| --speed | 否 | 语速倍率 |
| --volume | 否 | 音量级别 |
| --pitch | 否 | 音调调整 |
| --format | 否 | 音频格式：mp3, wav, flac, opus 等，默认 mp3 |
| --sample-rate | 否 | 采样率，默认 32000 |
| --out | 否 | 保存音频到文件 |
| --language | 否 | 语言增强（如 zh, en） |
| --subtitles | 否 | 包含字幕时间数据 |

### 查询可用音色

```bash
mmx speech voices
mmx speech voices --language chinese
mmx speech voices --output json
```

### 示例

```bash
mmx speech synthesize \
  --text "在远方的山巅，金色的阳光洒满大地" \
  --voice "Chinese_Male_zhiboshuangkuai" \
  --out output/audio/segment_001.mp3
```

## 超时处理

mmx CLI 默认超时 300 秒，可通过全局参数调整：

```bash
mmx --timeout 120 speech synthesize --text "hello" --out hello.mp3
```

## 错误处理

| 错误 | 原因 | 处理 |
|------|------|------|
| API key invalid | API Key 未配置或无效 | 运行 `mmx auth login` |
| Rate limit exceeded | 请求频率超限 | 等待后重试 |
| Timeout | 生成超时 | 增加 --timeout 或重试 |
| Insufficient quota | API 额度不足 | 充值或更换 Key |

## 串行调用约束

在 2C2G 服务器上，mmx CLI 必须串行调用：

1. 一次只运行一个 mmx 命令
2. 等待当前命令完成后再执行下一个
3. 不要使用后台并行执行（`&` 或 `xargs -P`）
4. 每次调用约占用 20-30MB 内存，串行可避免内存叠加
