"""Bounded-lifecycle supervisor for trusted MCP stdio servers."""
import os
import queue
import subprocess
import threading

import mcp_client

_MAX_LINE = 1_048_576
_EOF = object()
_QUEUE_POLL_INTERVAL = 0.1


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
        self._stop_reader = threading.Event()
        self._reader_thread = None

    def start(self):
        with self._lock:
            if self.process is not None:
                return self.tools
            # A closed instance can be started again with a fresh bounded channel.
            self.messages = queue.Queue(maxsize=8)
            self.reader = _QueueReader(self.messages, self.timeout)
            self._stop_reader = threading.Event()
            try:
                self.process = subprocess.Popen(
                    self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                    bufsize=1, shell=False, env=self.env)
            except OSError:
                self.process = None
                raise mcp_client.MCPError("could not start configured MCP server") from None
            self._reader_thread = threading.Thread(
                target=self._read_output,
                args=(self.process.stdout, self._stop_reader),
                name="mcp-stdout-reader",
                daemon=True,
            )
            self._reader_thread.start()
            try:
                mcp_client.initialize(self.reader, self.process.stdin, request_id=1)
                self.tools = mcp_client.list_tools(self.reader, self.process.stdin, request_id=2)
                if not isinstance(self.tools, list):
                    raise mcp_client.MCPError("MCP server returned an invalid tool list")
                return self.tools
            except Exception:
                self.close()
                raise

    def _enqueue(self, item, stop_event):
        while not stop_event.is_set():
            try:
                self.messages.put(item, timeout=_QUEUE_POLL_INTERVAL)
                return True
            except queue.Full:
                continue
        return False

    def _read_output(self, stdout, stop_event):
        try:
            while not stop_event.is_set():
                line = stdout.readline(_MAX_LINE + 1)
                if not line:
                    break
                if len(line) > _MAX_LINE or not line.endswith("\n"):
                    self._enqueue(
                        mcp_client.MCPError("MCP server response exceeded the line limit"),
                        stop_event,
                    )
                    break
                if not self._enqueue(line, stop_event):
                    return
        except (OSError, UnicodeError, ValueError):
            if not stop_event.is_set():
                self._enqueue(
                    mcp_client.MCPError("MCP server output could not be read"),
                    stop_event,
                )
        finally:
            self._enqueue(_EOF, stop_event)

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
            self._stop_reader.set()
            if process.stdin:
                try:
                    process.stdin.close()
                except (OSError, ValueError):
                    pass
            if process.poll() is None:
                try:
                    process.terminate()
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                except OSError:
                    pass
            reader_thread = self._reader_thread
            if reader_thread and reader_thread is not threading.current_thread():
                reader_thread.join(timeout=1)
                if reader_thread.is_alive() and process.stdout:
                    # Closing the pipe is a final unblock attempt after child termination.
                    try:
                        process.stdout.close()
                    except (OSError, ValueError):
                        pass
                    reader_thread.join(timeout=1)
            if process.stdout and (not reader_thread or not reader_thread.is_alive()):
                try:
                    process.stdout.close()
                except (OSError, ValueError):
                    pass

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *_):
        self.close()
