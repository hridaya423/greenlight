# Greenlight progress

Hackathon build, Sat 28 Nov 2026. Submission closes 16:00 GMT. Target: working product by 14:00.

Plan: `docs/plans/2026-11-28-one-take.md`. Interfaces: `docs/CONTRACT.md`.

## Done

- H Agents API verified live (auth, sessions, events, custom tools, cancel).
- Pause on last click proven: session `e565a372` held 150 s in `awaiting_tool_results`, resumed on approval, clicked Save, confirmed on screen 17 s later.
- Screenshots download with the bearer key when redirects are followed.
- Shared models, contract, real-run fixture (`tests/fixtures/events_pause_run.json`), sample ticket (`tests/fixtures/sample_run/`).

- Film track done: `make_film` runs in 1.2 s for 5 shots with captions (Groq `openai/gpt-oss-120b` via `greenlight/llm.py`) and ElevenLabs voice, EN and FR. 9 tests pass.
- Memory track done: route store, intent matching across EN and FR wordings (0.3 to 0.5 s), `break_routes`, `diverged`.
- Vault Anthropic and OpenAI keys are dead or out of credit. `LLM_API_KEY` in `.env` is the working Groq key.

- Engine track done: full loop verified on nopCommerce and on real Zendesk (group, ticket field, macro: 3 of 3). A paused session survived a 6.5 minute hold and still saved.
- Web track done: inbox, live view, film player, consent card, verified state. A real Zendesk ticket renders correctly in the real UI (headless screenshots).
- Zendesk: signed in once through an emailed verification link; default browser profile `10daef7d` saved; engine uses it read-only via `HAI_BROWSER_PROFILE_ID`. `.env` has `ZENDESK_SUBDOMAIN`, so Zendesk is the default target.
- Route memory on Zendesk, create group: cold 9 steps, repeat 7 steps (`ROUTE MEMORY HIT`).
- OrangeHRM probe passed (add employee: paused at 71 s, "Successfully Saved"). Third product for the breadth story.
- Fixes by lead: run time no longer counts the customer's wait; housekeeping shots (copilot panel, banners) dropped; pause caption is a fixed template; caption and pause bar move to the top when the final button sits low.

- Multi-product build live on 8787: `zendesk` (default), `nopcommerce`, `orangehrm`, plus products added by URL (`POST /api/targets`, stored in `data/targets.json`). `Ticket.target` set on all old tickets.
- Route memory rewritten by lead (`memory.remember`): the entry page is the nearest proven page in the form's URL family, labels start there, and repeat sessions start at the entry page (`runner.work` sets `start_url` to `route.deep_link`). Measured on Zendesk: macro 18 steps to 11, ticket field 13 to 8.
- Verified live: French question on Zendesk (FR captions and voice, 7 steps); UI-change repair (`/api/routes/break` then a run: `route_repaired` true, route rewritten); Snipe-IT added by URL only and completed first try (14 steps).
- `GET /api/stats` gives real numbers since `STATS_SINCE` in `.env` (12:06, when the memory fix landed). At 12:14: 7 of 7 verified, 4 products, 13.2 steps cold versus 8.8 remembered (paired).
- Server start: `nohup uv run python -m greenlight.server` (port 8787, serves `web/dist`). Restarting drops in-flight tickets.

- Renamed to Greenlight (package `greenlight/`, `BRAND` in `web/src/api.ts`). Server start is now `nohup uv run python -m greenlight.server`.
- Reliability batch: 19 of 20 runs verified since 12:06 across 4 products; the one failure was a dict-shaped `latest_answer` in `runner.py`, fixed.
- Film polish agent done: stage fills the height, 2x camera push on each target, cinema mode on `F`, stats strip, pause frame never covers the final button.
- Customer chat is the front page (`web/src/Chat.tsx`, served at `/`); the support desk moved to `/?desk=1`. User feedback at 12:26: the dashboard looked like an internal tool and nobody would use it; the product belongs in a support chat.
- Zendesk API: this account cannot create classic API tokens (Zendesk is retiring them). Lead created an OAuth client `greenlight_demo` and an access token through the user's signed-in browser (aside), stored as `ZENDESK_OAUTH_TOKEN` in `.env`. Bearer auth, verified as admin. The user asked for this at 12:28.
- Zendesk trial cleaned through the API: all "One Take ..." groups, macros and ticket fields and the "Warm Welcome" macro deleted. Presets now use natural names (Billing Team, Warm Welcome, Order Number).

