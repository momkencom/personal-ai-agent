"""Bounded-lifecycle supervisor for trusted MCP stdio servers."""
import os
import queue
import subprocess
import threading

import mcp_client

_MAX_LINE = 1_048_576
_EOF = object()


class _QueueReader:
    def __init__(self, messages, timeout):
        self.messages = messages
        self.timeout = timeout

    def readline(self):
        try:
            item = self.messages.get(timeout=self.timeout)
        except queue.Empty:
            raise mcp_client.MCPError("MCP server response timed out") from None
        if item is _EOF:
            return ""
        if isinstance(item, Exception):
            raise item
        return item


class MCPProcess:
    """One serialized MCP session; caller owns and must close the process."""

    def __init__(self, spec, timeout=10):
        command, child_env = spec.get("command"), spec.get("env", {})
        if (not isinstance(command, (list, tuple)) or not command or
                any(not isinstance(part, str) or not part or "\0" in part for part in command)):
            raise ValueError("invalid trusted MCP command")
        if not isinstance(child_env, dict):
            raise ValueError("invalid MCP environment")
        self.command = tuple(command)
        self.env = {"PATH": os.environ.get("PATH", ""), **child_env}
        self.timeout = timeout
        self.process = None
        self.messages = queue.Queue(maxsize=8)
        self.reader = _QueueReader(self.messages, timeout)
        self.tools = []
        self._lock = threading.RLock()
        self._request_id = 2

    def start(self):
        with self._lock:
            if self.process is not None:
                return self.tools
            try:
                self.process = subprocess.Popen(
                    self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                    bufsize=1, shell=False, env=self.env)
            except OSError:
                raise mcp_client.MCPError("could not start configured MCP server") from None
            threading.Thread(target=self._read_output, daemon=True).start()
            try:
                mcp_client.initialize(self.reader, self.process.stdin, request_id=1)
                self.tools = mcp_client.list_tools(self.reader, self.process.stdin, request_id=2)
                if not isinstance(self.tools, list):
                    raise mcp_client.MCPError("MCP server returned an invalid tool list")
                return self.tools
            except Exception:
                self.close()
                raise

    def _read_output(self):
        try:
            while self.process and self.process.stdout:
                line = self.process.stdout.readline(_MAX_LINE + 1)
                if not line:
                    break
                if len(line) > _MAX_LINE or not line.endswith("\n"):
                    self.messages.put(mcp_client.MCPError("MCP server response exceeded the line limit"))
                    break
                self.messages.put(line)
        except (OSError, UnicodeError) as error:
            self.messages.put(mcp_client.MCPError("MCP server output could not be read"))
        finally:
            self.messages.put(_EOF)

    def call_read_only(self, name, arguments):
        with self._lock:
            if self.process is None or self.process.poll() is not None:
                raise mcp_client.MCPError("MCP server is not running")
            self._request_id += 1
            try:
                return mcp_client.call_read_only_tool(
                    self.reader, self.process.stdin, self.tools,
                    name, arguments, self._request_id)
            except Exception:
                self.close()
                raise

    def close(self):
        with self._lock:
            process, self.process = self.process, None
            if process is None:
                return
            if process.stdin:
                try:
                    process.stdin.close()
                except OSError:
                    pass
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
            if process.stdout:
                process.stdout.close()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *_):
        self.close()
