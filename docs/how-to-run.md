# stories-in-wx 运行指南

> 适用版本：**v5.13.1** ｜ 最后验证：2026-12-18（macOS / Python 3.12，全量测试 1034 passed / 23 skipped）

本文档说明如何在本地从源码运行 stories-in-wx（Web 控制台 + CLI + MCP），以及首次使用流程、平台差异、测试与打包方式。

---

## 1. 环境要求

| 项目 | 要求 |
| --- | --- |
| Python | 3.10 及以上 |
| 操作系统 | Windows（功能最完整）/ macOS（微信 4.1.x，Apple Silicon 打包版）/ Linux（实验性） |
| 依赖 | 见 `requirements.txt`（pycryptodome、flask、waitress、psutil、openpyxl、rich、zstandard、pilk） |
| 磁盘 | 解密产物与媒体缓存会落在 `output/`、`exports/`，请预留足够空间 |

> 所有核心流程都在本机完成，Web 控制台只监听 `127.0.0.1`，不上传数据到第三方服务器。仅限处理本人拥有合法访问权限的数据。

---

## 2. 安装依赖

```bash
# 进入项目根目录
cd /path/to/stories-in-wx

# 1) 创建并激活虚拟环境（推荐，避免污染系统 Python）
python3 -m venv .venv
source .venv/bin/activate          # macOS / Linux
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Windows CMD:         .venv\Scripts\activate.bat

# 2) 安装运行时依赖
pip install -r requirements.txt

# 3) 自检环境
python run.py doctor
```

注意事项：

- **不要跳过虚拟环境**：直接用系统 Python 运行通常会报 `No module named 'flask'` 等缺依赖错误。
- Windows 上 PATH 里可能有多个 Python，`run.py` 启动预检会提示缺失模块和当前解释器路径，安装依赖时请使用同一个解释器。
- 仅运行产品不需要 `requirements-dev.txt`（测试）与 `requirements-build.txt`（打包）。

---

## 3. 启动 Web 控制台

```bash
python run.py serve
```

默认行为：启动本地服务并自动用系统默认浏览器打开 `http://127.0.0.1:8787`。

### 常用参数

| 参数 | 说明 |
| --- | --- |
| `--port 8787` | 指定监听端口（桌面窗口模式默认 18799，浏览器模式默认 8787） |
| `--no-open` | 只启动后台服务，不自动打开浏览器 / 窗口 |
| `--desktop` | 以无地址栏独立桌面窗口启动 |
| `--browser` | 回退传统控制台 + 系统默认浏览器模式 |
| `--workers N` | 并行解密进程数（默认 CPU 核数，上限 8） |
| `--detailed` | 开启详细日志（等价于 `SIWX_LOG_LEVEL=detailed`） |
| `--no-cache` | 忽略缓存，强制重新解密 |
| `--host` / `--trust-lan` | ⚠️ 暴露局域网，见下方安全提醒 |

### 验证启动成功

```bash
curl http://127.0.0.1:8787/api/health
# 期望返回类似：{"ok":true,"pid":12345,"version":"5.13.1"}
```

> 已在 macOS / Python 3.12 本机实测：`/api/health` 返回 `{"ok":true,"pid":...,"version":"5.13.1"}`，首页返回 HTTP 200。

---

## 4. 首次使用流程

1. 打开控制台后，先阅读并确认**免责声明**（首次启动强制确认一次）。
2. 进入引导页，按三步完成：
   - **欢迎检查**：检测微信状态、账号数量、密钥缓存与运行环境；
   - **选择账号**：从本机识别到的微信账号中选择要处理的账号；
   - **提取并解密**：自动提取密钥、解密数据库、生成可浏览数据。
3. 完成后即可使用左侧 14 个页面：聊天查看、通讯录、朋友圈、收藏、统计与年报、消费账本、AI 助手、群聊日报、导出、加密备份、云端同步、Agent 接入、日志、设置。

**macOS 特别注意**：

