"""Documented behavior stays true: tool errors on the wire, quota scope, settings and the runbook.

Fixture Slack and auth-disabled loopback mode only; real sockets fail the test.
"""

import re
import socket
from contextlib import contextmanager
from pathlib import Path

import pytest
from starlette.testclient import TestClient

import domain
import errors
import runtime
import server
import service
from domain import COMING_SOON, domain_rejection_reason
from errors import CodedToolError
from store import actor_subject, current_store


ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8000"
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
WIRE_ERROR = re.compile(r"Error executing tool (?P<tool>[a-z_]+): (?P<code>[A-Z_]+): (?P<message>.+)", re.DOTALL)
HARDENED_DOCS = ("README.md", "HANDOVER.md", "REVIEW_FOLLOWUP.md", "SUBMISSION_READINESS.md",
                 "PRODUCTION_LAYOUT.md", "privacy-policy.md", "terms-of-service.md", "support.md")
REMOVED_SETTINGS = ("WISDOMTWIN_MAX_SOURCE_FETCHES", "OPENAI_MAX_OUTPUT_TOKENS", "PRIVACY_POLICY_URL",
                    "TERMS_OF_SERVICE_URL", "SUPPORT_URL")
CHATGPT_DOCUMENT = "https://chatgpt.com/oauth/client.json"
CHATGPT_REDIRECT = "https://chatgpt.com/connector_platform_oauth_redirect"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refuse(*args, **kwargs):
        pytest.fail("Hardening tests must not open network connections")

    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    monkeypatch.setattr("urllib.request.urlopen", refuse)


def tools_call(http: TestClient, name: str, arguments: dict) -> dict:
    response = http.post("/mcp", headers=MCP_HEADERS, json={
        "jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": name, "arguments": arguments}})
    assert response.status_code == 200
    return response.json()["result"]


# L1: the wire format of a coded tool error


@pytest.mark.parametrize(("tool", "arguments", "code", "message"), [
    ("connect_business_account", {"service": "slack", "domain": "gmail.com", "role_title": "CRO"},
     errors.DOMAIN_REJECTED, domain_rejection_reason("gmail.com")),
    ("connect_business_account", {"service": "gmail", "domain": "example-corp.com", "role_title": "CRO"},
     errors.OAUTH_PENDING, COMING_SOON["gmail"]),
    ("ingest_data", {"service": "slack", "query": "pipeline", "max_items": 1001},
     errors.QUOTA_EXCEEDED, "max_items is outside the free-tier monthly quota of 1000 chunks."),
])
def test_stable_code_follows_the_sdk_prefix_on_the_wire(tool, arguments, code, message):
    with TestClient(server.http_app(), base_url=BASE) as http:
        result = tools_call(http, tool, arguments)
    assert result["isError"] is True
    assert result["content"] == [{"type": "text", "text": f"Error executing tool {tool}: {code}: {message}"}]
    text = result["content"][0]["text"]
    assert not text.startswith(code)
    parsed = WIRE_ERROR.fullmatch(text)
    assert parsed is not None
    assert (parsed["tool"], parsed["code"], parsed["message"]) == (tool, code, message)
    assert parsed["code"] in errors.STABLE_CODES


def test_uncoded_tool_errors_carry_only_the_sdk_prefix():
    with TestClient(server.http_app(), base_url=BASE) as http:
        result = tools_call(http, "connect_business_account",
                            {"service": "slack", "domain": "example-corp.com", "role_title": "   "})
    assert result["isError"] is True
    assert result["content"][0]["text"] == "Error executing tool connect_business_account: A role title is required."
    assert WIRE_ERROR.fullmatch(result["content"][0]["text"]) is None


def test_coded_error_text_before_the_sdk_prefix_is_code_then_message():
    error = CodedToolError(errors.JOB_NOT_FOUND, "Ingestion job was not found.")
    assert str(error) == "JOB_NOT_FOUND: Ingestion job was not found."
    assert (error.code, error.detail) == (errors.JOB_NOT_FOUND, "Ingestion job was not found.")
    assert "Error executing tool <name>: <CODE>: <message>" in CodedToolError.__doc__


# L2: the quota belongs to each signed-in user's organization record


@contextmanager
def signed_in(subject: str):
    context = actor_subject.set(subject)
    try:
        yield
    finally:
        actor_subject.reset(context)


def connect(role_title: str = "CRO") -> dict:
    return service.connect_business_account("slack", "example-corp.com", role_title)


def ingest(max_items: int) -> dict:
    return service.ingest_data("slack", "pipeline", max_items)


