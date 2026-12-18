# Privacy and data flow

## Local processing and cloud AI

Whisper transcribes audio locally and Piper synthesizes spoken replies locally. The selected cloud backend receives recognized text, the speaker’s conversation and configured household/device context needed for the request. Codex CLI uses your own ChatGPT sign-in; OpenAI API and DeepSeek API use separate saved provider keys. Relevant HA tool inputs/results can be sent to that selected provider. Local STT/TTS does not make the entire assistant offline.

Home Assistant requests use the saved MCP connection. Local HA handling still calls HA; it can avoid a cloud AI request for supported commands. DeepSeek web search is not enabled. The optional OpenAI web-search feature follows OpenAI’s policies. Provider-side retention and billing follow the provider’s terms.

## Stored data and defaults

| Data | Handling |
| --- | --- |
| Panel transcripts | Enabled on fresh installs, six-hour retention; configurable/disableable in Settings |
| Audio recording | Off by default; temporary audio can exist during processing |
| Operational metrics | Bounded local logs; durations, transport outcomes and allowlisted API error categories/status/codes |
| Last provider failure | Private local status bound to a credential fingerprint; no raw error message, key or prompt |
| Timer state | Local per-speaker state; a delivery/cancellation request is not proof of device execution |
| Firmware/build | Read-only discovered version metadata cached with the speaker; no firmware binary download |
| Balance/limits | Requested explicitly for the saved provider account, cached in server memory for 60 seconds; may include account-wide Codex activity |
| UI language / selected speaker | Browser preferences; independent of speech language and credentials |

Installer reruns preserve existing privacy choices, including disabled transcripts. Disabling transcript storage does not prevent cloud AI from receiving text needed to answer. Optional diagnostic capture has its own controls; review Settings/Diagnostics before enabling it. Spoken examples and room/device names remain user configuration even when the interface is English.

## Device setup and credentials

Preparation can retrieve the selected speaker’s own bootstrap/OAuth configuration in a bounded window of up to five minutes. Permission is checked by default, can be unchecked, and download begins only through preparation. This identity-bound cache is needed for compatibility; it is not transferred to a new Cast identity or included in source exports.

The dashboard stores a password hash locally. API and MCP credentials, including secret MCP URL paths, have restrictive file permissions and are omitted from dashboard state. Codex maintains its own authentication storage. The UI returns only key-presence/source flags; it never sends a stored key back to the browser. Deleting a saved provider key leaves the backend unchanged and does not revoke that key at the provider. Environment-provided keys must be changed on the server.

Account reads do not send an AI prompt or run HA tools. DeepSeek receives its key to read its own balance. Codex queries its signed-in account; the figures may include other applications using that account. The OpenAI billing link opens the provider’s site; Spoofoogle does not collect an admin key for organization billing access.

## Sharing and source releases

Installation backups contain sensitive configuration, logs and device identities. Do not publish runtime/, logs, models, OAuth files, recordings, packet captures, keys or Codex authentication. Use [the clean export workflow](development.md), inspect the manifest and run the release audit. A .gitignore does not redact an existing commit or archive. If credentials were disclosed, revoke them with the issuer and review the published history. Public source includes no household/account data or model weights. [Security](../../SECURITY.md).

## Private backups

Assistant instruction overrides, household facts, local room mappings and language-specific command edits are user data. Configuration transactions retain selected original files/links in `runtime/settings_backups/`; older command migrations retain their original settings in `runtime/config_migrations/`. Release backups under `runtime/updates/backups/` may also contain credentials, device identity data and worker logs/transcripts. These directories are private, excluded from source exports and retained locally.

Six-hour transcript retention applies to the live transcript logs, not to an older private backup copy. Backup copies are not automatically pruned. Review completed backups before removing ones no longer needed; never remove a pending transaction or an environment used by `.venv`. [Update recovery and retention](updates.md).

If you choose Groq for speech recognition, the recording of every question, including your voice, is sent to Groq. Claude Code receives the recognized text, conversation, configured context and HA tool results, like the other AI backends. Both options are off by default. If you choose Azure for the voice, the text of every answer is sent to Microsoft Azure; this is also off by default.
