# Configuration

Start with the [first-run wizard](first-run.md). The wizard and normal tabs use the same saved configuration. **Initial setup** is in the top bar; rerunning it preserves credentials, rooms and device OAuth data, and requires fresh voice confirmations.

## Dashboard sections and scope

| Location | Settings and scope |
| --- | --- |
| **AI Assistant → Connections** | AI provider and model for the whole house, account balance/limits, and shared HA MCP connection |
| **AI Assistant → Responses** | Effort, reply style, units and time for shared settings or one speaker |
| **AI Assistant → Context** | Assistant identity, visible instruction preview, shared household facts and additional speaker context |
| **Speech and rooms → Voice** | Whisper, Piper, response/recognition language and listening behavior; shared defaults or one speaker |
| **Speech and rooms → Commands** | Local command phrases, time units, number words and music aliases; shared defaults or one speaker |
| **Speech and rooms → Rooms** | Shared local rooms, speaker display names and explicit HA mappings |
| **Settings** | Network, shared speaker arbitration, local HA preference and transcript retention |
| **Timers / Diagnostics** | Events for all speakers or the selected device |

Scope labels identify installation-wide settings, **Shared speaker settings** (used when a speaker has no override) and device overrides. The speaker selector is hidden in global connection/room sections. Background refresh updates data while preserving edits, expanded details, focus and selected text. The dashboard has one dark theme. EN/PL is a browser preference, independent of speech.

## AI connections and models

Choose **Codex CLI**, **OpenAI API** or **DeepSeek API** in **AI Assistant → Connections**, select the model there and save. This choice applies to every speaker; conversations and context remain separate. Changing the dropdown alone does not activate the draft.

| Provider | Setup | Account information |
| --- | --- | --- |
| Codex CLI, installation default | Sign in with your own supported ChatGPT account; refresh the available model list | Quota windows, reset times and daily token data when supported by the installed CLI |
| OpenAI API, experimental | Enter an OpenAI API key, refresh models, select one and save | Link to OpenAI billing; the normal project key does not expose a credit balance here |
| DeepSeek API, experimental | Enter a separate DeepSeek key, refresh models, select one and save | Balance and currency returned by DeepSeek |

Codex keeps an existing CLI or uses the installer’s pinned official package with SHA-256 verification. **Default Codex model** follows the CLI configuration. Saving a shared Codex model takes precedence over legacy per-speaker model overrides; upgrades leave old choices effective until a shared model is saved. The overview reads the effective configuration.

OpenAI and DeepSeek retain separate keys and model choices. An empty key field preserves the saved key; the browser never receives its value. **Delete API key** removes only that provider’s locally saved key, leaving the backend/model unchanged. It is disabled without a saved key. If the active API loses its key, add one or choose another backend yourself. Environment-provided keys must be changed on the server. Deleting a saved key does not revoke it at the provider.

Model lists and access checks use the selected provider/key. A successful check confirms model access and optional MCP tool discovery, not available credit or an audible answer. **Connected** reflects the latest check or Codex sign-in, and a known API failure is shown separately. Codex sign-in alone is not a response test. API usage is billed separately from ChatGPT; complete a real voice test on your own speaker. Automated adapter checks do not establish physical-speaker compatibility for either API backend.

### Response settings

Effort and reply style stay in **Responses** and support speaker defaults/overrides. OpenAI uses the selected effort. DeepSeek maps Low to disabled thinking (`none`), Medium to `low`, and High to `high`. Higher effort can increase latency. Supported local timers/HA commands run before cloud AI; failed or uncertain home actions are not automatically replayed or moved to another provider.

## DeepSeek API