@pytest.fixture
def ten_chunk_quota(monkeypatch):
    # service imports the constant by name; ingest and store read it from domain at call time.
    monkeypatch.setattr(domain, "MONTHLY_CHUNK_QUOTA", 10)
    monkeypatch.setattr(service, "MONTHLY_CHUNK_QUOTA", 10)


def test_colleagues_at_one_domain_each_have_their_own_quota(ten_chunk_quota):
    store = current_store()
    with signed_in("synthetic-subject-alice"):
        connect()
        assert ingest(10)["chunks_ingested"] == 10
        with pytest.raises(CodedToolError, match="QUOTA_EXCEEDED"):
            ingest(1)
        alice = store.get_organization_by_domain("example-corp.com")
        assert store.monthly_chunk_count(alice.id) == 10
    with signed_in("synthetic-subject-bob"):
        assert store.get_organization_by_domain("example-corp.com") is None
        connect()
        assert ingest(10)["chunks_ingested"] == 10
        bob = store.get_organization_by_domain("example-corp.com")
        assert store.monthly_chunk_count(bob.id) == 10
        # Each record is private to its subject, so one colleague cannot even read the other's count.
        with pytest.raises(CodedToolError, match="AUTHORIZATION_REQUIRED"):
            store.monthly_chunk_count(alice.id)
    assert alice.id != bob.id
    assert alice.domain == bob.domain == "example-corp.com"
    assert (alice.subject, bob.subject) == ("synthetic-subject-alice", "synthetic-subject-bob")


def test_one_users_roles_at_one_domain_share_that_users_quota(ten_chunk_quota):
    store = current_store()
    with signed_in("synthetic-subject-alice"):
        first = connect("CRO")
        assert ingest(10)["chunks_ingested"] == 10
        second = connect("CFO")
        assert first["role_id"] != second["role_id"]
        with pytest.raises(CodedToolError, match="QUOTA_EXCEEDED"):
            ingest(1)
        organization = store.get_organization_by_domain("example-corp.com")
        assert {store.get_role(first["role_id"]).organization_id,
                store.get_role(second["role_id"]).organization_id} == {organization.id}
        assert store.monthly_chunk_count(organization.id) == 10


# Documentation consistency for the hardened behavior


