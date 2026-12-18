"""serve 启动端口冲突的友好处理（回归）。

背景：旧逻辑在端口被残留实例占用时先等 30 秒，再在 WSGI 线程里抛
EADDRINUSE；线程死了但进程仍挂着（TUI 状态栏照常显示、端口不可用），
用户只看到 "端口已占用" 的堆栈。现在启动前先探测端口：
- 空闲 → 正常启动；
- 已有响应正常的 siwx 实例 → 提示地址并直接返回；
- 被其他/挂起/无响应进程占用 → 给出占用 PID 与可操作建议，非零退出。
"""
import io
import json
import os
import socket
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from siwx import server, tui


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        body = json.dumps({"ok": True, "version": "test"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class TestServePortConflict(unittest.TestCase):
    def test_probe_free_port(self):
        port = _free_port()
        self.assertEqual(server._probe_serve_port("127.0.0.1", port), "free")

    def test_probe_reuse_healthy_siwx_instance(self):
        httpd = HTTPServer(("127.0.0.1", 0), _HealthHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            self.assertEqual(server._probe_serve_port("127.0.0.1", port), "reuse")
            with mock.patch.object(
                server, "_start_background_services",
                side_effect=AssertionError("已有实例时不得重复启动"),
            ):
                out = io.StringIO()
                with redirect_stdout(out):
                    rc = server.run_server("127.0.0.1", port, open_browser=False)
            self.assertEqual(rc, 0)
            self.assertIn("已有 Stories in WX 实例在运行", out.getvalue())
            self.assertIn(str(port), out.getvalue())
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_probe_blocked_unresponsive_port(self):
        # 模拟被挂起/无响应的旧实例：端口在监听但从不响应 HTTP
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.listen(1)
        port = s.getsockname()[1]
        try:
            self.assertEqual(server._probe_serve_port("127.0.0.1", port), "blocked")
            with (
                mock.patch.object(
                    server, "_start_background_services",
                    side_effect=AssertionError("端口被占用时不得启动后台服务"),
                ),
                mock.patch.object(server, "_find_port_owner", return_value=(43210, "Python", True)),
            ):
                err = io.StringIO()
                with redirect_stderr(err):
                    rc = server.run_server("127.0.0.1", port, open_browser=False)
            self.assertEqual(rc, 1)
            text = err.getvalue()
            self.assertIn("已被占用", text)
            self.assertIn("43210", text)
            self.assertIn("挂起", text)
            self.assertIn("--port", text)
        finally:
            s.close()

    def test_wsgi_bind_failure_exits_nonzero(self):
        port = _free_port()
        with (
            mock.patch.object(server, "_probe_serve_port", return_value="free"),
            mock.patch.object(server, "_start_auto_sync_scheduler"),
            mock.patch("siwx.daily_report.start_daily_scheduler"),
            mock.patch("siwx.auto_update.start_update_scheduler"),
            mock.patch.object(server._live_sync, "start"),
            mock.patch("siwx.agent_hub.start_hub_on_boot"),
            mock.patch.object(server, "_serve_wsgi", side_effect=OSError(48, "Address already in use")),
            mock.patch.dict(os.environ, {"SIWX_NATIVE_SHELL": "1"}, clear=False),
        ):
            err = io.StringIO()
            with redirect_stderr(err):
                rc = server.run_server("127.0.0.1", port, open_browser=False)
        self.assertEqual(rc, 1)
        self.assertIn("启动失败", err.getvalue())

    def test_tui_run_live_status_honors_should_stop(self):
        done = []
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            tui.run_live_status(lambda: {}, lambda: done.append(1),
                                should_stop=lambda: True)
        self.assertEqual(done, [1])


if __name__ == "__main__":
    unittest.main()
