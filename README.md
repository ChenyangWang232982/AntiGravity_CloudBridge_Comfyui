# ComfyUI Codex Bridge

在云端 ComfyUI 工作流里添加 **Codex Prompt (Local Bridge)** 节点。节点通过 SSH 隧道把文本指令和参考图发给本机 Codex，然后将返回的文字交给 Anima 的文本编码节点。

```text
云端 ComfyUI 节点 → 云端 127.0.0.1:18787
                   → SSH 反向隧道 → 本机 127.0.0.1:8787 → Codex CLI
```

下面假设你能从 Windows 用 SSH 登录云服务器，且 ComfyUI 与 SSH 服务在同一个网络空间。云端 ComfyUI 跑在 Docker 时，要让反向转发入口出现在容器可访问的网络空间里，宿主机和容器的回环地址各自独立。

## 1. 在本机启动桥接

在这个仓库目录打开 PowerShell。第一次运行先生成一个桥接专用密钥，并保存到你自己的密码管理器中。云端 ComfyUI 启动时也要使用这个值。

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
codex login status
$env:CODEX_BRIDGE_TOKEN = Read-Host "粘贴桥接密钥"
python bridge.py
```

本机桥接仅使用 Python 标准库，调用已经登录的 Codex CLI。每次请求使用一个临时目录。提示词和可选参考图会作为该次请求的输入发送给 Codex。

## 2. 从本机打开反向隧道

另开一个 PowerShell 窗口，替换为你平时登录云服务器用的地址，保持窗口运行。原来访问 ComfyUI 网页的端口映射可以继续使用。

```powershell
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -R 127.0.0.1:18787:127.0.0.1:8787 user@server
```

## 3. 安装到云端 ComfyUI

在云端的 `ComfyUI/custom_nodes` 里创建 `codex_cloud_bridge` 文件夹，把这个仓库的 `__init__.py` 和 `nodes.py` 复制进去。桥接程序 `bridge.py` 在 Windows 上运行。

桥接密钥可以在节点的 `bridge_token` 字段填写，也可以在启动 ComfyUI 的终端通过环境变量提供。下面是环境变量的设置方式，`python main.py` 是直接从 ComfyUI 目录启动的示例。

```bash
read -rsp '桥接密钥: ' CODEX_BRIDGE_TOKEN
echo
export CODEX_BRIDGE_TOKEN
python main.py
```

刷新网页，搜索 **Codex Prompt (Local Bridge)**。节点需要接两条线：

- `text` 接上游文本节点的 `STRING` 输出。文本作为给 Codex 的指令，比如「根据参考图写一段中文人物描述」。
- `reference_image` 接 **Load Image** 等节点的 `IMAGE` 输出，每次输入一张图片。

可选的 `bridge_token` 填本机桥接服务的密钥。填了就优先使用节点里的值，留空时读取云端的 `CODEX_BRIDGE_TOKEN`。节点字段会随工作流保存，分享或导出工作流前请清空它。

把输出 **prompt** 连到 Anima 的文本编码节点，点 **Queue** 运行。

从带 `instruction` 文本框的版本更新时，只需替换云端的 `nodes.py`，重启 ComfyUI 并刷新网页。已有工作流需要把原来在框里写的指令放到上游文本节点，再连上文本和图片。

## 检查隧道

在 ComfyUI 所在的云端环境，用同一个桥接密钥发一条测试请求。返回中应有 `text`。

```bash
curl -fsS --max-time 135 http://127.0.0.1:18787/rewrite \
  -H "Authorization: Bearer $CODEX_BRIDGE_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"anime traveler, paper lantern, rainy night"}'
```

无法连接时，检查本机桥接程序和 SSH 窗口是否仍在运行。收到 `401` 时，检查两端的桥接密钥是否一致。收到 `502` 时，先在本机运行 `codex login status` 确认 CLI 已登录。

需要调整端口时，本机桥接读取 `CODEX_BRIDGE_LOCAL_PORT`，云端节点读取 `CODEX_BRIDGE_REMOTE_PORT`。SSH 的 `-R` 参数也要同步修改。
