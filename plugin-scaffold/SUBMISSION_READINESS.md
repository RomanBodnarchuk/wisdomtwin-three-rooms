# Submission readiness

**Status, December 23, 2026: code and package ready for deployment. Not deployed, not submitted.** The candidate ZIP keeps the placeholder host `https://REPLACE_WITH_RAILWAY_PUBLIC_URL` and is named NOT FOR SUBMISSION. Passing these checks does not promise acceptance by OpenAI.

## Done in this repository

| Requirement | Where |
| --- | --- |
| Package format, listing text, icon, two skills, five positive and three negative review cases, release notes | `plugin.json`, `mcp.json`, `assets/`, `skills/`, checked by `./package.sh --check` |
| Sign-in settings inside the ZIP, required for new submissions | `mcp.json`: OAuth with `cimd`, so there is no client ID or secret to manage |
| ChatGPT sign-in protocol | Client metadata documents, PKCE, resource binding, RFC 9207 `iss`. ChatGPT's live client document passed this server's rules on December 23, 2026. Linking inside ChatGPT is untested until there is a public host. |
| Explicit tool annotations | `server.py`; the reasons to enter in the portal are below |
| Domain verification endpoint | `/.well-known/openai-apps-challenge`, from `OPENAI_APPS_CHALLENGE` |
| Privacy, terms and support pages | Served at `/privacy`, `/terms` and `/support`; not in effect until step 6 |
| Access control, citations, deletion, retention, rate limits | Covered by the test suites in [REVIEW_FOLLOWUP.md](REVIEW_FOLLOWUP.md), with synthetic data only |

## What blocks submission

