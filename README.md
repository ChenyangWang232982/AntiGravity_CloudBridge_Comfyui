# ComfyUI Antigravity Desktop Bridge

在云端 ComfyUI 工作流里添加 **Antigravity Prompt (Desktop Bridge)** 节点。节点通过 SSH 隧道把文本指令和参考图交给你电脑上运行的 **Google Antigravity 桌面软件**。桌面插件用内置的 `agentapi` 创建并复用一个专用对话，读取参考图并把回复传回工作流。

```text
云端 ComfyUI 节点 → 云端 127.0.0.1:18787
                   → SSH 反向隧道 → 本机 127.0.0.1:8787 → Antigravity 桌面插件
```

下面假设你能从 Windows 用 SSH 登录云服务器，且 ComfyUI 与 SSH 服务在同一个网络空间。云端 ComfyUI 跑在 Docker 时，要让反向转发入口出现在容器可访问的网络空间里，宿主机和容器的回环地址各自独立。

## 1. 在 Windows 给 Antigravity 桌面软件安装插件

如果之前运行过旧版 `python bridge.py`，先关闭它，让出本机 `8787` 端口。在本仓库目录打开 PowerShell，将插件所需文件复制到 Antigravity 的全局插件目录：

```powershell
$pluginDir = Join-Path $env:USERPROFILE '.gemini/config/plugins/comfyui-desktop-bridge'
New-Item -ItemType Directory -Force -Path $pluginDir | Out-Null
Copy-Item -LiteralPath 'plugin.json','bridge.py','README.md','LICENSE' -Destination $pluginDir
Copy-Item -LiteralPath 'sidecars' -Destination $pluginDir -Recurse -Force
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

在已登录的 Antigravity 桌面软件中，打开 **Plugins → Installed**，启用 **ComfyUI Desktop Bridge**，审核插件数据目录的读写范围，并填入刚生成的 `BRIDGE_TOKEN`。如果列表还没刷新，重启 Antigravity 软件。插件启动后由桌面软件管理，运行它需要 `python` 在 Windows 的 PATH 中。

第一次请求会在插件的专用项目里创建 **ComfyUI Desktop Bridge** 对话。之后的请求会进入同一个对话，重启插件后也会继续复用，所以会保留上下文。每次仍使用自己的参考图和结果文件，并且可以选择模型。当前一次处理一个请求。 [Antigravity Sidecar 文档](https://antigravity.google/docs/sidecars/)

要从新对话开始，先停用插件，再移走本机的 `~/.gemini/antigravity/sidecar_data/comfyui-desktop-bridge/bridge/data/conversation-id.txt`，然后重新启用插件。这只重置桥接指针，旧对话仍可在 Antigravity 中查看。

## 2. 从本机打开反向隧道

另开一个 PowerShell 窗口，替换为你平时登录云服务器用的地址，保持窗口运行。原来访问 ComfyUI 网页的端口映射可以继续使用。

```powershell
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -R 127.0.0.1:18787:127.0.0.1:8787 user@server
```

## 3. 安装到云端 ComfyUI

在云端的 `ComfyUI/custom_nodes` 里创建一个插件文件夹，把这个仓库的 `__init__.py` 和 `nodes.py` 复制进去。升级现有节点时，替换原目录里的两个文件即可。桥接程序 `bridge.py` 由 Windows 上的 Antigravity 插件启动。

桥接密钥可以在节点的 `bridge_token` 字段填写，也可以在启动 ComfyUI 的终端通过环境变量提供。下面是环境变量的设置方式，`python main.py` 是直接从 ComfyUI 目录启动的示例。

```bash
read -rsp '桥接密钥: ' ANTIGRAVITY_BRIDGE_TOKEN
echo
export ANTIGRAVITY_BRIDGE_TOKEN
python main.py
```

刷新网页，搜索 **Antigravity Prompt (Desktop Bridge)**。节点需要接两条线：

- `text` 接上游文本节点的 `STRING` 输出。文本作为给 Antigravity 的指令，比如「根据参考图写一段中文人物描述」。
- `reference_image` 接 **Load Image** 等节点的 `IMAGE` 输出，每次输入一张图片。

可选的 `bridge_token` 填桌面插件配置里的同一密钥。填了就优先使用节点里的值，留空时读取云端的 `ANTIGRAVITY_BRIDGE_TOKEN`。节点字段会随工作流保存，分享或导出工作流前请清空它。

`model` 可以直接选 **Gemini Neon、Helium、Carbon、Hydrogen** 的 High 版本，也可以选 `flash_lite`、`flash` 或 `pro` 档位。`default` 交给桌面版选择。要选其他推理级别或模型，可以在 `model_id` 填 Antigravity 的模型 ID，它优先于下拉框。可用模型取决于桌面账户，`agentapi` 会在指定模型不可用时回退到 Flash。 [Antigravity 模型 ID](https://antigravity.google/docs/cli/headless/#select-a-model-effort-or-agent)

把输出 **prompt** 连到 Anima 的文本编码节点，点 **Queue** 运行。

从旧版 Codex 桥接升级时，已有节点的工作流标识和接线有效，界面会显示新名称。云端旧的 `CODEX_BRIDGE_TOKEN` 和 `CODEX_BRIDGE_REMOTE_PORT` 仍可作为环境变量备用值。

## 检查隧道

在 ComfyUI 所在的云端环境，用同一个桥接密钥发一条测试请求。返回中应有 `text`。

```bash
curl -fsS --max-time 135 http://127.0.0.1:18787/rewrite \
  -H "Authorization: Bearer $ANTIGRAVITY_BRIDGE_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"anime traveler, paper lantern, rainy night"}'
```

无法连接时，检查桌面插件和 SSH 窗口是否仍在运行。收到 `401` 时，检查两端的桥接密钥是否一致。收到 `502` 或 `504` 时，检查 Antigravity 是否已登录，以及专用对话是否在等读取图片或写结果的权限确认。

需要调整端口时，本机 Sidecar 可设置 `ANTIGRAVITY_BRIDGE_LOCAL_PORT`，云端节点读取 `ANTIGRAVITY_BRIDGE_REMOTE_PORT`。SSH 的 `-R` 参数也要同步修改。
