import json, sqlite3, unittest
import agent

class AgentTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE tasks(id TEXT, request TEXT, plan TEXT, status TEXT, approved TEXT);
            CREATE TABLE audit(id INTEGER PRIMARY KEY, task_id TEXT, event TEXT, detail TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
    def test_safe_step_runs(self):
        plan = agent.plan_task("hello", [{"tool":"mock","action":"echo","arguments":{"text":"hello"}}])
        self.db.execute("INSERT INTO tasks VALUES('1','hello',?,'planned',NULL)", (json.dumps(plan),))
        task = self.db.execute("SELECT * FROM tasks").fetchone()
        self.assertEqual(agent.execute(self.db, task)["status"], "succeeded")
    def test_notify_waits_for_approval(self):
        plan = agent.plan_task("send", [{"tool":"mock","action":"notify","arguments":{"to":"test"}}])
        self.db.execute("INSERT INTO tasks VALUES('2','send',?,'planned',NULL)", (json.dumps(plan),))
        task = self.db.execute("SELECT * FROM tasks").fetchone()
        self.assertEqual(agent.execute(self.db, task)["status"], "waiting_approval")
        self.assertEqual(self.db.execute("SELECT status FROM tasks").fetchone()[0], "waiting_approval")

if __name__ == "__main__":
    unittest.main()
