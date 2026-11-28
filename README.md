<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/banner-dark.svg">
    <img alt="Greenlight: Ask how. Watch it happen. Give the green light." src=".github/assets/banner-light.svg" width="100%">
  </picture>
</p>

<p align="center">A support agent that does the task in your real product, stops one click before Save, and shows you a replay.</p>

Greenlight is the help bubble in the corner of a website. A customer asks how to do something, such as "I just moved, how do I change my address?" Greenlight does it in the customer's account in the real site and stops just before the final Save, then plays back what it did. If it looks right, the customer gives the green light and it makes the last click. If they prefer, they make that click themselves.

The company adds one line to its site. Customers install nothing:

```html
<script src="https://your-greenlight-host/widget.js" data-target="toolshop"></script>
```

Greenlight was built at H Company's Computer Use Agents Hackathon in London on 28 November 2026. It runs on the H Agents API with the `h/web-surfer-flash` agent, which uses the Holo computer-use model to see the screen and click.

| Measured | Result |
|---|---|
| Finished runs, and how many were verified on screen after approval | 51 finished, 42 verified |
| Products | 8: a Zendesk trial account, the Jellyfin streaming demo, the Practice Software Testing shop, ParaBank, nopCommerce admin demo, OrangeHRM demo, Snipe-IT demo, Trainline |
| Agent steps per task, first run versus remembered route | 12.0 versus 9.2 (average of paired runs) |
| Question to replay, streaming "stop autoplay" task | 99 s from a cold start; 37 s with a warm start; 39.5 s in the demo video take |
| Zendesk "create a macro" task | 18 steps and 131 s first run; 11 steps and 79 to 84 s on 3 of 4 remembered runs |
| Stale route after "simulate a UI change" | 1 run recovered by sight and rewrote its route |
| French question | French captions and French voice, product UI left in English |
| Longest pause on the final button | 6.5 minutes, then saved on approval |

Measured on 28 November 2026 against live products. Counts come from `GET /api/stats` on the running server and from `data/runs/*/ticket.json`. A run counts as verified when the agent clicked the final button and read a confirmation message on the page. The 6.5 minute pause is from the build log in `progress.md`.

Demo video: [`demo/greenlight-demo.mp4`](demo/greenlight-demo.mp4) (64 seconds).

## How it works

1. The customer asks a question in the chat. The server creates an H session with `POST /sessions`, agent `h/web-surfer-flash`, and a custom tool `request_approval` passed in `overrides["agent.tools"]`.
2. The agent works in the product's real web UI by looking at screenshots and clicking. It fills every field, then calls `request_approval` with a summary, the final button's label, and the button's position. The session enters the `awaiting_tool_results` state and waits.
3. While the agent works, the server polls `GET /sessions/{id}/events`. It downloads each `observation_event` screenshot and pairs it with the next `policy_event`, which holds the click coordinates and the element label.
4. Greenlight turns those steps into a replay: the screenshots, an animated cursor at the recorded coordinates, one caption per step from an LLM, and a voice track from ElevenLabs. The replay ends frozen on the unsaved final button. No video file is rendered.
5. The customer gives the green light. The server posts `approved` to `POST /sessions/{id}/tool_results`. The same session clicks the button, reads the confirmation on screen, and answers with JSON. If the customer declines, the server posts `denied` and cancels the session.
6. Warm start: when a page with the bubble loads, `POST /api/warm` starts a session that signs in and then calls a second custom tool, `ready`. The session waits there. The customer's question is delivered as that tool's result, so the browser boot and the sign-in are already done when the question arrives. If no warm session is alive, the run starts cold.
7. After a verified run, route memory stores the nearest proven entry page and the steps from there. The next run of the same task starts at that page through the `start_url` override, with the steps as a hint. If the page has changed, the agent finds the way by sight and the route is rewritten.

```text
question
  -> H session: h/web-surfer-flash + custom tool request_approval
  -> agent fills the form; events stream screenshots, clicks, labels
  -> agent calls request_approval; session is awaiting_tool_results
  -> replay ends frozen on the final button
  -> green light: tool_result "approved"
  -> agent clicks Save and reads the confirmation
  -> route memory stores the entry page and steps
```

Greenlight needs no API or integration with the product. To add a product, paste its URL in the support desk, which calls `POST /api/targets`. Snipe-IT was added this way and worked on its first run. Sign-in to the Zendesk trial account uses a saved H browser profile, passed as the `browser_profile_id` override.

When `ZENDESK_OAUTH_TOKEN` is set, `greenlight/zendesk.py` reads new Zendesk tickets every 10 seconds and runs each one. It posts the replay link back to the ticket, then the confirmation after the save.

