# Production handoff: configuration names only

The intended target is Roman's existing private Railway project `wisdomtwin-plugin`. No services, public domain or successful deployment are established by this handoff. Do not create a duplicate project. The source remains the approved branch and PR [15](https://github.com/RomanBodnarchuk/wisdomtwin-three-rooms/pull/15).

## Exact intended layout

| Service | Source/start | Required relationship |
| --- | --- | --- |
| Web | Repository root `plugin-scaffold`; pinned Dockerfile; `python server.py` | HTTPS origin; health/MCP/OAuth/domain-challenge routes; durable authorization/index storage. `server.py` serves the guarded streamable HTTP app through uvicorn. |
| Worker | Same exact source/image; `celery -A ingest.celery_app worker --loglevel=info` | Same PostgreSQL, Redis and encryption key as web; executes ingestion and retention. Logs per-job skipped-item counts at INFO. |
| Beat | Same exact source/image; `celery -A ingest.celery_app beat --loglevel=info` | One scheduler instance; same queue/database/configuration; schedules daily cleanup. |
| PostgreSQL | PostgreSQL with pgvector | Persistent volume; protected private connection; 1536-dimension index; shared by all app processes. |
| Redis | Queue/broker service | Protected private connection; shared by worker, beat and web. |

The Python base digest and database/Redis verification image digests are in [VERIFIED_EVIDENCE.md](VERIFIED_EVIDENCE.md). The hosting platform's normal build and deployed image remain unverified. Test results are in [REVIEW_FOLLOWUP.md](REVIEW_FOLLOWUP.md); they use synthetic Slack data and do not exercise a real source grant or a hosted deployment.

## Variable names

| Group | Names | Purpose / gate |
| --- | --- | --- |
| App runtime | `WISDOMTWIN_ENV`, `HOST`, `PORT`, `PUBLIC_BASE_URL` | Production binding and actual verified HTTPS origin. `RAILWAY_PUBLIC_URL` is an optional origin fallback. Outside local mode, the `PUBLIC_BASE_URL` host (any port) is the only Host `/mcp` accepts, and a present Origin must be that origin, `https://chatgpt.com` or `https://chat.openai.com`. Requests without an Origin are allowed. |
| Shared durable state | `DATABASE_URL`, `REDIS_URL`, `CONNECTOR_TOKEN_KEY` | Same private services and encryption key across web, worker and beat. A real key is provisioned outside Git. The key also derives (HKDF-SHA256) the HMAC key for stored keyword hashes; rotating it makes everything already encrypted under it unreadable (source credentials and authorization records, including memberships) and stops keyword matching on existing rows until they are re-indexed. After memberships are re-provisioned, each source asks its user for a reconnect, which stores the grant under the new key. |
| MCP client metadata documents | `OAUTH_CIMD_CLIENT_IDS` | The packaged `cimd` client mode needs `https://chatgpt.com/oauth/client.json` here. Comma-separated exact HTTPS document URLs; empty turns client ID metadata documents off. Only listed URLs are fetched (public addresses, no redirects, 64 KiB, one 5-second wall-clock budget for the whole fetch, name resolution included); each accepted document becomes a public PKCE client limited to `twin:read` and is cached for one hour. One request at a time fetches each URL; a failed fetch starts no new one for 60 seconds, and while refreshes fail the last good client keeps serving for up to 24 hours after its cache expires. Listing a URL trusts its owner to define that client's redirect URIs. A malformed entry fails `./deploy.sh --check`, `admin.py` and web startup. |
| Optional predefined client | `OAUTH_CLIENT_ID`, `OAUTH_REDIRECT_URIS` | Set both or neither. Because the server supports RFC 9207 `iss`, ChatGPT uses `https://chatgpt.com/connector_platform_oauth_redirect`, which must appear exactly in `OAUTH_REDIRECT_URIS`. Production startup requires this client or a metadata document. |
| Corporate identity | `OIDC_ISSUER`, `OIDC_CLIENT_ID`, optional `OIDC_CLIENT_SECRET` | Authorized corporate IdP and exact identity callback `https://<host>/oauth/callback/identity`. Operator-provisioned roles/source identities remain a separate trusted input. |
| Slack activation | `SLACK_CLIENT_ID`, `SLACK_CONNECTOR_ENABLED`, `SLACK_POLICY_APPROVED` | Only after actual commercial permission, authorized PKCE app configuration and a permitted live grant/test. PKCE code exchange does not use a Slack client secret. |
| Slack method limits | `SLACK_HISTORY_RATE_CLASS` | Default `restricted`: one current-access history/replies read per app/workspace/method per minute, with pages of at most 15 messages. `tier3` is an explicit operator assertion of verified Marketplace/internal/exempt eligibility; never infer it from a successful request. Under `tier3`, reads of one method are 1.2 seconds apart and one question waits at most 4 seconds in total. Search is conservatively paced at 20 requests/minute. |
| Existing Slack grant refresh | `SLACK_TOKEN_REFRESH_ENABLED`, `SLACK_CLIENT_SECRET` | Default off. Refresh only an existing rotating read-only user grant; HTTPS server refresh requires the existing app secret. This does not enable rotation, alter app settings or create a new grant. Nonrotating Slack tokens have no invented expiry. |
| Model operation | `OPENAI_API_KEY`, `OPENAI_EMBEDDING_MODEL`, `WISDOMTWIN_ALLOW_PAID_MODEL_APIS` | Separately authorized API spending is required for real indexed ingestion. Subscription credits do not establish API access. |
| Optional backend generation | `WISDOMTWIN_GENERATION_MODE`, `OPENAI_GENERATION_MODEL` | Default extractive evidence supports ChatGPT synthesis; backend Responses requires the same spending approval. |
| Responses budget | `OPENAI_RESPONSES_MAX_OUTPUT_TOKENS` | Total reasoning and visible output, 32 to 32768; an empty or other value stops startup. Required when `responses` mode and paid APIs are both on. No automatic increase or paid retry occurs. |
| Responses effort | `OPENAI_REASONING_EFFORT` | Reasoning effort; default `low`. Allowed values: `low`, `medium`, `high`, `xhigh`, `max`. Any other value stops startup. |
| Hosted policies | `LEGAL_PAGES_EFFECTIVE_DATE` | Date the operator adopted `/privacy` and `/terms`. Until it is set, both pages say they are not in effect and the release build refuses them. |
| Domain challenge | `OPENAI_APPS_CHALLENGE` | The portal's actual challenge, served at `/.well-known/openai-apps-challenge`. |
| Guarded test modes | `WISDOMTWIN_USE_FIXTURES`, `WISDOMTWIN_AUTH_DISABLED`, `WISDOMTWIN_AUTH_DB` | Loopback synthetic tests only. Public deployment must keep fixture/auth-disabled modes off. |
| Gated Google scope | `GMAIL_CONNECTOR_ENABLED`, `DRIVE_CONNECTOR_ENABLED`, `GOOGLE_REVIEW_APPROVED`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Remain off; provider verification and full-content implementation are unfinished. Google grants use online access, so they need reconnecting after the lifetime Google returns. |