| Blocker | Why it blocks |
| --- | --- |
| No public host | OpenAI scans and tests a live HTTPS server. |
| No sign-in provider or reviewer account | Reviewers need a working login with sample data and no MFA, email or SMS codes. |
| Slack permission | Slack is the only source. Commercial use needs Slack's approval, and OpenAI does not accept plugins that use a third party's API without authorization. |
| Embedding API spending | Indexing real messages needs an OpenAI API key and `WISDOMTWIN_ALLOW_PAID_MODEL_APIS=true`. ChatGPT subscriptions do not cover the API. The model page lists `text-embedding-3-small` at [$0.02 per 1M tokens](https://developers.openai.com/api/docs/models/text-embedding-3-small). |
| Policies not adopted | The release build refuses pages that say they are not in effect. |
| No walkthrough video | OpenAI requires a recording that shows the test cases. |

Gmail and Google Drive stay off. Gmail needs Google's restricted-scope review. Full message and file indexing and Google refresh tokens are not built. `google-verification/` is preparation, not an approval.

## Reasons for the tool annotations

| Tool | `readOnlyHint` | `destructiveHint` | `openWorldHint` |
| --- | --- | --- | --- |
| `connect_business_account` | `false`: records a role connection and returns an authorization link. | `false`: adds or reuses a connection and deletes nothing. | `false`: limited to the caller's own organization, role and approved source. |
| `ingest_data` | `false`: starts an indexing job and writes to the role's index. | `false`: adds or refreshes index entries and never changes the source. | `false`: reads only the caller's connected workspace. |
| `query_twin` | `true`: searches and returns cited excerpts. It writes only the service's own activity log and last-used time. | `false`: read-only. | `false`: limited to the caller's role index and its sources. |
| `list_twins_status` | `true`: lists the caller's connections. It writes only the service's own activity log. | `false`: read-only. | `false`: limited to the caller's role. |

## Release evidence

```bash
./package.sh --check
./package.sh --candidate
MCP_SERVER_URL=https://<host>/mcp PACKAGE_RELEASE_EVIDENCE=<private file> ./package.sh --release
```

`--release` replaces the placeholder host in both manifests, then checks the live pages, health, OAuth discovery, anonymous 401 and the authenticated tool list. `PACKAGE_MCP_ACCESS_TOKEN` stays in the environment. It never uploads or submits.

The evidence file is private JSON outside Git. It contains `mcp_url`, `publisher`, `privacy_url`, `terms_url`, `package_files_sha256` for every ZIP member, and `published_pages_sha256` for `websiteURL`, `supportURL`, `privacyPolicyURL` and `termsOfServiceURL`. Its `checks` object holds `verified_publisher`, `hosted_legal_adoption`, `oauth_end_to_end`, `source_revalidation`, `deletion_and_retention`, `third_party_authorization` and `reviewer_access`, each with `result: "passed"`, the `path` to a real record and that file's `sha256`. The tool checks that the records exist and match. It cannot check that they are true.

## Roman's next actions, in order

Agents must not submit. Only Roman clicks Submit or Publish, accepts terms, approves spending or signs in with his own accounts.

1. Build the Railway service.
   - Run `railway login`, then open the existing project `wisdomtwin-plugin`. Add PostgreSQL with pgvector, and Redis.
   - Add three services from this repository with root directory `plugin-scaffold`: `web` (`python server.py`), `worker` (`celery -A ingest.celery_app worker --loglevel=info`) and one `beat` (`celery -A ingest.celery_app beat --loglevel=info`).
   - Generate a domain for `web`. On all three services set `WISDOMTWIN_ENV=production`, `PUBLIC_BASE_URL` to that origin, `DATABASE_URL`, `REDIS_URL`, one shared `CONNECTOR_TOKEN_KEY` and `OAUTH_CIMD_CLIENT_IDS=https://chatgpt.com/oauth/client.json`. Leave every source flag off.
   - Check that `https://<host>/health` answers `ok` and that `https://<host>/privacy` loads.
2. Set up sign-in.
   - Create an OIDC web app at your identity provider with redirect URI `https://<host>/oauth/callback/identity` and scopes `openid email`. Set `OIDC_ISSUER`, `OIDC_CLIENT_ID` and, if it has one, `OIDC_CLIENT_SECRET`.
   - Create a reviewer user with a business email and no MFA. Provision yourself and the reviewer with `python3 admin.py provision --file <path>` in a shell on `web`. Keep those files out of Git.
3. Decide on the embedding API key. If you approve the spending, set a monthly limit in the OpenAI dashboard, then set `OPENAI_API_KEY` and `WISDOMTWIN_ALLOW_PAID_MODEL_APIS=true`.
4. Get Slack's permission.
   - Ask Slack for written approval of this commercial use and for the app's rate class. Until Slack confirms Tier 3, keep `SLACK_HISTORY_RATE_CLASS=restricted`; most questions can then verify only one channel a minute.
   - In the Slack app, add `https://<host>/oauth/callback/slack` and the user scopes `channels:history`, `groups:history`, `search:read`, `users:read` and `users:read.email`. PKCE must be on. Slack cannot turn it off again without support, so approve that first.
   - Set `SLACK_CLIENT_ID`, add the Slack workspace and user IDs to each member's provisioning file, then set `SLACK_CONNECTOR_ENABLED=true` and `SLACK_POLICY_APPROVED=true`.
   - Create a sample workspace with synthetic messages about the Acme pipeline for the reviewer.
5. Connect ChatGPT.
   - In ChatGPT, go to Plugins, select the plus button, then **Add custom MCP server**, and enter `https://<host>/mcp`. Sign in as the reviewer and run all eight review cases. If the page shows a different client document URL, add it to `OAUTH_CIMD_CLIENT_IDS`.
   - Delete the test role and check that access stops.
6. Adopt the policies. Have counsel review `privacy-policy.md` and `terms-of-service.md`, including governing law, which the terms leave open. Confirm that `privacy@wisdomtwin.ai` receives mail. Then set `LEGAL_PAGES_EFFECTIVE_DATE`.
7. Record a walkthrough of the review cases, host it at a public HTTPS URL and add it as `review.demo_recording_url` in `plugin.json`. Then run the release build above.
8. Submit at [platform.openai.com/plugins](https://platform.openai.com/plugins).
   - Upload `dist/wisdomtwin-plugin.zip` and choose the verified identity `ROMAN GREGORY BODNARCHUK`. To publish as WisdomTwin, Inc., complete business verification first.
   - Connect the server, put the domain challenge in `OPENAI_APPS_CHALLENGE` and verify it. Fix any findings.
   - Enter the reviewer login in **Review details**, then select **Submit for review**. After approval, publishing is a separate click.

Requirements checked December 23, 2026: [submission](https://developers.openai.com/plugins/deploy/submission), [packaging](https://developers.openai.com/plugins/build/plugins), [sign-in](https://developers.openai.com/plugins/build/auth), [guidelines](https://developers.openai.com/plugins/plugin-guidelines) and [submission errors](https://developers.openai.com/plugins/deploy/submission-errors).
