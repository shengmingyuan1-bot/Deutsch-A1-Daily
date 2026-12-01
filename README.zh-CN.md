# Deutsch A1 Daily

[English](README.md) · [内容来源](CONTENT_SOURCES.md) · [内容许可状态](CONTENT_LICENSE.md) · [语音审查](docs/SPEECH_REVIEW.md)

**v0.1.0，公开源码预览版。尚未授予代码或教学内容的开源许可；适用权利保留，详见 CONTENT_LICENSE.md。** 界面仍为简体中文。

本目录与个人学习版分开。保留通用学习视图、28天计划组件、计时、SQLite记录与冲突处理；**不包含旧私人题库**。当前仅有本轮新写的1个主题、6条词汇和1篇邮件示例，28天会重复演示材料，不是完整A1备考课程，也不是官方真题产品。

架构：`web/` 是原生 HTML/CSS/JavaScript；`main.py` 提供 Python 本地 HTTP 服务；`database.py` 初始化 SQLite；`study_storage.py` 管理版本及冲突；`voice_service.py` 提供可替换语音边界。没有附带前端框架、CDN、第三方字体或 JavaScript 依赖包。协议与商业化建议见 [许可方案比较](docs/LICENSE_OPTIONS.md)，须由所有者决定。

## 安装和运行

需要包含SQLite的Python3.10+；公开技术候选版没有第三方运行依赖：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

访问 `http://127.0.0.1:8766/`。个人版通常使用8765端口。本版使用单独的 `data/public-study.db`、浏览器存储键、题库ID及 `A1_DAILY_PUBLIC_*` 环境变量，不继承个人版的配置变量。首次启动自动建空库；**不要复制或导入个人版数据库、学习导出或音频**。缺少本版题库ID的导入会被拒绝。

支持 `--port`、`--no-browser`、`--init-db`、`--version`；`--host`仅接受本机地址。已移除局域网/公网监听和手机远程共享，不得自行转发端口作为公网服务。不会修改防火墙或部署云端。

## 语音默认关闭

个人版现有Edge TTS、男女声、缓存和界面未被替换。本候选版**不安装Edge库、不含Edge适配器、不默认请求在线服务、不附带模型/MP3，也不读取旧音频缓存**。点击播放只显示明确说明。

`voice_service.py` 提供统一请求/供应商协议和默认关闭实现。系统语音、Piper和Azure仅为后续选项，当前均未接入。实际听力训练须在授权明确、接入供应商后再验证；不能把当前候选版描述为具备可用在线朗读。

## 版权与发布条件

官方资料只保留链接。旧材料因来源/再分发权未核验，整体排除，不能据此断言旧材料已经侵权。新演示内容依照通用初学者能力新写，不以修改官方试题少量词汇的方式替换。新内容随源码预览公开，尚未授予复用许可；语言质量与课程扩展仍需后续审校。

阅读 `CONTENT_SOURCES.md`、`CONTENT_LICENSE.md`、`THIRD_PARTY_NOTICES.md`、`docs/SPEECH_REVIEW.md`。不替第三方授权；未添加根目录LICENSE。代码、原创示例、第三方资源和在线服务分别处理。

此前个人项目的“待审核源码”ZIP仍可能含旧题库，不能当作本分离版本直接公开。本次只发布此目录白名单内的源码；个人数据、旧包和私人审核报告均不得上传。公开源码不等于已获准自由复用。

## 测试及路线

```powershell
python -X utf8 -m unittest discover -s tests -v
node tests/test_sync.cjs
node tests/test_metrics.cjs
node tests/test_demo.cjs
python tools/audit_release.py
```

测试只用临时数据库和测试用语音桩，不联网生成音频。下一步先确认代码/示例内容许可，再独立编写完整课程、选择已审查的语音服务，最后验证真实手机及未来PWA/云端。英文文档不是英文界面；其他语言、语音适配器、PWA和云端都不作为已完成能力宣传。

## 截图说明

当前没有附带截图。请按 [截图规范](docs/screenshots/README.md) 使用独立演示数据，检查页面、浏览器边框与图片元数据中的个人信息。不要使用个人学习版或官方教材页面的截图充当可公开素材。
