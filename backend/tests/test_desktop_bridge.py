import json
import os
import subprocess
import sys


def test_desktop_pipe_persists_tasks(tmp_path):
    env = os.environ | {"PERSONAL_OS_DB": str(tmp_path / "work.db"), "PYTHONUTF8": "1"}
    origin = {"method": "GET", "path": "/api/v1/goals"}

    def request(*commands):
        run = subprocess.run([sys.executable, "-m", "app.desktop_bridge"], input="".join(
            json.dumps(command) + "\n" for command in commands
        ), capture_output=True, text=True, encoding="utf-8", env=env, timeout=30, check=True)
        return [json.loads(line) for line in run.stdout.splitlines()]

    goals, created = request(origin, {"method": "POST", "path": "/api/v1/goals", "body": '{"title":"中文目标"}'})
    assert goals["status"] == 200
    assert json.loads(goals["body"]) == []
    assert created["status"] == 201
    goal = json.loads(created["body"])
    tasks = f'/api/v1/goals/{goal["id"]}/tasks'
    task = json.loads(request({"method": "POST", "path": tasks, "body": '{"title":"中文任务"}'})[0]["body"])
    completed = request({"method": "POST", "path": f'/api/v1/tasks/{task["id"]}/complete',
                         "body": json.dumps({"expected_revision": task["revision"], "confirmed": True})})[0]
    assert completed["status"] == 200
    saved = json.loads(request({"method": "GET", "path": tasks})[0]["body"])[0]
    assert saved["title"] == "中文任务"
    assert saved["status"] == "done"