No values, credentials or actual provider grants are supplied here. [.env.example](.env.example) lists every name with a conservative default, including `OAUTH_CIMD_CLIENT_IDS=https://chatgpt.com/oauth/client.json`, `OPENAI_REASONING_EFFORT=low` and `SLACK_HISTORY_RATE_CLASS=restricted`. `./deploy.sh` requires the OIDC names in addition to the core runtime names. Without OIDC, corporate sign-in at `/oauth/consent` returns 503. A healthy container alone does not establish a working corporate or source login.

`./deploy.sh --deploy` copies only the names in its own lists to Railway, and only those that are non-empty in the calling shell. `./deploy.sh --check` validates the configuration and performs no deployment.

The reverse proxy must preserve the Host header. A second public hostname, such as a custom domain next to the Railway domain, gets 421 on `/mcp` because only the `PUBLIC_BASE_URL` host is accepted.

## Safe next action

First review the exact tested follow-up commit and the [readiness checklist](SUBMISSION_READINESS.md). Then, within the separately approved hosting/configuration scope, prepare these five services in the existing private project, register the intended callbacks and assign identities. Run `./deploy.sh --check` privately with the actual required configuration; it performs no deployment. Before any public run, verify the host's hash-locked build and fail-closed auth configuration. Actual service creation/deployment, new credentials/grants, irreversible Slack PKCE changes, model spending and legal adoption remain Roman/parent-coordinated approval steps.

After hosting approval, validate real HTTPS discovery, signed login/PKCE/resource checks, Host and Origin rejection, current-access retrieval, revocation/replay, deletion and queued retention. Only observed evidence can replace the package's placeholder origin. Do not upload the current candidate ZIP as a completed plugin.
