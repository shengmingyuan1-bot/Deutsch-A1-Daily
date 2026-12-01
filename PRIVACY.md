# Privacy / 隐私

The public technical preview creates its own empty SQLite database on startup. It does not import the private edition's database, browser storage or course pack. Only backups carrying this demo pack's identifier are accepted. Do not manually point it at a personal database or rename private backups to bypass this check.

Study records and drafts remain in the configured local database, its revision history and a browser local-storage copy. Exported JSON contains learning records: keep it private. There is no analytics SDK, third-party font/CDN or enabled online speech adapter. Clicking a speech control displays a disabled notice; it sends no text to a speech provider. Official resource links leave the local application when clicked.

Listening is restricted to loopback (127.0.0.1:8766). LAN/public binds are rejected; there is no remote/mobile sharing mode. The local process has no separate user login: other software running as you can access your local records, so protect your operating-system account. The local server's access logs omit TTS query strings, but logs and any screenshots still need review before sharing. No database, logs, browser exports or real learner screenshots belong in a public release.

公开候选版默认关闭语音，不向在线语音服务发送文本。学习数据保存在本机 SQLite、历史表及浏览器副本中；导出备份也含个人数据。不要公开这些文件。手动修改路径或导入标识可能绕过隔离约定，请保留默认设置。