## Direction (from the user)

Breadth across products, "onboarding is a URL". The use case must be obvious to a ten-year-old. Demo video: user records one raw take around 14:00, lead cuts it with the `tesseract-video` skill (`tsrct` 0.4.0 is installed at `~/Library/Application Support/Tesseract/bin/tsrct`; the skill pins 0.5.0, upgrade before editing).

- Chat verified on a live Zendesk run (headless, 12:43): replay ready in 55 s, narration audio playing, saved 11 s after the green light. README and banners done.
- User direction at 12:47: a separate page is not the ideal surface, it should be the chat bubble in the corner of the site; and the hero use case should be an everyday one, not Zendesk admin.
- New hero target `toolshop` (`greenlight/config.py`): the public demo shop practicesoftwaretesting.com, shopper Jane Doe (demo login in the target's sign-in line). Address change verified live twice at 12:52 and 12:54 (58 s to the replay, "Your profile is successfully updated!", shop API shows the new address). The profile form needs Phone and State; `scripts/toolshop_reset.py` puts the address back to Vienna and seeds the phone. The shop's database resets on the hour. Route memory does not help here (sign-in dominates: 8 steps repeat versus 7 cold); the memory story stays on Zendesk.

- Bubble widget built and verified live at 13:03 and again at 13:20 on `/shop.html` (real shop in a frame plus `widget.js`): ask, replay, green light, "Show me on the page" closes the panel and the shop page shows the new address. The Chrome extension was dropped (Chrome blocks a public site framing localhost).
- Zendesk ticket in, reply out verified live at 13:02 (public reply with the replay link, then the outcome reply). The OAuth token had expired by 13:23 (401 `invalid_token`), so the watcher is off (`ZENDESK_WATCH=0`) and `scripts/zendesk_reset.py` cannot run until a new token is made in the user's signed-in browser. Zendesk agent runs do not need the token.
- User direction at 13:07: redesign in the Quartz design system (https://design.how/systems/quartz). Done: `web/src/quartz/tokens.css` and `base.css` are the system's own files (MIT), `chat.css` (chat, replay player) and `desk.css` (desk) use only its tokens, `widget.js` carries the same values inline, old `styles.css` deleted. Light theme, flat, ink primary buttons; mint is used only for the bubble, the approve button and the held-button ring.
- Safety bug found at 13:21 and fixed: the agent typed the last field with Enter, which submitted the shop form before the customer agreed (the hold frame showed the shop's success banner). The prompt now forbids Enter outside sign-in, `Step.enter` is parsed, and the runner fails closed if Enter was pressed on the form page before `request_approval`. Verified at 13:23 on shop, Zendesk and OrangeHRM: 3 of 3 saved only after approval.
- `greenlight/config.py`: Zendesk's first preset is now "Returns Team" because "Billing Team" exists in the trial and cannot be deleted without the token.

- 13:27 to 13:35, everyday tasks tested live on public demos: shop return request through the contact form (verified; 33 steps and 207 s cold, 14 and 16 steps on two repeats, the stored route still keeps a documentation detour); demo bank ParaBank added as target `parabank` (bill payment verified in 95 s, stops before Send payment; a transfer was confirmed but went to the same account because the demo user has one account); BlazeDemo flight booking failed honestly after 40 steps (the site shows the same flight whatever is picked) and was removed. Replays now drop sign-in steps by field name (`film.SIGN_IN`, test added) after the bank replay showed the password being typed. Hold frame camera pulled back (`HOLD_ZOOM` 1.35) so the filled form is visible. Tesseract CLI is 0.5.0.
- User asked at 13:36 about switching to design.how Glaze and adding Cognee for memory. Lead's recommendation: neither before submission (Glaze uses different token names so it is a full restyle; Cognee adds an LLM and embedding dependency for no rubric gain). Awaiting the user's call.

- 13:45 to 13:55: the user wanted a relatable product for the video (suggested Netflix) but declined to give a real login because the password would go to H's cloud browser. No personal accounts are used. Tested without logins: Trainline added by URL (`thetrainline.com`): "Book me the cheapest train from London to Manchester tomorrow morning" reached checkout and stopped before "Pay with card" in 2 of 2 runs (151 s and 195 s, 17 to 18 replay shots); after approval it only opens the card form, so the demo ends with "I'll do it myself". Jellyfin public demo added as target `jellyfin` (Netflix-style): "stop the next episode from playing automatically" verified in 87 s with a clean 5-shot replay; a subtitles question wandered and was dropped. Domino's is geo-blocked from H's browser (France) and was removed.

## Remaining

- User records the raw take (script sent 13:05, deltas in the 13:25 message); lead edits with `tesseract-video` (CLI still 0.4.0, upgrade to 0.5.0 was interrupted).
- Refresh README numbers from `/api/stats`, add the video link, public repo (needs the user's go-ahead to push), submit at showcase.hcompany.ai/submit by 15:40.
- Known small items: healed runs show recovery steps in the replay; route memory does not shorten shop runs because sign-in dominates.

## 14:10
- Take failed at 13:59 (ccf0c21c): agent set enter=true on all six address fields and saved before consent; guard failed closed as designed. Enter rule moved to the top of the prompt as a hard rule plus a check line before the approval line. Two address runs after: enter 0/5 both (b80a27e6 verified; a7b9b60d died after approval, ran concurrently on the same account).
- New hero surface: `/stream.html` frames demo.jellyfin.org with the bubble (`data-target="jellyfin"`, `data-after` = playback settings page). Live e2e 14:05 (c48cf060): 99 s to replay, 9 s after green light, checkbox unticked on the page. No typed fields, so the Enter failure cannot occur there.
- `scripts/jellyfin_reset.py` turns autoplay back on. Run both reset scripts before each take.

## 14:18 warm start
- Time before the replay on the streaming run was 36 s boot, 19 s sign-in, 17 s menus, 20 s task. New: `POST /api/warm {target}` starts a session that signs in and parks on a custom `ready` tool; the question is delivered as that tool's result (`Runner.warm`, `ready_call`, `Ticket.warm_steps`). The widget and the idle chat call it on load and every 45 s. One warm session at a time; cold start remains the fallback.
- Measured: 99 s to replay cold, 37 s warm (048bef45, asked 60 s after warming), 54 s when asked 25 s after page load. Bubble e2e on /stream.html passed at 14:16 with the box unticked on the page.
- Steps and seconds on a warm ticket count from the question; input tokens include the warm-up.

## 14:25 voice
- Mic button in the composer (browser speech recognition) sends a spoken question; while the ask card is showing the chat listens and approves on the words "green light", showing what it heard. Widget iframe allows the microphone.
- Verified with a stubbed recognizer in mock mode (spoken question sent, "okay green" shown, "okay green light" approved, no page errors). Not verified with a real microphone: headless Chromium has no speech service.
- Voiceover script delegated to Gemini 4 Neon (antigravity).

## 14:35 takeover replay
- In the bubble, pressing play expands the panel to the whole page (widget size mode `full`, Player `takeover` prop reusing cinema mode) with the ask card beside the replay; it shrinks back after the decision. Verified in a mock walkthrough at 1440x900 (scratchpad `c/`), not on a fresh live run.

## 15:06 demo video
- `demo/greenlight-demo.mp4`: 56 s, 1920x1080, 30 fps, 7 MB. Built from the 14:44 screen take (hero run f0ecd474, 39.5 s warm) with ffmpeg and HTML overlays rendered frame by frame; sources in `demo/src/` (the take and assets are in the session scratchpad, not the repo).
- Audio: replay narration from the run's own mp3s, six extra lines in the same product voice, earshot sound effects. Integrated -13.8 LUFS, peak -2.5 dBFS. An earlier mix had broken audio timestamps (non-monotonic DTS from amix); fixed by mixing to WAV first.
- The take did not use voice input and did not scroll to the unticked box; the reveal shot is a fresh capture of the real settings page in the state the take saved.
- README updated with 51 finished / 42 verified / 8 products, warm start, voice, limits.
- Remaining: user's voice memo (optional), submission form rules, go-ahead for a public repo, submit by 16:00.

## 15:10 demo video, redesigned
- User reported two overlapping voices at the start: real fault. ffmpeg 9.0.2 `adelay`+`amix` with about 30 inputs dropped audio after 50.6 s and replayed it at 0 s (the closing line played over the opening). The mix is now summed sample by sample in Python (`demo/src/mix.py`) and checked with an on/off map of the WAV: first sound 0.25 s, closing line 51.4 to 54.3 s.
- Cards redesigned after "looks kinda slop": left-aligned to one margin, 51-dot matrix (42 filled) in place of the stat row, a two-bar race for 99 s versus 37 s, drifting filmstrip in place of three equal tiles, index numerals removed.
- `demo/greenlight-demo.mp4` is this version (56 s, -14.3 LUFS). User will record their own voiceover to replace the six synthetic narrator lines (`vo.json` in the scratchpad edit folder lists them with times).

## 15:17 script change
- User rewrote the script in their own words. On-screen text now follows it ("We'll get back to you." / "So I made Greenlight." / "Works anywhere. Nothing to install."). Two claims were corrected before recording: a scoped session of the user's auth is not built (script says "in your own account"; demo logins today), and 99 s to 37 s is one task before and after warm start, not an average.
- `demo/greenlight-demo.mp4` currently carries synthetic fallback narration for the ten lines. `demo/src/place_vo.py <file>` splits the user's recording at pauses and writes `vo.json` with the ten slot times (0.3, 5.2, 8.8, 16.6, 26.4, 31.5, 37.8, 44.6, 47.6, 51.4 s); then `python3 mix.py out.mp4`.

## 15:27 demo video with the user's voiceover
- `demo/greenlight-demo.mp4`: 63.5 s, the user's own voiceover (recorded in a noisy room; high-pass, noise reduction and loudness normalised), cut into ten lines at the pauses and placed at 0.3, 4.9, 8.7, 13.0, 25.85, 31.4, 37.5, 45.6, 52.8, 60.3 s. Closing cards retimed to the voice. Product voice kept only for the line at the frozen Save button (sped 1.12x to clear the next line).
- Checked by measuring where sound is present and by transcribing the final audio locally with whisper.cpp tiny.en: all ten lines present, in order, no overlaps.
- Known: the voiceover says "99 seconds as an average to 37"; the measured fact is one task before and after warm start. The on-screen card states it correctly.
- Remaining: form rules, go-ahead and name for a public repo, submit before 16:00.

## 15:40 Submitted

- Video v12 (63.5 s): "Works anywhere" card now shows three example questions (cancel subscription, pay bill, flight check-in). In `demo/greenlight-demo.mp4`.
- Pushed `main` to the public GitHub repo `greenlight`.
- Video hosted on Google Drive, anyone with the link can view (checked signed out, HTTP 200).
- H Showcase: submitted, page said "Thanks, Greenlight is in review", tagged London Hackathon. No project URL exists until an admin lists it.
- Encode "Checkpoint 2/2: Final submission": saved ("Success! Your submission has been saved."). Live product link left blank. Editable via "View / Edit Submission" until 16:00.
- Remaining: finalist pitch at 17:15 if selected. Server start command is in the README.
