from __future__ import annotations

import json
import os
import sys


def send(message: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(message, separators=(",", ":")) + "\n")
    sys.stdout.flush()


for line in sys.stdin:
    message = json.loads(line)
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params", {})
    if method == "initialize":
        version = "9.9.9" if "unsupported" in os.environ["CODEX_HOME"] else "0.167.2"
        send({"id": request_id, "result": {
            "userAgent": f"kardo/{version} (fixture)",
            "codexHome": os.environ["CODEX_HOME"],
        }})
    elif method == "thread/start":
        send({"id": request_id, "result": {"thread": {"id": "thread-fixture"}}})
    elif method == "thread/resume":
        send({"id": request_id, "result": {"thread": {"id": params["threadId"]}}})
    elif method == "turn/start":
        approval_mode = "needs-approval" in str(params)
        turn_id = f"turn-{params.get('clientUserMessageId', 'fixture')}"
        if approval_mode:
            send({"id": 901, "method": "item/commandExecution/requestApproval", "params": {"command": "dangerous", "token": "secret-value-123"}})
            sys.stdin.readline()
        send({"id": request_id, "result": {"turn": {"id": turn_id}}})
        if not approval_mode:
            send({"method": "turn/started", "params": {"threadId": "thread-fixture", "turn": {"id": turn_id}}})
            if "hold" not in str(params):
                send({"method": "item/agentMessage/delta", "params": {"threadId": "thread-fixture", "turnId": turn_id, "delta": "token=sk-live-secret-123456"}})
                send({"method": "turn/completed", "params": {"threadId": "thread-fixture", "turn": {"id": turn_id, "status": {"type": "completed"}}}})
    elif method == "turn/interrupt":
        send({"id": request_id, "result": {}})
        send({"method": "turn/completed", "params": {"threadId": params["threadId"], "turn": {"id": params["turnId"], "status": {"type": "interrupted"}}}})
    elif method == "initialized":
        continue
    elif "id" in message and "method" not in message and ("error" in message or "result" in message):
        continue
    elif "id" in message:
        send({"id": request_id, "error": {"code": -32601, "message": "unknown method"}})