def doc(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def prose(text: str) -> str:
    """Markdown without fenced code blocks or link targets, where style rules apply."""
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    return re.sub(r"\]\([^)]*\)", "]", text)


@pytest.mark.parametrize("name", HARDENED_DOCS)
def test_hardened_docs_follow_the_house_style(name):
    text = prose(doc(name))
    assert "\u2014" not in text  # the em dash character
    assert "!" not in text
    banned = r"\b(?:delve|landscape|tapestry|game-changer|revolutioni[sz]e|unlock|seamless|robust|leverag\w*|judgment layer|clone)\b"
    assert re.search(banned, text, flags=re.IGNORECASE) is None


@pytest.mark.parametrize("name", ["README.md", "PRODUCTION_LAYOUT.md"])
def test_documented_runtime_settings_match_the_code(name):
    text = doc(name)
    assert re.search(rf"`OPENAI_REASONING_EFFORT`[^\n]*default `{runtime.DEFAULT_OPENAI_REASONING_EFFORT}`", text)
    assert re.search(r"`OPENAI_RESPONSES_MAX_OUTPUT_TOKENS`[^\n]*32 to 32768", text)
    for value in ("`OAUTH_CIMD_CLIENT_IDS`", CHATGPT_DOCUMENT, CHATGPT_REDIRECT, "`SLACK_HISTORY_RATE_CLASS`",
                  "`LEGAL_PAGES_EFFECTIVE_DATE`"):
        assert value in text, value
    for removed in REMOVED_SETTINGS:
        assert f"`{removed}`" not in text, removed
    assert f"waits at most {service.MAX_PACED_WAIT_SECONDS:.0f} seconds" in text


def test_quota_wording_matches_the_organization_scope():
    assert domain.MONTHLY_CHUNK_QUOTA == 1000
    readme = doc("README.md")
    assert "1,000 indexed chunks per calendar month" in readme
    assert "organization record" in readme and "not shared across colleagues" in readme
    for name in HARDENED_DOCS:
        assert "per organization per month" not in doc(name)


def readiness_steps() -> list[str]:
    final = doc("SUBMISSION_READINESS.md").rsplit("\n## ", 1)[1]
    return re.split(r"^\d+\. ", final, flags=re.MULTILINE)


def test_readiness_ends_with_ordered_actions_and_no_agent_submission():
    final = doc("SUBMISSION_READINESS.md").rsplit("\n## ", 1)[1]
    assert final.startswith("Roman's next actions, in order")
    assert [int(number) for number in re.findall(r"^(\d+)\. ", final, flags=re.MULTILINE)] == list(range(1, 9))
    assert "Agents must not submit" in final


# .env.example and deploy.sh forwarding


def env_example() -> dict[str, str]:
    values = {}
    for line in doc(".env.example").splitlines():
        if line and not line.startswith("#") and "=" in line:
            name, value = line.split("=", 1)
            values[name] = value
    return values


def deploy_list(name: str) -> list[str]:
    match = re.search(rf"^{name}=\(\n(.*?)^\)", doc("deploy.sh"), flags=re.MULTILINE | re.DOTALL)
    assert match is not None, name
    return match[1].split()


def test_env_example_and_deploy_forwarding_cover_the_settings():
    example = env_example()
    assert example["OAUTH_CIMD_CLIENT_IDS"] == CHATGPT_DOCUMENT
    assert example["OPENAI_REASONING_EFFORT"] == runtime.DEFAULT_OPENAI_REASONING_EFFORT
    assert example["SLACK_HISTORY_RATE_CLASS"] == "restricted"
    assert example["LEGAL_PAGES_EFFECTIVE_DATE"] == ""
    assert not set(REMOVED_SETTINGS) & set(example)
    forwarded = set(deploy_list("required")) | set(deploy_list("optional")) | set(deploy_list("names"))
    # Railway sets PORT, and local-only or fallback names never belong on the deployed service.
    assert set(example) - forwarded == {"PORT", "RAILWAY_PUBLIC_URL", "WISDOMTWIN_AUTH_DB"}
    assert "OPENAI_RESPONSES_MAX_OUTPUT_TOKENS" in forwarded


# The runbook sets what startup needs before anything depends on it


def production_runtime(patch) -> None:
    for name, value in {
        "WISDOMTWIN_ENV": "production", "PUBLIC_BASE_URL": "https://twin.example.test",
        "WISDOMTWIN_USE_FIXTURES": "0", "WISDOMTWIN_AUTH_DISABLED": "0",
        "DATABASE_URL": "postgresql://synthetic@192.0.2.10/wisdomtwin", "REDIS_URL": "redis://192.0.2.10:6379/0",
        "OAUTH_CIMD_CLIENT_IDS": CHATGPT_DOCUMENT,
    }.items():
        patch.setenv(name, value)
    for name in ("HOST", "OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_CLIENT_SECRET", "OAUTH_CLIENT_ID", "OAUTH_REDIRECT_URIS"):
        patch.delenv(name, raising=False)


def test_runbook_covers_what_production_startup_needs(monkeypatch):
    deploy, sign_in = readiness_steps()[1:3]
    assert f"`OAUTH_CIMD_CLIENT_IDS={CHATGPT_DOCUMENT}`" in deploy and "/health" in deploy
    assert "admin.py provision" in sign_in and "`OIDC_ISSUER`" in sign_in
    production_runtime(monkeypatch)
    runtime.validate_runtime()
    monkeypatch.delenv("OAUTH_CIMD_CLIENT_IDS")
    with pytest.raises(RuntimeError, match="Production requires OAUTH_CIMD_CLIENT_IDS"):
        runtime.validate_runtime()
    monkeypatch.setenv("OAUTH_CLIENT_ID", "synthetic-chatgpt-client")
    with pytest.raises(RuntimeError, match="OAUTH_CLIENT_ID and OAUTH_REDIRECT_URIS together"):
        runtime.validate_runtime()
    monkeypatch.setenv("OAUTH_REDIRECT_URIS", CHATGPT_REDIRECT)
    runtime.validate_runtime()


def test_annotation_reasons_cover_every_tool_with_the_served_values():
    with TestClient(server.http_app(), base_url=BASE) as http:
        tools = http.post("/mcp", headers=MCP_HEADERS, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).json()["result"]["tools"]
    readiness = doc("SUBMISSION_READINESS.md")
    for tool in tools:
        row = next(line for line in readiness.splitlines() if line.startswith(f"| `{tool['name']}` |"))
        for cell, hint in zip(row.split("|")[2:5], ("readOnlyHint", "destructiveHint", "openWorldHint")):
            assert cell.strip().startswith(f"`{str(tool['annotations'][hint]).lower()}`: "), (tool["name"], hint)