Get your own key from [DeepSeek Platform](https://platform.deepseek.com/), choose **DeepSeek API**, refresh the model list and save. The initial model is `deepseek-flash`; use the returned list for account availability. This adapter uses the [Responses API](https://api-docs.deepseek.com/guides/responses_api/) at `https://api.deepseek.com` with locally executed HA MCP tools. DeepSeek web search is not enabled in this integration. The OpenAI web-search option applies only to OpenAI.

## Balance, limits and API errors

Use **Refresh balance / limits** for the selected provider’s saved account. Reads have a 60-second cache and send no AI prompt or HA action. They do not use an unsaved draft key.

- **DeepSeek:** available balance, currency and availability status. This endpoint does not return daily/weekly spend.
- **Codex CLI:** actual quota-window lengths and reset times, commonly five hours and a week. They are not labelled as a daily quota. When supported, account tokens show today and the last seven days in UTC. These totals include other sessions on the same account. Older CLIs may expose limits without token activity.
- **OpenAI:** a billing-dashboard link. Organization Costs/Usage requires a separate admin key; Spoofoogle does not request or store that key for this feature.

Activity and Diagnostics distinguish **No API credit**, **Spending limit**, **API credit / quota**, **Request limit**, rejected keys, unavailable models, timeouts and provider outages. Matching spoken messages use the seven supported response languages. A known provider error affects the connection display and is invalidated on a key change or cleared after a successful voice API answer. A model-access check does not clear a credit error. Older activity without an error code remains a generic API error. If an HA action was already dispatched, unconfirmed execution takes priority: check the device before repeating. See [troubleshooting](troubleshooting.md#api-billing-and-request-limits).

## Home Assistant

HA is optional for all three backends. Without it, prepare a speaker with **Without Home Assistant for now** for conversations and native timers. Each device still needs Google Home pairing, identity-bound bootstrap/OAuth preparation and an audible test.

Configure the shared MCP form in **AI Assistant → Connections**. Use one compatible [ha-mcp server](https://github.com/homeassistant-ai/ha-mcp), exposing the custom `ha_*` interface listed in [README](../../README.md#what-you-need). The built-in HA MCP integration is not a drop-in replacement. The UI’s **Where do I find the HA-MCP URL?** shows both supported installation paths:

| HA-MCP installation | Where to obtain the full endpoint |
| --- | --- |
| HA-MCP Server integration inside HA | Settings → Devices & services → HA-MCP → Configure; enable Local network access, submit, reopen and copy the local direct-access URL, usually port 9584 |
| Home Assistant MCP Server app/add-on | Settings → Apps/Add-ons → Home Assistant MCP Server → start → Logs; copy the full MCP Server URL, usually port 9583 |

Paste the complete URL including its secret path. The usual secret-URL variant leaves Bearer empty; other compatible servers may need a token. The HA dashboard URL or a bare host/port is not the endpoint. A blank saved-URL field preserves the existing address; changing the URL without a token removes the old token. Save and check access: **Connected** appears only after a successful check of the current connection. Changing credentials invalidates that check. Restart already running speaker handling after changing MCP.

The same connection serves the local HA route, Codex CLI and both API adapters. After a successful MCP check, **Prefer local Home Assistant** is enabled if no choice was saved; an explicit opt-out is preserved. Without a verified connection it is not enabled automatically. Expose intended entities to HA Assist for the native local route; this does not restrict every MCP tool. [Full HA setup](first-run.md#connect-home-assistant).

## Speakers, names, rooms and firmware

Discovery reads Google Cast mDNS advertisements, initially using the name supplied by the speaker. It does not need HA. UUID/MAC validation preserves identity; a name or matching IP is insufficient. A scan result is fresh for five minutes. Preparation attempts fresh discovery for an unprepared device if needed. A factory reset can change UUID: choose the current entry and retire the inactive old profile.

| Item | Behavior |
| --- | --- |
| Spoofoogle display name | An editable local label; does not rename Google Home/HA or change identity |
| Local room | Stable local ID, available without HA; renaming retains assignments |
| HA room | Read from HA using its stable area/device IDs and matched through the speaker’s Cast UUID |
| Local-to-HA mapping | Explicit area selection; saving applies it to speakers assigned to that local room and enables their HA access after verified readback |
| Firmware/build | Read-only Cast metadata from the last network scan, cached when available; unknown means it could not be read |

For HA binding, Google Cast must discover the speaker in HA. Changing HA mode or using the manual device room editor requires stopping handling first. Direct room selection in Speech and rooms handles the affected worker’s stop/resume automatically and verifies the saved assignment. Adding HA later does not require reinstalling. The firmware label reports versions; it does not download, flash or update firmware.

Use [the preparation sequence](first-run.md#5-prepare-and-test-each-speaker): shared TLS is automatic; the device download window is up to five minutes. After restarting the indicated speaker and waiting for it to start, ask a question during the countdown. The helper can fetch device-specific baseconfig and OAuth without opening unrestricted speaker Internet access. Confirm only an actually audible, correct reply.

A successful setup test is historical. A running manager/process or existing TLS files do not establish current voice readiness. After a restart a configured speaker may wait for a new question/voice connection. Auxiliary `play.googleapis.com`/`www.googleapis.com` events remain diagnostic when native speech works; rejection of the S3 voice connection affects readiness.

When HA rooms are available, **Speaker names and rooms** offers a direct HA selector for each speaker. It uses the same verified background mapping process, pauses only the affected active speakers and resumes them after the change. It does not silently move other speakers from an existing local room. **Local rooms and HA mapping** is optional/collapsible; it stays available with no HA, an empty/unavailable list, an existing unmapped assignment, or an explicit **Choose a local room** action. A speaker without an HA assignment can be prepared in the visible standalone mode when no rooms are available; an existing HA assignment and explicit user choice take priority.

## Speech and local commands

**Voice** separates Whisper recognition language/model from response language/Piper voice. Download and verify weights before saving their selection. A download alone does not switch models. Automatic recognition can misidentify short commands. Advanced recognition hints guide vocabulary; they do not replace a transcript.

The saved Whisper language selects a matching validated catalog in `app/assets/local_commands/`; missing or invalid catalogs fall back to EN, and `auto` always uses EN. This release ships PL, EN, DE, FR, ES, IT and NL. Custom fields are stored separately and survive the later addition of another language catalog. UI language never translates custom phrases, units, room aliases or household context. An English panel with Polish recognition intentionally shows Polish spoken examples, with an explicit recognition-language label. Change Whisper/profile settings to use different spoken commands. [Editable phrases, units and number words](voice-commands.md).

### Refreshing Home Assistant devices by voice

Default PL/EN/DE/FR/ES/IT/NL sync and status phrases follow the Whisper profile. “Sync devices” refreshes shared entity/device/room metadata, not current state, hardware pairing or HA integrations. Work can continue in the background after a short acknowledgement; the job has a 30-second budget. Concurrent requests share a job; a short repeat reuses its result. Failed refreshes preserve the old catalog. Check Assist exposure for newly added entities. [Command behavior](voice-commands.md). Spoken sync results follow Piper in the same seven languages; the UI locale does not select command or response language.

## Native timers

Timers belong to a speaker; use names for independent timers. Create, list, cancel and stop by voice near the owner. Remote cross-speaker cancellation is not implemented. An unconfirmed cancellation remains unconfirmed.

For a sound test, select a speaker in **Timers** and follow the displayed five-second voice command. Examples use its saved phrases and seconds unit. Stop the ringing with its displayed stop phrase. Native operations need the voice conversation; there is no one-click native sound test or panel timer creation. The old three-second local/Cast test is shown only for the legacy transport, not for native speakers. No Cast replacement alert is enabled. [Timer troubleshooting](troubleshooting.md#timer-sound-test).

## Speaker selection and transcripts

The shared arbitration mode is in **Settings → Which speaker responds?**; technical comparisons remain in **Diagnostics**. It is a household policy, not an individual speaker setting. This release does not change an existing mode or guarantee the closest microphone wins. Compare real utterances in adjacent rooms: gain, acoustics and timing differ.

Fresh installations enable transcripts with **six-hour retention**; audio recording is off. Change saving/retention in **Settings**. Upgrades preserve existing privacy choices. [Data flow and credentials](privacy.md).

## Assistant identity, units and time

Set the assistant name (default **Spoofoogle**) and neutral/feminine/masculine grammatical form in **AI Assistant → Context → Assistant identity**. Set Celsius/Fahrenheit, 12/24-hour time and timezone in **Responses → Units and time**. Choose All speakers for shared settings or one speaker for an override. The grammatical form controls AI wording, not the Piper voice or Google wake word.

Defaults are Celsius, 24-hour time, neutral form and `server` timezone. `server` uses the operating system timezone of the Spoofoogle host, which may be UTC; it does not guess the speaker's location or read the HA timezone. Enter an IANA zone such as `Europe/Warsaw` to override it. Daylight-saving changes use the timezone database. Each AI request receives fresh local time, its UTC offset and the requested display format. These presentation settings do not change the host clock or device configuration.

Codex CLI, OpenAI and DeepSeek receive the same preferences in their effective instructions. Changes apply on the next question; a persistent Codex session refreshes its instructions when needed. Model adherence is not a physical guarantee. Local HA temperature answers with explicit supported Celsius/Fahrenheit units are also formatted into the selected unit without changing sensor values. Ready-made HA clock/date wording is produced by HA and follows its configuration; the AI clock preference applies to AI answers.

Factory system instructions have PL/EN/DE/FR/ES/IT/NL variants selected by the **Piper response language**, not the dashboard locale or Whisper recognition language. Existing custom instruction text and household facts are preserved as written. Factory technical instructions no longer appear as editable household facts. Shared facts are stored separately from managed source on a standard installation, so editing them does not modify the packaged instruction file. The effective context preview shows the instructions actually supplied to the backend.

The Context tab shows base assistant instructions immediately, locked by default with an explicit editing option. The separate optional household facts field supplements those instructions; an empty field does not mean an empty AI context. Preview text is never copied into saved household facts.

## Editing the assistant's base instructions

Open **AI Assistant → Context → Assistant instructions** and select **All speakers**. The editor starts locked. **Unlock editing** enables a draft; **Save instructions** stores it and locks the field again. **Cancel** discards the draft. **Restore factory version** loads the current factory text as a draft and still requires Save. It does not erase household facts, identity settings or other languages.

Overrides are keyed by the **Piper response language**, not the dashboard locale or Whisper language. A custom PL version stays saved when switching to EN; EN has its own version. Unsupported factory languages use the English catalog and the editor shows the factory and response language when they differ. Saving a custom version freezes that base text until you edit or reset it; untouched factory instructions can receive release improvements.

Base instructions are separate from automatic name, grammatical form, response language, temperature units, clock preferences and per-turn device/time data. Those still come from their normal settings. Household facts remain separate too. The full backend preview shows the composed system instructions for the selected provider; conversation history and fresh tool/device results arrive during the turn. Only the active language's base is supplied as instructions; other saved language overrides are not added to model turn data.

Factory files live together in `app/voice_agent/`: `AGENTS.pl.md` and `AGENTS.en.md` hold the base rules; `instructions.pl.json` and `instructions.en.json` hold speech, presentation, API and session-preparation templates. Python validates the versioned schema and allowed placeholders before composing them. The old `AGENTS.md` entrypoint and existing custom installation instructions remain compatible.

User overrides live in `agent_context.json → instruction_overrides`, under the existing shared configuration/inheritance mechanism. They are user data, excluded from public source and preserved by updates/backups. A reset records factory selection instead of copying factory text into user data, so later factory improvements apply. Each override is limited to 16,000 characters, with a combined 48,000-character limit. Existing household facts and custom installation files are preserved.

## HA context hints, temperature answers and model discovery

The read-only HA context helper uses PL/EN/DE/FR/ES/IT/NL vocabulary from `app/assets/ha_intents/`. It matches word boundaries and configured room aliases, ranks relevant rooms before the result limit and keeps other candidates. Identity context contains names/IDs/areas, not cached device states. Optional fresh light-state reads use only `ha_search`; recognized control commands and compound questions containing control verbs skip this optimization. Ordinary HA/MCP routing remains responsible for actions.

The optional exact-query temperature path still uses `local_temperature_queries.json` to identify a sensor. Its answer does not invent a room name. Response language follows Piper, units follow assistant preferences, and only explicit Celsius/Fahrenheit source values are converted. Missing sensor readings receive a localized unavailable message. Temperature phrases live in `ha_intents/temperature.json`.

API model discovery uses the chosen provider/account and keeps future OpenAI model families and pro tiers visible. Declared text input/output modalities are used when present; otherwise only known non-text task names are excluded. DeepSeek identifiers remain consistent with the provider's existing validation. The result is a candidate list, not a Responses/options compatibility certificate: [OpenAI lists basic availability metadata](https://developers.openai.com/api/reference/resources/models/methods/list), while [DeepSeek additionally documents modalities](https://api-docs.deepseek.com/api/list-models/). Listing performs metadata reads, with no inference or automatic model selection change.

Older timer parsing remains compatible. PL/EN time vocabulary and default conversation endings reuse the local-command catalogs; the remaining compatibility vocabulary is in `app/assets/speech_compat/time_data.json`. Compatibility grammar remains in Python. Unused room vocabulary and the unused WORDS table were removed.

### Migration of old conversation-ending settings

During configuration initialization, an old `conversation_end_phrases` value is removed from shared defaults, speaker overrides and materialized speaker settings. Actual custom phrases move into `voice_command_profiles[whisper_language].phrases.conversation_end`, with replacement enabled for that action only. Existing new-format endings, including an explicit empty list, keep priority; other actions and saved language profiles stay unchanged. Recognized historical factory lists are discarded so the current recognition-language catalog supplies defaults. New installations never write the legacy field.

Original changed files are backed up privately under `runtime/config_migrations/conversation-end-*/`. Conversion is idempotent and validates all planned changes before writing; shared defaults are converted last so an interrupted run can resume. A write failure restores the original values. The updater's own backup also restores the original configuration if a release fails its startup checks. Runtime matching reads only the current command profiles; the old name is accepted solely at the migration/import boundary.

### Failed settings writes

Before saving shared speech or AI preferences, the backend validates the result for every affected speaker, including its overrides. A conflict rejects the change before any configuration file is written. Settings writes and their readback use a recoverable transaction: original files and links are retained privately in `runtime/settings_backups/`, and an unfinished `runtime/settings_transaction.json` is recovered under the configuration lock at initialization. A write/readback failure restores the earlier values. Backups remain local user data and are not included in public exports. A failure to append the nonessential audit log does not turn a successfully committed settings change into an error.


Once a settings transaction is durably marked complete, a failure to remove its journal only defers cleanup; it does not report the committed save as failed or restore older values.

## Speech language coverage

The dashboard remains PL/EN. Voice features have matching PL, EN, DE, FR, ES, IT and NL catalogs:

| Feature | Language source |
| --- | --- |
| Local timer/sync/end-conversation commands, music recognition and retry hints | Saved Whisper recognition language; auto uses EN |
| Base instructions, API policy, name/gender/units/time instructions | Assistant response language (Piper) |
| Timer/sync/system/API-error replies, music replies and temperature unit labels | Assistant response language (Piper) |

Music also supports an explicit recognition-language override. Household facts, custom instructions, command overrides, names, aliases and entity IDs are never automatically translated. Switching language selects the saved profile; it does not overwrite another language. Resetting instructions affects only that response language. Actual voice synthesis needs a downloaded matching Piper model. HA/MCP may return its own text; HA's native conversation support and exposed entities depend on that installation, not merely on a Spoofoogle translation file.

Factory instructions live in `app/voice_agent/AGENTS.CODE.md` and `instructions.CODE.json`. API error texts and recognition retry vocabulary are in `app/assets/speech_messages/`. They belong to the managed source manifest and worker fingerprint. User edits remain in private configuration; the updater preserves them.

Spoken system messages are in `app/assets/speech_messages/system.json`, with stable identifiers and PL/EN/DE/FR/ES/IT/NL translations. `speech_system_messages.py` only loads/validates the catalog, selects the response language and inserts bounded template arguments such as `count` and `owners`. Message content, punctuation and spaces are preserved. Caller code uses identifiers instead of Polish sentences. Missing language catalogs use EN; unknown message IDs fail rather than being spoken. This is managed source, not a replacement for the user's command or instruction settings.

## Claude Code

Install [Claude Code](https://code.claude.com/docs/en/setup) on the server and run `claude auth login` as the user that runs Spoofoogle. In **AI Assistant → Connections**, choose **Claude Code** and a model (Haiku by default), then save. Saving checks the sign-in without sending a question to the model.

Questions use your Claude plan limits. `ANTHROPIC_API_KEY` is deliberately ignored so that API charges are not incurred. Claude can only use web search and the `ha_search`, `ha_get_state`, `ha_call_service`, `ha_list_floors_areas` and `ha_get_skill_guide` tools; it has no file or terminal access. One prepared Claude Code process waits in the background for each running speaker and uses RAM.

## Speech recognition with Groq

In **Speech and rooms → Voice → Speech to text**, choose **Groq API**, paste a key from the [Groq console](https://console.groq.com/keys) and save. The choice applies to all speakers. Recognition uses `whisper-large-v3-turbo`, and `whisper-large-v3` when an utterance is retried.

The local Whisper model is still required: it takes over when Groq does not respond. After an error, Groq is skipped for 60 seconds.

## Cloud voice with Azure

In **Speech and rooms → Cloud voice**, choose **Azure Speech**, select the region of your Azure Speech resource, enter a voice such as `pl-PL-ZofiaNeural`, `pl-PL-AgnieszkaNeural` or `pl-PL-MarekNeural`, paste the resource key and save. Saving checks the key and that the voice exists in that region. The choice applies to all speakers; speaking speed follows the Piper setting.

Answers are synthesized as 24 kHz WAV by Azure neural voices. The local Piper voice is still required: it speaks when Azure does not respond. After an error, Azure is skipped for 60 seconds. The free Azure tier (F0) includes 0.5 million characters per month.
