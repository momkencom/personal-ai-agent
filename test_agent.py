import hashlib, io, json, os, sqlite3, tempfile, threading, unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch
import agent
import mcp_client
import mcp_process
import sys

class MCPClientTests(unittest.TestCase):
    def test_initialize_negotiates_and_sends_initialized_notification(self):
        reader = io.StringIO(json.dumps({"jsonrpc":"2.0","id":1,"result":{"protocolVersion":mcp_client.PROTOCOL_VERSION}}) + "\n")
        writer = io.StringIO()
        result = mcp_client.initialize(reader, writer)
        self.assertEqual(result["protocolVersion"], mcp_client.PROTOCOL_VERSION)
        messages = [json.loads(line) for line in writer.getvalue().splitlines()]
        self.assertEqual(messages[0]["method"], "initialize")
        self.assertEqual(messages[1], {"jsonrpc":"2.0","method":"notifications/initialized"})
        self.assertNotIn("id", messages[1])

    def test_initialize_and_tools_list_accept_distinct_request_ids(self):
        reader = io.StringIO(
            json.dumps({"jsonrpc":"2.0","id":11,"result":{"protocolVersion":mcp_client.PROTOCOL_VERSION}}) + "\n" +
            json.dumps({"jsonrpc":"2.0","id":12,"result":{"tools":[]}}) + "\n")
        writer = io.StringIO()
        mcp_client.initialize(reader, writer, request_id=11)
        self.assertEqual(mcp_client.list_tools(reader, writer, request_id=12), [])
        requests = [json.loads(line) for line in writer.getvalue().splitlines()]
        self.assertEqual([requests[0]["id"], requests[2]["id"]], [11, 12])

    def test_tools_list_rejects_malformed_result_shapes(self):
        for result in (None, [], {}, {"tools": {}}, {"tools": "search"}):
            payload = {"jsonrpc": "2.0", "id": 2, "result": result}
            with self.subTest(result=result), self.assertRaisesRegex(mcp_client.MCPError, "invalid result"):
                mcp_client.list_tools(io.StringIO(json.dumps(payload) + "\n"), io.StringIO())

    def test_list_and_call_mcp_tools(self):
        reader = io.StringIO(
            json.dumps({"jsonrpc":"2.0","id":1,"result":{"tools":[{"name":"search"}]}}) + "\n" +
            json.dumps({"jsonrpc":"2.0","id":8,"result":{"content":[{"type":"text","text":"ok"}]}}) + "\n")
        writer = io.StringIO()
        self.assertEqual(mcp_client.list_tools(reader, writer), [{"name":"search"}])
        self.assertEqual(mcp_client.call_tool(reader, writer, "search", {"q":"test"}, 8)["content"][0]["text"], "ok")

    def test_json_rpc_rejects_non_object_and_invalid_envelopes(self):
        malformed = (
            None, [], "not an object", 7,
            {"jsonrpc": "1.0", "id": 1, "result": {}},
            {"jsonrpc": "2.0", "id": 1},
            {"jsonrpc": "2.0", "id": 1, "result": {}, "error": {}},
            {"jsonrpc": "2.0", "id": 1, "error": {"code": "bad", "message": "no"}},
            {"jsonrpc": "2.0", "id": 1, "error": {"code": 1, "message": 7}},
            {"jsonrpc": "2.0", "id": True, "result": {}},
        )
        for payload in malformed:
            reader = io.StringIO(json.dumps(payload) + "\\n")
            with self.subTest(payload=payload), self.assertRaises(mcp_client.MCPError):
                mcp_client.request(reader, io.StringIO(), "tools/list", {}, request_id=1)

    def test_json_rpc_ignores_only_well_formed_notifications(self):
        reader = io.StringIO(
            json.dumps({"jsonrpc": "2.0", "method": "notifications/progress", "params": {"progress": 1}}) + "\\n" +
            json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"ok": True}}) + "\\n")
        self.assertEqual(mcp_client.request(reader, io.StringIO(), "tools/list", {}), {"ok": True})
        for payload in ({"jsonrpc": "2.0"}, {"jsonrpc": "2.0", "method": ""}):
            with self.subTest(payload=payload), self.assertRaises(mcp_client.MCPError):
                mcp_client.request(io.StringIO(json.dumps(payload) + "\\n"), io.StringIO(), "tools/list", {})

    def test_json_rpc_request_ids_are_type_sensitive(self):
        payload = {"jsonrpc": "2.0", "id": True, "result": {}}
        with self.assertRaisesRegex(mcp_client.MCPError, "ID does not match"):
            mcp_client.request(io.StringIO(json.dumps(payload) + "\\n"), io.StringIO(), "tools/list", {}, request_id=1)
        with self.assertRaises(ValueError):
            mcp_client.request(io.StringIO(), io.StringIO(), "tools/list", {}, request_id=True)

    def test_mcp_errors_and_invalid_arguments(self):
        reader = io.StringIO(json.dumps({"jsonrpc":"2.0","id":1,"error":{"message":"denied"}}) + "\n")
        with self.assertRaisesRegex(mcp_client.MCPError, "denied"):
            mcp_client.request(reader, io.StringIO(), "tools/list", {})
        with self.assertRaises(ValueError):
            mcp_client.call_tool(io.StringIO(), io.StringIO(), "search", [])

    def test_tool_arguments_are_validated_against_input_schema(self):
        schema = {
            "type": "object",
            "properties": {
                "query": {"type": "string", "minLength": 2},
                "limit": {"type": "integer", "minimum": 1, "maximum": 5},
                "labels": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["query"],
            "additionalProperties": False
        }
        mcp_client.validate_tool_arguments(schema, {"query": "repo", "limit": 3, "labels": ["bug"]})
        for arguments in (
            {},
            {"query": "x"},
            {"query": "repo", "limit": 1.5},
            {"query": "repo", "limit": 6},
            {"query": "repo", "extra": True},
            {"query": "repo", "labels": [1]},
        ):
            with self.subTest(arguments=arguments), self.assertRaises(mcp_client.MCPError):
                mcp_client.validate_tool_arguments(schema, arguments)

    def test_tool_schema_validation_rejects_unsupported_or_malformed_schemas(self):
        malformed = (
            None, [], {"type": "unknown"}, {"type": "object", "required": "query"},
            {"type": "object", "properties": {"q": {"type": "string", "minLength": "bad"}}},
            {"type": "object", "minItems": -1}
        )
        for schema in malformed:
            with self.subTest(schema=schema), self.assertRaises(mcp_client.MCPError):
                mcp_client.validate_tool_arguments(schema, {})

    def test_schema_preflight_rejects_invalid_unused_nested_constraints(self):
        malformed = (
            {"type": "object", "properties": {"optional": {"type": "string", "minLength": "bad"}}},
            {"type": "object", "properties": {"optional": {"type": "array", "items": []}}},
            {"type": "object", "properties": {"optional": {"type": "integer", "minimum": 5, "maximum": 2}}},
            {"type": "object", "minLength": 4, "maxLength": 2},
            {"type": "object", "required": ["x", "x"]},
            {"type": "object", "additionalProperties": {"type": "wat"}},
        )
        for schema in malformed:
            with self.subTest(schema=schema), self.assertRaises(mcp_client.MCPError):
                mcp_client.validate_tool_arguments(schema, {})

    def test_schema_preflight_accepts_valid_unused_nested_constraints(self):
        schema = {"type": "object", "properties": {
            "optional": {"type": "array", "minItems": 1, "maxItems": 3,
                         "items": {"type": "string", "minLength": 1}}
        }}
        self.assertEqual(mcp_client.validate_tool_arguments(schema, {}), {})

    def test_read_only_policy_fails_closed_for_write_or_unannotated_tools(self):
        writer = io.StringIO()
        response = io.StringIO(json.dumps({"jsonrpc":"2.0","id":9,"result":{"content":[]}}) + "\n")
        for tool in ({"name":"send_email"}, {"name":"send_email","annotations":{"readOnlyHint":False}}):
            with self.subTest(tool=tool), self.assertRaisesRegex(mcp_client.MCPError, "not explicitly marked read-only"):
                mcp_client.call_read_only_tool(response, writer, [tool], "send_email", {})
        self.assertEqual(writer.getvalue(), "")

    def test_read_only_policy_allows_explicit_read_only_tool(self):
        reader = io.StringIO(json.dumps({"jsonrpc":"2.0","id":7,"result":{"content":[{"type":"text","text":"ok"}]}}) + "\n")
        writer = io.StringIO()
        result = mcp_client.call_read_only_tool(reader, writer, [
            {"name":"search_mail","annotations":{"readOnlyHint":True}}
        ], "search_mail", {"query":"invoice"}, 7)
        self.assertEqual(result["content"][0]["text"], "ok")
        self.assertEqual(json.loads(writer.getvalue())['method'], "tools/call")

    def test_read_only_policy_rejects_duplicate_tool_names(self):
        with self.assertRaisesRegex(mcp_client.MCPError, "missing or ambiguous"):
            mcp_client.call_read_only_tool(io.StringIO(), io.StringIO(), [
                {"name":"search","annotations":{"readOnlyHint":True}},
                {"name":"search","annotations":{"readOnlyHint":True}}
            ], "search", {})

class MCPProcessTests(unittest.TestCase):
    def test_starts_lists_and_calls_only_read_only_tools(self):
        script = (
            "import json,sys\n"
            "for line in sys.stdin:\n"
            " m=json.loads(line)\n"
            " if m['method']=='initialize': r={'protocolVersion':'2025-03-26'}\n"
            " elif m['method']=='tools/list': r={'tools':[{'name':'lookup','annotations':{'readOnlyHint':True}},{'name':'send','annotations':{'readOnlyHint':False}}]}\n"
            " elif m['method']=='tools/call': r={'content':[{'type':'text','text':'ok'}]}\n"
            " else: continue\n"
            " if 'id' in m: print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':r}),flush=True)\n"
        )
        server = mcp_process.MCPProcess({"command":[sys.executable,"-u","-c",script],"env":{}}, timeout=2)
        try:
            self.assertEqual([tool["name"] for tool in server.start()], ["lookup", "send"])
            self.assertEqual(server.call_read_only("lookup", {})["content"][0]["text"], "ok")
            with self.assertRaisesRegex(mcp_client.MCPError, "not explicitly marked read-only"):
                server.call_read_only("send", {})
        finally:
            server.close()
        self.assertIsNone(server.process)

    def test_times_out_and_stops_unresponsive_server(self):
        script = "import sys,time\nfor line in sys.stdin: time.sleep(2)\n"
        server = mcp_process.MCPProcess({"command":[sys.executable,"-u","-c",script],"env":{}}, timeout=0.1)
        with self.assertRaisesRegex(mcp_client.MCPError, "timed out"):
            server.start()
        self.assertIsNone(server.process)


    def test_rejects_invalid_mcp_process_configuration(self):
        invalid_cases = [
            (None, 10),
            ({"command": ["python"], "env": []}, 10),
            ({"command": ["python"], "env": {"BAD=NAME": "value"}}, 10),
            ({"command": ["python"], "env": {"BAD": "value\0"}}, 10),
            ({"command": ["python"], "env": {"PATH": "/tmp"}}, 10),
            ({"command": ["python"], "env": {"path": "/tmp"}}, 10),
            ({"command": ["python"], "env": {"NÄME": "value"}}, 10),
            ({"command": ["python"], "env": {}}, 0),
            ({"command": ["python"], "env": {}}, -1),
            ({"command": ["python"], "env": {}}, float("inf")),
            ({"command": ["python"], "env": {}}, float("nan")),
            ({"command": ["python"], "env": {}}, 301),
            ({"command": ["python"], "env": {}}, 10 ** 1000),
            ({"command": ["python"], "env": {}}, True),
        ]
        for spec, timeout in invalid_cases:
            with self.subTest(spec=spec, timeout=timeout):
                with self.assertRaises(ValueError):
                    mcp_process.MCPProcess(spec, timeout=timeout)

    def test_accepts_valid_bounded_timeout_and_child_environment(self):
        server = mcp_process.MCPProcess(
            {"command": ["python"], "env": {"PROVIDER_TOKEN": "secret"}},
            timeout=0.5,
        )
        self.assertEqual(server.timeout, 0.5)
        self.assertEqual(server.env["PROVIDER_TOKEN"], "secret")
        self.assertIn("PATH", server.env)

    def test_oversized_stdout_line_fails_and_cleans_up_process(self):
        script = (
            "import sys\n"
            "for line in sys.stdin:\n"
            " if 'initialize' in line: sys.stdout.write('x' * 1048577 + chr(10)); sys.stdout.flush()\n"
        )
        server = mcp_process.MCPProcess(
            {"command": [sys.executable, "-u", "-c", script], "env": {}},
            timeout=2,
        )
        with self.assertRaisesRegex(mcp_client.MCPError, "line limit"):
            server.start()
        self.assertIsNone(server.process)
        self.assertFalse(server._reader_thread.is_alive())

    def test_process_exit_before_response_is_reported_and_cleaned_up(self):
        script = "import sys\nsys.stdin.readline()\n"
        server = mcp_process.MCPProcess(
            {"command": [sys.executable, "-u", "-c", script], "env": {}},
            timeout=2,
        )
        with self.assertRaisesRegex(mcp_client.MCPError, "closed the connection"):
            server.start()
        self.assertIsNone(server.process)
        self.assertFalse(server._reader_thread.is_alive())

    def test_close_unblocks_reader_when_bounded_queue_is_full(self):
        script = (
            "import json,sys\n"
            "for line in sys.stdin:\n"
            " m=json.loads(line)\n"
            " if m['method']=='initialize': r={'protocolVersion':'2025-03-26'}\n"
            " elif m['method']=='tools/list': r={'tools':[]}\n"
            " else: continue\n"
            " if 'id' in m: print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':r}),flush=True)\n"
            " if m['method']=='tools/list':\n"
            "  [print(json.dumps({'jsonrpc':'2.0','method':'notifications/progress','params':{}}),flush=True) for _ in range(40)]\n"
        )
        server = mcp_process.MCPProcess(
            {"command": [sys.executable, "-u", "-c", script], "env": {}},
            timeout=2,
        )
        self.assertEqual(server.start(), [])
        # Let the child fill the bounded queue and block the stdout reader.
        import time
        deadline = time.monotonic() + 2
        while server.messages.qsize() < 8 and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(server.messages.qsize(), 8)
        server.close()
        self.assertIsNone(server.process)
        self.assertFalse(server._reader_thread.is_alive())


class MCPRegistryTests(unittest.TestCase):
    def test_resolves_admin_command_and_environment_aliases(self):
        import mcp_registry
        spec = mcp_registry.load_server_spec(json.dumps({
            "github": {"command":["node","server.js"],"env":{"GITHUB_TOKEN":"AGENT_GITHUB_SECRET"}}
        }), "github", {"AGENT_GITHUB_SECRET":"secret-value"})
        self.assertEqual(spec["command"], ("node","server.js"))
        self.assertEqual(spec["env"], {"GITHUB_TOKEN":"secret-value"})

    def test_rejects_unknown_or_unconfigured_plugins(self):
        import mcp_registry
        with self.assertRaises(mcp_registry.RegistryError):
            mcp_registry.load_server_spec("{}", "not-real", {})
        with self.assertRaisesRegex(mcp_registry.RegistryError, "not configured"):
            mcp_registry.load_server_spec("{}", "github", {})

    def test_rejects_shell_string_and_extra_config_fields(self):
        import mcp_registry
        for config in (
            {"command":"node server.js"},
            {"command":["sh","-c","echo unsafe"] , "url":"https://attacker.invalid"},
        ):
            with self.subTest(config=config), self.assertRaises(mcp_registry.RegistryError):
                mcp_registry.load_server_spec(json.dumps({"github":config}), "github", {})

    def test_rejects_nul_bytes_in_executable_arguments(self):
        import mcp_registry
        config = {"github": {"command": ["node", "bad\x00server.js"]}}
        with self.assertRaisesRegex(mcp_registry.RegistryError, "command"):
            mcp_registry.load_server_spec(json.dumps(config), "github", {})

    def test_missing_secret_is_reported_without_echoing_value(self):
        import mcp_registry
        with self.assertRaisesRegex(mcp_registry.RegistryError, "AGENT_GITHUB_SECRET"):
            mcp_registry.load_server_spec(json.dumps({
                "github":{"command":["node","server.js"],"env":{"GITHUB_TOKEN":"AGENT_GITHUB_SECRET"}}
            }), "github", {})

class AgentTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE tasks(id TEXT, request TEXT, plan TEXT, status TEXT, approved TEXT,
                               next_step INTEGER NOT NULL DEFAULT 0, owner_id TEXT NOT NULL DEFAULT 'local');
            CREATE TABLE audit(id INTEGER PRIMARY KEY, task_id TEXT, event TEXT, detail TEXT,
                               created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        """)

    def add_task(self, task_id, steps):
        plan = agent.plan_task("test task", steps)
        self.db.execute("INSERT INTO tasks VALUES(?,?,?,'planned',NULL,0,'local')",
                        (task_id, "test task", json.dumps(plan)))
        return self.db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()

    def test_safe_step_runs(self):
        task = self.add_task("1", [{"tool":"mock","action":"echo","arguments":{"text":"hello"}}])
        self.assertEqual(agent.execute(self.db, task)["status"], "succeeded")
        self.assertEqual(self.db.execute("SELECT next_step FROM tasks WHERE id='1'").fetchone()[0], 1)

    def test_resume_does_not_repeat_completed_steps(self):
        task = self.add_task("2", [
            {"tool":"mock","action":"echo","arguments":{"text":"once"}},
            {"tool":"mock","action":"notify","arguments":{"to":"test"}},
            {"tool":"mock","action":"notify","arguments":{"to":"second"}},
        ])
        self.assertEqual(agent.execute(self.db, task)["status"], "waiting_approval")
        self.assertEqual(self.db.execute("SELECT next_step FROM tasks WHERE id='2'").fetchone()[0], 1)

        for expected_status, expected_step in [("waiting_approval", 2), ("succeeded", 3)]:
            pending = self.db.execute("SELECT detail FROM audit WHERE task_id='2' AND event='approval_required' ORDER BY id DESC LIMIT 1").fetchone()
            index = json.loads(pending["detail"])["step"]
            plan = json.loads(self.db.execute("SELECT plan FROM tasks WHERE id='2'").fetchone()[0])
            fingerprint = hashlib.sha256(json.dumps([index, plan[index]], sort_keys=True).encode()).hexdigest()
            self.db.execute("UPDATE tasks SET approved=? WHERE id='2'", (fingerprint,))
            task = self.db.execute("SELECT * FROM tasks WHERE id='2'").fetchone()
            self.assertEqual(agent.execute(self.db, task)["status"], expected_status)
            self.assertEqual(self.db.execute("SELECT next_step FROM tasks WHERE id='2'").fetchone()[0], expected_step)

        count = self.db.execute("SELECT COUNT(*) FROM audit WHERE task_id='2' AND event='step_succeeded' AND detail LIKE '%echo%'").fetchone()[0]
        self.assertEqual(count, 1)

    def test_pending_task_can_be_cancelled(self):
        task = self.add_task("cancel-me", [
            {"tool":"mock","action":"notify","arguments":{"message":"preview"}}
        ])
        self.assertEqual(agent.execute(self.db, task)["status"], "waiting_approval")
        status, result = agent.cancel_task(self.db, "cancel-me")
        self.assertEqual(status, 200)
        self.assertEqual(result["status"], "cancelled")
        self.assertEqual(self.db.execute("SELECT status FROM tasks WHERE id='cancel-me'").fetchone()[0], "cancelled")

    def test_completed_task_cannot_be_cancelled(self):
        task = self.add_task("done", [
            {"tool":"mock","action":"echo","arguments":{"message":"done"}}
        ])
        agent.execute(self.db, task)
        status, _ = agent.cancel_task(self.db, "done")
        self.assertEqual(status, 409)

    def test_request_length_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "4000"):
            agent.plan_task("x" * 4001, [{"tool":"mock","action":"echo","arguments":{}}])

    def test_unregistered_tool_is_rejected(self):
        with self.assertRaises(ValueError):
            agent.plan_task("bad", [{"tool":"shell","action":"run","arguments":{}}])

    def test_ai_planner_requires_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "OPENAI_API_KEY"):
                agent.generate_plan("organize my day")

    def test_ai_planner_validates_structured_output(self):
        output = {"summary": "Safe preview", "steps": [
            {"tool": "mock", "action": "echo", "arguments": {"message": "Preview only"}}
        ]}
        response_data = {"status": "completed", "output": [
            {"type": "message", "content": [
                {"type": "output_text", "text": json.dumps(output)}
            ]}
        ]}
        class FakeResponse:
            def __enter__(self):
                return self
            def __exit__(self, *_):
                pass
            def read(self):
                return json.dumps(response_data).encode()
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test"}), patch(
            "agent.urlopen", return_value=FakeResponse()
        ):
            plan, summary = agent.generate_plan("organize my day")
        self.assertEqual(summary, "Safe preview")
        self.assertEqual(plan[0]["action"], "echo")

    def test_existing_database_gets_progress_column(self):
        with tempfile.TemporaryDirectory() as directory:
            old_db = os.path.join(directory, "old.db")
            previous = agent.DB
            try:
                agent.DB = old_db
                db = sqlite3.connect(old_db)
                db.execute("CREATE TABLE tasks (id TEXT, request TEXT, plan TEXT, status TEXT, approved TEXT)")
                db.commit()
                db.close()
                with agent.connect() as migrated:
                    columns = {row["name"] for row in migrated.execute("PRAGMA table_info(tasks)")}
                self.assertIn("next_step", columns)
                self.assertIn("owner_id", columns)
            finally:
                agent.DB = previous

class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.previous_db = agent.DB
        agent.DB = os.path.join(cls.temp.name, "http.db")
        cls.server = agent.HTTPServer(("127.0.0.1", 0), agent.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        agent.DB = cls.previous_db
        cls.temp.cleanup()

    def get(self, path, token=None):
        headers = {"Authorization": "Bearer " + token} if token else {}
        request = Request(self.base + path, headers=headers)
        try:
            with urlopen(request) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, {}

    def post(self, path, payload, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            headers=headers, method="POST")
        try:
            with urlopen(request) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())

    def test_plugin_marketplace_catalog_and_installation_are_user_scoped(self):
        users = json.dumps({"alice-token": "alice", "bob-token": "bob"})
        with patch.dict(os.environ, {"AGENT_USER_TOKENS": users}, clear=True):
            status, catalog = self.get("/plugins")
            self.assertEqual(status, 200)
            self.assertIn("gmail", [plugin["id"] for plugin in catalog])
            self.assertEqual(self.get("/plugins/installed", "alice-token")[1], [])
            self.assertEqual(self.post("/plugins/gmail/install", {}, "alice-token")[0], 200)
            self.assertEqual([x["plugin_id"] for x in self.get("/plugins/installed", "alice-token")[1]], ["gmail"])
            self.assertEqual(self.get("/plugins/installed", "bob-token")[1], [])
            self.assertEqual(self.post("/plugins/unknown/install", {}, "alice-token")[0], 404)
            self.assertEqual(self.post("/plugins/gmail/uninstall", {}, "alice-token")[0], 200)
            self.assertEqual(self.get("/plugins/installed", "alice-token")[1], [])

    def test_health_endpoint(self):
        with urlopen(self.base + "/health") as response:
            self.assertEqual(response.status, 200)
            self.assertIn('"status": "ok"', response.read().decode())

    def test_http_task_approval_lifecycle(self):
        status, created = self.post("/tasks", {"request":"send a preview", "steps":[
            {"tool":"mock","action":"notify","arguments":{"message":"hello"}}
        ]})
        self.assertEqual(status, 201)
        self.assertEqual(created["status"], "waiting_approval")
        status, approved = self.post("/tasks/" + created["id"] + "/approve", {})
        self.assertEqual(status, 200)
        self.assertEqual(approved["status"], "succeeded")

    def test_http_pending_task_can_be_cancelled(self):
        status, created = self.post("/tasks", {"request":"send a preview", "steps":[
            {"tool":"mock","action":"notify","arguments":{"message":"hello"}}
        ]})
        self.assertEqual(status, 201)
        status, cancelled = self.post("/tasks/" + created["id"] + "/cancel", {})
        self.assertEqual(status, 200)
        self.assertEqual(cancelled["status"], "cancelled")

    def test_ai_route_returns_clear_error_without_key(self):
        with patch.dict(os.environ, {}, clear=True):
            status, result = self.post("/tasks/plan", {"request":"plan something"})
        self.assertEqual(status, 503)
        self.assertIn("OPENAI_API_KEY", result["error"])

    def test_optional_bearer_token_protects_api(self):
        with patch.dict(os.environ, {"AGENT_API_TOKEN": "secret-token"}):
            self.assertEqual(self.get("/tasks")[0], 401)
            self.assertEqual(self.get("/tasks", "secret-token")[0], 200)
            self.assertEqual(self.get("/health")[0], 200)

    def test_user_tokens_isolate_tasks_and_actions(self):
        users = json.dumps({"alice-token": "alice", "bob-token": "bob"})
        with patch.dict(os.environ, {"AGENT_USER_TOKENS": users}, clear=True):
            status, created = self.post("/tasks", {"request":"alice task", "steps":[
                {"tool":"mock","action":"notify","arguments":{"message":"private"}}
            ]}, "alice-token")
            self.assertEqual(status, 201)
            task_id = created["id"]
            self.assertEqual(self.get("/tasks", "bob-token")[1], [])
            self.assertEqual(self.get("/tasks/" + task_id, "bob-token")[0], 404)
            self.assertEqual(self.post("/tasks/" + task_id + "/approve", {}, "bob-token")[0], 409)
            self.assertEqual(self.post("/tasks/" + task_id + "/cancel", {}, "bob-token")[0], 404)
            self.assertEqual(self.get("/tasks/" + task_id, "alice-token")[0], 200)
            self.assertEqual(self.post("/tasks/" + task_id + "/cancel", {}, "alice-token")[0], 200)
            self.assertEqual(self.get("/tasks")[0], 401)

    def test_account_registration_login_logout_and_task_scope(self):
        env = {"AGENT_AUTH_MODE": "accounts", "AGENT_ALLOW_SIGNUP": "1"}
        with patch.dict(os.environ, env, clear=True):
            status, registered = self.post("/auth/register", {
                "username": "alice", "password": "correct horse battery staple"
            })
            self.assertEqual(status, 201)
            token = registered["token"]
            with agent.connect() as db:
                stored = db.execute("SELECT token_hash FROM sessions WHERE user_id=?", (registered["user_id"],)).fetchone()[0]
                self.assertNotEqual(stored, token)
            self.assertEqual(self.get("/tasks", token)[0], 200)
            self.assertEqual(self.post("/tasks", {"request":"private", "steps":[
                {"tool":"mock","action":"echo","arguments":{"message":"hi"}}
            ]}, token)[0], 201)
            self.assertEqual(self.post("/auth/login", {
                "username": "ALICE", "password": "wrong password"
            })[0], 401)
            status, logged_in = self.post("/auth/login", {
                "username": "ALICE", "password": "correct horse battery staple"
            })
            self.assertEqual(status, 200)
            self.assertEqual(self.get("/tasks", logged_in["token"])[1][0]["request"], "private")
            self.assertEqual(self.post("/auth/logout", {}, token)[0], 200)
            self.assertEqual(self.get("/tasks", token)[0], 401)
            self.assertEqual(self.get("/tasks", logged_in["token"])[0], 200)

    def test_login_throttles_after_five_failed_attempts(self):
        with patch.dict(os.environ, {"AGENT_AUTH_MODE":"accounts", "AGENT_ALLOW_SIGNUP":"1"}, clear=True):
            self.assertEqual(self.post("/auth/register", {
                "username":"throttle-user", "password":"correct horse battery staple"
            })[0], 201)
            for _ in range(5):
                self.assertEqual(self.post("/auth/login", {
                    "username":"throttle-user", "password":"incorrect password"
                })[0], 401)
            self.assertEqual(self.post("/auth/login", {
                "username":"throttle-user", "password":"correct horse battery staple"
            })[0], 429)

    def test_expired_account_session_is_rejected(self):
        with patch.dict(os.environ, {"AGENT_AUTH_MODE":"accounts", "AGENT_ALLOW_SIGNUP":"1"}, clear=True):
            status, account = self.post("/auth/register", {
                "username":"expiry-user", "password":"correct horse battery staple"
            })
            self.assertEqual(status, 201)
            with agent.connect() as db:
                db.execute("UPDATE sessions SET expires_at=0 WHERE user_id=?", (account["user_id"],))
            self.assertEqual(self.get("/tasks", account["token"])[0], 401)

    def test_account_signup_is_opt_in_and_password_policy_enforced(self):
        with patch.dict(os.environ, {"AGENT_AUTH_MODE":"accounts"}, clear=True):
            self.assertEqual(self.post("/auth/register", {
                "username":"alice", "password":"correct horse battery staple"
            })[0], 403)
        with patch.dict(os.environ, {"AGENT_AUTH_MODE":"accounts", "AGENT_ALLOW_SIGNUP":"1"}, clear=True):
            self.assertEqual(self.post("/auth/register", {
                "username":"ab", "password":"short"
            })[0], 400)

    def test_dashboard_is_served(self):
        with urlopen(self.base + "/") as response:
            self.assertEqual(response.status, 200)
            page = response.read().decode()
            self.assertIn("Personal AI Agent", page)
            self.assertIn('id="auth-form"', page)
            self.assertIn('id="register"', page)

    def test_mcp_tool_routes_require_user_installation(self):
        users = json.dumps({"alice-token": "alice", "bob-token": "bob"})
        with patch.dict(os.environ, {"AGENT_USER_TOKENS": users}, clear=True):
            self.assertEqual(self.get("/plugins/github/tools", "alice-token")[0], 404)
            self.assertEqual(self.post("/plugins/github/tools/call", {
                "tool": "search", "arguments": {}
            }, "alice-token")[0], 404)
            self.assertEqual(self.post("/plugins/github/install", {}, "alice-token")[0], 200)
            self.assertEqual(self.get("/plugins/github/tools", "bob-token")[0], 404)

    def test_mcp_tool_routes_discover_and_call_installed_plugin(self):
        import mcp_runtime
        users = json.dumps({"alice-token": "alice"})
        discovered = [{"name": "search", "description": "Search data",
                       "inputSchema": {"type": "object"},
                       "annotations": {"readOnlyHint": True}}]
        with patch.dict(os.environ, {"AGENT_USER_TOKENS": users}, clear=True):
            self.assertEqual(self.post("/plugins/github/install", {}, "alice-token")[0], 200)
            with patch.object(mcp_runtime, "discover_tools", return_value=discovered):
                status, result = self.get("/plugins/github/tools", "alice-token")
            self.assertEqual(status, 200)
            self.assertEqual(result["tools"][0]["name"], "search")
            with patch.object(mcp_runtime, "call_read_only", return_value={"content": []}) as call:
                status, result = self.post("/plugins/github/tools/call", {
                    "tool": "search", "arguments": {"query": "repo"}
                }, "alice-token")
            self.assertEqual(status, 200)
            self.assertEqual(result["tool"], "search")
            call.assert_called_once_with("github", "search", {"query": "repo"})

    def test_mcp_tool_call_validates_payload(self):
        users = json.dumps({"alice-token": "alice"})
        with patch.dict(os.environ, {"AGENT_USER_TOKENS": users}, clear=True):
            self.assertEqual(self.post("/plugins/github/install", {}, "alice-token")[0], 200)
            self.assertEqual(self.post("/plugins/github/tools/call", {
                "tool": "", "arguments": []
            }, "alice-token")[0], 400)

if __name__ == "__main__":
    unittest.main()
