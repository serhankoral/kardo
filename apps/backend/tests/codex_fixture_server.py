from __future__ import annotations

import json
import hashlib
import os
import sys
from pathlib import Path


def send(message: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(message, separators=(",", ":")) + "\n")
    sys.stdout.flush()


role = "executor"
workspace = None
thread_id = "thread-fixture"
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
    elif method == "account/read":
        if ("signed-out" in os.environ["CODEX_HOME"]
                and not os.path.exists(os.path.join(os.environ["CODEX_HOME"], "fixture-authenticated"))):
            send({"id": request_id, "result": {"account": None, "requiresOpenaiAuth": True}})
        else:
            send({"id": request_id, "result": {
                "account": {"type": "chatgpt", "email": "fixture@example.invalid", "planType": "unknown"},
                "requiresOpenaiAuth": True,
            }})
    elif method == "account/login/start":
        with open(os.path.join(os.environ["CODEX_HOME"], "fixture-authenticated"), "w", encoding="utf-8") as marker:
            marker.write("authenticated")
        send({"id": request_id, "result": {
            "type": "chatgpt", "loginId": "fixture-login-id",
            "authUrl": "https://auth.openai.com/authorize?fixture=1",
        }})
        send({"method": "account/login/completed", "params": {
            "loginId": "fixture-login-id", "success": True, "error": None,
        }})
    elif method == "thread/start":
        instructions = str(params.get("developerInstructions", ""))
        role = "planner" if "KARDO_ROLE=PLANNER" in instructions else "consultant" if "KARDO_ROLE=CONSULTANT" in instructions else "executor"
        workspace = params.get("cwd")
        thread_id = (
            "thread-fixture" if Path(str(workspace)).name == "workspace"
            else f"thread-fixture-{Path(str(workspace)).name}"
        )
        if (params.get("sandbox") != "read-only" or params.get("approvalPolicy") != "on-request"
                or not isinstance(params.get("cwd"), str)):
            send({"id": request_id, "error": {"code": -32602, "message": "thread policy missing"}})
            continue
        send({"id": request_id, "result": {"thread": {"id": thread_id}}})
    elif method == "thread/resume":
        instructions = str(params.get("developerInstructions", ""))
        role = "planner" if "KARDO_ROLE=PLANNER" in instructions else "consultant" if "KARDO_ROLE=CONSULTANT" in instructions else "executor"
        workspace = params.get("cwd")
        if params.get("sandbox") != "read-only" or params.get("approvalPolicy") != "on-request":
            send({"id": request_id, "error": {"code": -32602, "message": "resume policy missing"}})
            continue
        send({"id": request_id, "result": {"thread": {"id": params["threadId"]}}})
    elif method == "turn/start":
        sandbox = params.get("sandboxPolicy", {})
        expected_policy = "workspaceWrite" if role == "executor" else "readOnly"
        if sandbox.get("type") != expected_policy or sandbox.get("networkAccess") is not False:
            send({"id": request_id, "error": {"code": -32602, "message": "turn sandbox policy missing"}})
            continue
        expected_approval = "on-request"
        if params.get("approvalPolicy") != expected_approval:
            send({"id": request_id, "error": {"code": -32602, "message": "turn approval policy missing"}})
            continue
        if role == "executor" and sandbox.get("writableRoots") != [workspace]:
            send({"id": request_id, "error": {"code": -32602, "message": "executor scope is not workspace-only"}})
            continue
        if role in {"consultant", "planner"} and not isinstance(params.get("outputSchema"), dict):
            send({"id": request_id, "error": {"code": -32602, "message": "consultant output schema missing"}})
            continue
        if "rpc-error" in str(params.get("input", "")):
            send({"id": request_id, "error": {"code": -32000, "message": "fixture failure"}})
            continue
        input_text = str(params.get("input", ""))
        approval_mode = "needs-approval" in input_text or "scoped-command-approval" in input_text
        scoped_approval = "scoped-command-approval" in input_text
        out_of_scope_approval = "out-of-scope" in input_text
        turn_id = f"turn-{params.get('clientUserMessageId', 'fixture')}"
        send({"id": request_id, "result": {"turn": {"id": turn_id}}})
        send({"method": "turn/started", "params": {"threadId": thread_id, "turn": {"id": turn_id}}})
        if approval_mode:
            approval_params = (
                {
                    "kind": "command", "threadId": thread_id, "turnId": turn_id,
                    "itemId": "exec-fixture", "command": "cmd.exe /c echo fixture",
                    "cwd": str(Path(workspace).parent if out_of_scope_approval else workspace),
                    "availableDecisions": ["accept", "cancel"],
                    "proposedExecpolicyAmendment": ["persistent-rule-must-not-be-applied"],
                }
                if scoped_approval or out_of_scope_approval
                else {"command": "dangerous", "token": "secret-value-123"}
            )
            send({"id": 901, "method": "item/commandExecution/requestApproval", "params": approval_params})
            approval_response = json.loads(sys.stdin.readline())
            accepted = approval_response.get("result", {}).get("decision") == "accept"
        else:
            accepted = True
        if accepted:
            if role != "executor" or "hold" not in str(params):
                content = b"SPRINT16B_ARTIFACT_OK\n"
                expected_hash = hashlib.sha256(content).hexdigest()
                if (role == "executor" and '"expected_artifact"' in input_text
                        and '"path":"result.txt"' in input_text and expected_hash in input_text):
                    (Path(workspace) / "result.txt").write_bytes(content)
                delta = json.dumps({
                    "title": "Fixture plan",
                    "summary": "A bounded plan from the app-server fixture.",
                    "steps": [{
                        "id": "inspect",
                        "title": "Inspect scope",
                        "description": "Inspect the requested project scope.",
                        "kind": "inspect",
                        "depends_on": [],
                    }],
                }) if role == "planner" else json.dumps({
                    "overall_assessment": "needs_changes",
                    "findings": [{
                        "severity": "medium",
                        "file": "src/example.py",
                        "line": 12,
                        "evidence": "The fixture found a missing boundary check.",
                        "recommendation": "Add a focused validation before mutation.",
                    }],
                }) if role == "consultant" else (
                    "The command tool rejected the write command as blocked by policy. "
                    "No file was created, and verification was not run."
                    if "fixture-policy-denial" in str(params.get("input"))
                    else "token=example-placeholder"
                )
                send({"method": "item/agentMessage/delta", "params": {"threadId": thread_id, "turnId": turn_id, "delta": delta}})
                send({"method": "thread/tokenUsage/updated", "params": {
                    "threadId": thread_id, "turnId": turn_id,
                    "tokenUsage": {"last": {
                        "inputTokens": 42, "outputTokens": 7, "cachedInputTokens": 0,
                        "reasoningOutputTokens": 0, "totalTokens": 49,
                    }, "total": {
                        "inputTokens": 42, "outputTokens": 7, "cachedInputTokens": 0,
                        "reasoningOutputTokens": 0, "totalTokens": 49,
                    }},
                }})
                turn_status = "failed" if "fail-turn" in str(params.get("input", "")) else "completed"
                send({"method": "turn/completed", "params": {
                    "threadId": thread_id,
                    "turn": {"id": turn_id, "status": turn_status},
                }})
    elif method == "turn/interrupt":
        send({"id": request_id, "result": {}})
        send({"method": "turn/completed", "params": {"threadId": params["threadId"], "turn": {"id": params["turnId"], "status": "interrupted"}}})
    elif method == "initialized":
        continue
    elif "id" in message and "method" not in message and ("error" in message or "result" in message):
        continue
    elif "id" in message:
        send({"id": request_id, "error": {"code": -32601, "message": "unknown method"}})