- macOS 通过 LLDB 在微信**登录期间**抓取密钥。若密钥未缓存，点击「提取并解密」后请在 **60 秒内重新登录微信**。
- 界面内提供「macOS 免关 SIP 临时副本一键取密」助手：不改动原版 `/Applications/WeChat.app`，无需重启关闭 SIP。点开始后会克隆临时微信并启动，窗口通常 10~40 秒弹出：若显示上次登录账号，直接点绿色「进入微信」即可触发抓密；想用手机扫码则点左下「切换账号」显示二维码。登录一次自动抓密入库后自动销毁临时副本。
- 也可以拖拽密钥文件（`all_keys.json` / `key_info.json` / `keystore.bin` 等），或直接选择已解密明文数据库目录免密钥导入。

---

## 5. 命令行速查

| 命令 | 作用 |
| --- | --- |
| `python run.py auto` | 全自动：扫描 → 提取密钥 → 保存 → 解密 |
| `python run.py keys extract [--db-dir X] [--json]` | 仅提取密钥（`--json` 便于脚本消费） |
| `python run.py keys list` | 查看密钥库（密钥打码显示） |
| `python run.py decrypt [--db-dir X] [--out DIR]` | 使用已有密钥库解密数据库 |
| `python run.py serve [--port 8787] [--no-open]` | 启动 Web 控制台 |
| `python run.py mcp` | 启动 MCP Server（stdio） |
| `python run.py doctor` | 打印环境信息（提 issue 时粘贴） |
| `python run.py backup [--mode full\|selective]` | 加密备份导出 `.siwxpack`（⚠️ 须先完全退出微信） |

> 聊天记录、朋友圈的浏览与导出都在 Web 控制台中操作；命令行负责密钥、解密、备份与 MCP。`backup` 是危险操作，运行中会提示允许 SIWX 终止微信进程（或用 `--yes` 免交互确认），详见 `docs/cli-commands.md`。

---

## 6. 平台支持

| 平台 | 支持情况 | 说明 |
| --- | --- | --- |
| Windows | 完整支持（推荐） | 密钥提取（WCDB Config.Cipher 内存扫描等）、解密、Web 控制台、导出、MCP 全功能；另有原生 WebView2 桌面壳与免 UAC 安装包 |
| macOS | 支持微信 4.1.x（4.1.13 实测） | 通过 LLDB 断点在登录期间捕获密钥，提取时需重新登录一次微信；提供 Apple Silicon 原生 Swift 桌面壳 |
| Linux | 实验性（4.1.13.23 实测） | 进程内 INT3 钩子捕获密钥，需要系统编译器，不需要 root |

---

## 7. 接入 AI 客户端（MCP）

在控制台「Agent 接入」页复制配置，或手动写入支持 MCP 的客户端：

```json
{
  "mcpServers": {
    "stories-in-wx": {
      "command": "python",
      "args": ["/absolute/path/to/run.py", "mcp"]
    }
  }
}
```

当前内置 **16 个 MCP 工具**：聊天状态、账号、会话、消息读取、消息搜索、导出聊天、朋友圈 5 个工具、群成员查询、全库跨会话搜索（含语音转写）、AI 群聊日报列表 / 读取 / 生成。工具级开关可在 MCP 页面管理，调用有审计日志。

> 通过 MCP 将聊天记录提供给 AI 客户端时，数据会离开本工具、交由该客户端及其服务方处理，请先评估其隐私政策。

---

## 8. 运行测试

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

- 本机（macOS / Python 3.12）实测：**1034 passed, 23 skipped, 52 subtests passed**（约 115 秒）。
- 跳过项均为平台门控：Windows 专属的 `config_cipher` / `winproc` 用例、Linux 专属的 `linux_hook` 用例、需要真实 LLDB Python 绑定的用例。
- 也可用 `python -m unittest discover -s tests`。

---

## 9. 打包构建

```bash
pip install -r requirements-build.txt   # PyInstaller 锁定 6.19.0

# Windows
pyinstaller packaging/siwx-win.spec

# macOS
pyinstaller packaging/siwx-mac.spec
```

