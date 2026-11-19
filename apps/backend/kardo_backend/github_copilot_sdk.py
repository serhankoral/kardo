from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path
from typing import Callable

from .github_copilot_oauth import CopilotOAuthError, GitHubCopilotOAuth


class CopilotSDKError(RuntimeError):
    def __init__(self, code: str, *, status_code: int = 503) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


RUNTIME_OVERRIDE_ENV = (
    "COPILOT_CLI_PATH",
    "COPILOT_CLI_DOWNLOAD_BASE_URL",
    "COPILOT_CLI_EXTRACT_DIR",
    "COPILOT_SKIP_CLI_DOWNLOAD",
)
PROBE_PROMPT = "Reply with exactly this text and nothing else: KARDO COPILOT CONNECTION OK"
PROBE_REPLY = "KARDO COPILOT CONNECTION OK"


class GitHubCopilotSDK:
    """Runs a user-triggered, tool-free SDK connectivity probe."""

    def __init__(
        self,
        oauth: GitHubCopilotOAuth,
        *,
        data_directory: Path,
        client_factory: Callable[..., object] | None = None,
    ) -> None:
        self.oauth = oauth
        self.data_directory = data_directory
        self.client_factory = client_factory

    async def test_connection(self) -> dict[str, object]:
        if any(os.environ.get(name) for name in RUNTIME_OVERRIDE_ENV):
            raise CopilotSDKError("copilot_sdk_runtime_environment_conflict", status_code=409)
        try:
            token = await asyncio.to_thread(self.oauth.sdk_access_token)
        except CopilotOAuthError:
            raise
        except Exception:
            raise CopilotSDKError("copilot_sdk_authorization_unavailable", status_code=401) from None

        factory = self.client_factory
        if factory is None:
            try:
                from copilot import CopilotClient
            except ImportError:
                raise CopilotSDKError("copilot_sdk_unavailable") from None
            factory = CopilotClient

        self.data_directory.mkdir(parents=True, exist_ok=True)
        session = None
        client = None
        try:
            with tempfile.TemporaryDirectory(
                prefix="copilot-probe-", dir=self.data_directory,
            ) as temporary:
                client = factory(
                    github_token=token,
                    use_logged_in_user=False,
                    base_directory=temporary,
                    working_directory=temporary,
                    log_level="error",
                    mode="empty",
                )
                await asyncio.wait_for(client.start(), timeout=120)
                session = await client.create_session(
                    model="auto",
                    available_tools=[],
                    enable_session_store=False,
                    enable_session_telemetry=False,
                    enable_skills=False,
                    enable_mcp_apps=False,
                    enable_file_change_tracking=False,
                    skip_custom_instructions=True,
                    memory={"enabled": False},
                )
                response = await session.send_and_wait(PROBE_PROMPT, timeout=45)
                content = getattr(getattr(response, "data", None), "content", None)
                if content != PROBE_REPLY:
                    raise CopilotSDKError("copilot_sdk_probe_unexpected_response", status_code=502)
                return {
                    "connected": True,
                    "provider": "github-copilot-sdk",
                    "model": "auto",
                    "tools_enabled": False,
                }
        except CopilotSDKError:
            raise
        except CopilotOAuthError:
            raise
        except Exception:
            raise CopilotSDKError("copilot_sdk_request_failed") from None
        finally:
            if session is not None:
                try:
                    await session.disconnect()
                except Exception:
                    pass
            if client is not None:
                try:
                    await client.stop()
                except Exception:
                    pass