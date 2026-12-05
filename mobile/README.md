# iPhone 测试服务

在常在线的 Linux 主机上运行单个 Python 服务，Caddy 负责 HTTPS 和个人登录。域名的 DNS 记录应指向该主机，开放 TCP 80 和 443，Python 端口保持仅本机可访问。

1. 安装 Caddy。在项目的 Python 虚拟环境安装 pywebpush。用 openssl ecparam -name prime256v1 -genkey -noout 生成私钥并保存为仅服务账户可读的 PEM 文件。用对应公钥的 65 字节未压缩 EC 点作 URL-safe Base64 编码（无填充），作为 PAL_VAPID_PUBLIC。
2. 给 Python 服务设置 PAL_VAPID_PRIVATE（私钥文件路径）、PAL_VAPID_PUBLIC、PAL_VAPID_CONTACT（mailto: 联系地址）、PAL_PUBLIC_ORIGIN（完整 HTTPS 来源，无尾斜杠）、PAL_BACKGROUND_LIFE=1 和 TZ=America/Los_Angeles。测试环境设置 PAL_MOCK_AI=1，PAL_DB 指向单独的测试 SQLite 文件。运行 python3 server.py。
3. 给 Caddy 设置 PAL_HOST（域名）、PAL_PASSWORD_HASH（用 caddy hash-password 交互生成）、PAL_ASSET_DIR（mobile 的绝对路径），使用此目录的 Caddyfile 启动。登录名为 owner。正式持续运行时，用系统服务管理这两个进程。
4. 在 iPhone 的 Safari 中打开 https://你的域名/mobile 并登录，添加到主屏幕。打开主屏幕版，点「开启通知」。在 Mac 浏览器打开同一地址即可使用同一测试账户。桌面原生应用目前仍使用本机数据库。