- Windows 另有 `win-app/`（C++17 WebView2 原生壳）、`packaging/` 下 Inno Setup 安装包与便携版配置。
- macOS 另有 `macos-app/`（Swift 原生壳）。
- 发版：推送 tag 触发 `.github/workflows/release.yml` 自动测试 + 构建 + Release；版本号需在 `siwx/__init__.py`、README 徽章、`docs/README.md` 头、`tests/test_regressions.py::TestVersionSource`、`version.json` 五处同步，详见 `AGENTS.md` 第五节与 `docs/packaging.md`。

---

## 10. 常见问题

**1. 报缺依赖 / 找不到模块？**
确认已激活虚拟环境，并用同一个解释器安装与运行：`"<解释器路径>" -m pip install -r requirements.txt`，再执行 `python run.py doctor`。

**2. 端口被占用？**
启动时会先探测 8787 端口：
- 如果已有响应正常的本程序实例在运行，会直接提示访问地址并退出，无需重复启动；想重启（比如加载新改的代码）先结束旧进程再启动；
- 如果被其他程序或挂起/无响应的旧实例占用，会报出占用进程 PID 与状态（挂起常见于之前在终端按过 Ctrl+Z），按提示 `kill <PID>` 结束旧实例，或换端口：`python run.py serve --port 8788`。

**3. 解密失败怎么办？**
依次检查：微信是否在运行 →（macOS）是否在登录期间 60 秒内完成抓密 → 是否选中正确账号 → 数据目录是否完整 → 是否被安全软件拦截 →（macOS）是否允许 LLDB 调试且微信版本满足要求；然后查看控制台「日志」页详细错误。

**4. macOS 下载的安装包打不开？**
DMG 仅含 Apple Silicon（arm64）构建且未签名/未公证，首次打开需右键「打开」（或 `xattr -dr com.apple.quarantine`）；Intel Mac 请使用源码运行。

**5. 朋友圈部分图片加载不出来？**
多为微信 CDN 侧已删除原图（返回 HTTP 404），或视频链接 `encfilekey` 过期（400），属微信侧数据边界，失败原因会写入日志与导出报告。

**6. 检查更新提示异常？**
自动更新已统一指向本仓库 `github.com/ybxxszl/stories-in-wx`（`siwx/auto_update.py`、`version.json`、`scripts/generate_version_json.py`、`scripts/update_win.bat`、`scripts/update_mac.sh`、`packaging/installer.iss` 与设置页保持一致；版本号发现使用镜像 `raw.gh.1s.fan`，安装包与哈希只信 GitHub 权威源）。若你 fork 到其他仓库发布，请同步修改上述位置后重新生成 `version.json`。

**7. 能否通过手机或其他设备访问控制台？**
默认只绑定 `127.0.0.1`。`--host 0.0.0.0` / `--trust-lan` 会让**无鉴权**的本机 API 对局域网内所有设备开放（可读取全部聊天数据、修改设置），除非完全理解风险，否则不要使用。

**8. 免关 SIP 方式看不到扫码页/临时微信窗口？**
先确认点击开始后等待 10~40 秒（首次克隆冷启动较慢），且没有其他窗口遮挡；临时微信若显示上次登录账号的「进入微信」页面，点「进入微信」或「切换账号」均可触发密钥捕获。若提示「LLDB 未能解析断点符号」，属于临时副本动态库尚未加载完成即附加调试器，请重试一次并确认已执行 `xcode-select --install`；若提示「未捕获到密钥」，请确认在 150 秒窗口内完成登录。

---

## 11. 安全提醒

- 解密产物、导出文件、密钥缓存以明文或不完全加密形式保存在本机，注意访问控制与磁盘加密。
- 不要在公共或不受信任的设备上运行；不要把 `output/`、`exports/`、`logs/` 放入同步盘或提交进 git。
- 非 Windows 平台密钥库为明文 JSON（权限 0600），优先在 Windows 上运行解密。
- 更多威胁模型与残余风险见 `THREAT_MODEL.md`，已知解析边界见 `KNOWN_LIMITATIONS.md`。