The web app in `web/` has three surfaces. `widget.js` is the bubble: it adds a button and a panel to any page and loads the chat in it (`/?embed=1&target=<product>`). The same chat as a full page is at `/`, with a product menu. The support desk is at `/?desk=1` and shows products, tickets, run numbers, and a "Simulate a UI change" button that makes stored routes stale.

In Chrome the customer can also speak. The mic button sends a spoken question, and while the approval card is showing, saying "green light" approves it. The card shows the words it heard. When the customer presses play in the bubble, the replay expands to cover the page and shrinks back after the decision.

`/stream.html` is the demo host page used in the video. It frames the public Jellyfin streaming demo with the script tag added. Sign in there as `demo` with no password, ask the bubble how to stop the next episode from playing automatically, and press "Show me on the page" after the save: the real playback settings page shows the box unticked.

`/shop.html` is a second demo host page. It shows a real third-party shop, the [Practice Software Testing](https://practicesoftwaretesting.com) tool shop demo, with the script tag added. Sign in to the shop there with the demo shopper login from its documentation, open the profile page, ask the bubble to change the address, and press "Show me on the page" after the save: the shop's own page shows the new address.

The full API contract is in [docs/CONTRACT.md](docs/CONTRACT.md).

## Quickstart

You need Python 3.13, [uv](https://docs.astral.sh/uv/), Node.js, and an H Agents API key.

```sh
uv sync
cp .env.example .env
```

Fill `HAI_API_KEY` and `LLM_API_KEY` in `.env`. Then build the web app and start the server:

```sh
cd web && npm install && npm run build && cd ..
uv run python -m greenlight.server
```

Open http://localhost:8787/shop.html, click the green bubble, and pick a suggested question. The full-page chat with every product is at http://localhost:8787. A run takes one to two minutes before the replay appears.

Run one ticket from the terminal, without the web app:

```sh
uv run python scripts/run_ticket.py "How do I add a new manufacturer called Northwind Audio?" --auto-approve
```

The script runs against the default product: Zendesk when `ZENDESK_SUBDOMAIN` is set, otherwise the nopCommerce demo. It prints each step, the approval, and the result.

Run the tests:

```sh
uv run pytest
```

## Configuration

The server reads these variables from `.env`.

| Name | Required | Meaning |
|---|---|---|
| `HAI_API_KEY` | Yes | H Agents API key. |
| `HAI_API_BASE` | No | H Agents API base URL. Default `https://agp.eu.hcompany.ai/api/v2`. |
| `LLM_API_KEY` | No | Key for the OpenAI-compatible LLM that writes captions and names route intents. Without it, captions use fixed templates. |
| `LLM_BASE` | No | LLM base URL. Default `https://api.groq.com/openai/v1`. |
| `LLM_MODEL` | No | LLM model. Default `openai/gpt-oss-120b`. |
| `ELEVENLABS_API_KEY` | No | ElevenLabs key for the voice track. Without it, the replay has no audio. |
| `ZENDESK_SUBDOMAIN` | No | Adds Zendesk as a product and makes it the default. |
| `HAI_BROWSER_PROFILE_ID` | No | H browser profile that is already signed in to Zendesk. |
| `ZENDESK_OAUTH_TOKEN` | No | Turns on Zendesk ticket sync. Needs `ZENDESK_SUBDOMAIN`. |
| `ZENDESK_WATCH` | No | Set to `0` to turn off ticket sync while the token is set. |
| `PUBLIC_URL` | No | Base URL in replay links posted to Zendesk. Default `http://localhost:8787`. |
| `STATS_SINCE` | No | ISO timestamp. `/api/stats` counts only tickets created after it. |

## Limits

- A cold run takes one to two minutes. Each agent step takes 4 to 7 seconds. A warm start removes the browser boot and the sign-in, which brought the streaming task to about 40 seconds.
- The agent sometimes presses Enter in a form field, which can save the form before the customer agrees. It did this in 2 of about 10 form runs before the rule was moved to the top of its instructions. Greenlight detects it from the event stream, cancels the session, and tells the customer to check the page. It cannot undo the save.
- Speech uses Chrome's built-in recognition, which sends the audio to Google. It listens only while the mic button is lit or the approval card is showing.
- Greenlight handles tasks that end in one final save, create, or submit button.
- To sign in, the agent needs a saved H browser profile, or demo credentials in the product's settings or on its login page. Handing the agent the signed-in customer's own session from the host site is not built.
- The public demo sites reset, so records made there disappear.
- The H API allows 3 concurrent sessions by default.
