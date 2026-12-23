# WisdomTwin privacy policy

This policy covers the WisdomTwin plugin for ChatGPT and Codex and the hosted service behind it. It does not change the policies for the WisdomTwin website or any separate customer agreement.

## Who is responsible

WisdomTwin, Inc., a Delaware corporation, operates the service and decides how your data is used. The plugin is published in the directory by Roman Gregory Bodnarchuk, Co-Founder and CEO of WisdomTwin, Inc. Contact us at [privacy@wisdomtwin.ai](mailto:privacy@wisdomtwin.ai).

If your employer set up WisdomTwin for you, your employer also decides who gets access and which role each person holds.

## What the service does

WisdomTwin keeps a private index for one role in your organization and answers business questions with links to the source messages. Slack is the only source. Access to it is read-only: the service cannot send messages, or edit, share or delete anything in Slack.

## What we collect

- **Your identity.** Your business email address and domain, the identifier your organization's sign-in provider gives you, your assigned roles, and your Slack workspace and user identifiers.
- **Your source connection.** The access credential Slack issues when you approve access. We store it encrypted.
- **Your role's index.** For each message you choose to index: a numeric representation of its text, a link to it, an identifier for its author, a content fingerprint and keyed fingerprints of its words. We do not store the message text in the index.
- **Your indexing requests.** The search words and item limit you give when you index messages, with the progress and result.
- **Your questions and the matching messages.** We process them to answer you and do not keep them afterwards.
- **Security and activity records.** Sign-in and permission records, the times of requests to Slack, and an activity log with the action, its result, the time, and the organization and role. The log does not contain your questions or message text.

The fingerprints and numeric representations are still business data. Someone with both our database and our encryption key could recover words from them, so we protect them as we protect other customer data.

## What we do not want

Do not index payment card data, health information, government identifiers, passwords or access keys. The service skips messages that contain recognizable identifiers of these kinds, messages that look like instructions to an AI system, and messages that mention certain sensitive topics, such as medical records or passports. We record how many messages were skipped, not what they said. The filter recognizes common patterns only, so it can miss some.

## How we use it

We use this data to sign you in, confirm your role, connect your source, build your index when you ask, answer your questions with citations, enforce usage limits, keep the service secure and carry out deletion requests. We do not sell it, use it for advertising, build profiles of people with it or train AI models on it.

## Who receives it

- **OpenAI, through ChatGPT or Codex.** Answers and cited excerpts are returned to the product where you asked. Your ChatGPT or Codex settings control how long they are kept there.
- **OpenAI, through its API.** We send message text and questions to OpenAI's API to create the numeric representations used for search. If answer generation is turned on, we also send the question, the matching excerpts and a one-way hash of your user identifier.
- **Slack.** We send your credential and our requests to Slack to read the messages you can access.
- **Our hosting provider.** Railway runs our servers, database and job queue.
- **Your organization.** Its administrators manage membership and roles.
- **Authorities.** We disclose data when the law requires it.

These providers may process data in the United States and in other countries where they operate.

## How long we keep it

- **Your role's index, connection, credential and indexing requests:** until you ask us to delete them, or until 30 days pass without activity in the role. A daily job then deletes them.
- **Activity log:** 30 days.
- **Records of used credential refreshes:** 30 days, to stop a used credential from being replayed.
- **Membership records:** until your organization removes you. After that we keep a random-looking identifier and a counter, so that old sign-ins cannot become valid again.
- **Backups:** until our hosting provider's backup copies expire.

Deleting your index does not delete anything in Slack.

## Your choices and rights

- Disconnect WisdomTwin in ChatGPT or Codex at any time.
- Remove WisdomTwin's access in your Slack account. The service then can no longer read or cite those messages.
- Ask us for a copy of your data, a correction, or deletion of your role's index at [privacy@wisdomtwin.ai](mailto:privacy@wisdomtwin.ai). We answer within 30 days. We may ask your organization to confirm the request.

Depending on where you live, you may have more rights, including the right to object, to move your data and to complain to a data protection authority.

## Security

Connections use HTTPS. Source credentials and sign-in records are encrypted in our database. Every request is checked against your current identity, role and source access. No system is completely secure. If a breach affects your data, we will tell you and your organization as the law requires.

## Children

WisdomTwin is a business service. It is not meant for anyone under 18.

## Changes

We post changes here with a new effective date. If a change affects how we use data you already gave us, we tell your organization first.
