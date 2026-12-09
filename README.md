# Plant watering system

An ESP32 waters up to 8 potted plants on a rack, one pump per plant. A roller-lever
switch under each pot tells it whether the pot is there. It waters once a week on a
schedule you choose. A small web app on the home server shows the rack, lets you
change settings and water on demand, keeps the history, and posts a Discord message
after every watering.

```
pot switches + pump relays
        |
     ESP32 (ESPHome)          schedule, safety rules; works without the server
        |  encrypted ESPHome API, local network
     plants app (Docker)      status page, controls, history (SQLite), Discord
        |
     cloudflared --> Cloudflare Access login --> https://plants.debasmitroy.com
```

## Repository layout

| Path | What it is |
|---|---|
| `firmware/plant-waterer.yaml` | ESPHome config: settings at the top, list of plants and pins, schedule, buttons |
| `firmware/plant.yaml` | Everything for one plant; included once per plant |
| `firmware/secrets.yaml.example` | Template for `secrets.yaml` (WiFi, API key, passwords; not committed) |
| `server/` | Web app (Python, FastAPI); `src/plants/` code, `tests/` tests, `Dockerfile` |
| `deploy/` | `compose.yaml`, `.env.example`, `deploy.sh` for the home server |
| `Makefile` | Everyday commands (`make help`) |

## How it behaves

- **Schedule:** on the chosen day and time (default Sunday 08:00) it waters every plant that
  is *in the schedule* and *has its pot on the rack*, one at a time, for that plant's duration.
  If the ESP is off or has no internet time at that minute, the run is skipped; the page
  shows "no run recorded" and you can press **Run sequence now**.
- **Nothing runs on power-up.** A power cut mid-run just stops it; nothing resumes.
- **Water now:** any plant with its pot present, for any duration up to 60 s.
- **One pump at a time.** Requests are refused while something is watering.
- **Lifting a pot** stops its pump. **Stop all** stops everything.
- **Hard limit:** every pump turns off after 65 s no matter what.
- **"Last watered"** means the pump ran; there is no flow or moisture sensor.

## Wiring

Pumps are on the existing relay board. Each pot switch: **COM to GND, NO to the GPIO**
(NC unused). No resistors: the ESP32's internal pull-ups are used.

| Plant | Pump relay | Pot switch |
|---|---|---|
| 1 | GPIO16 | GPIO4 |
| 2 | GPIO17 | GPIO13 |
| 3 | GPIO18 | GPIO26 |
| 4 | GPIO19 | GPIO27 |
| 5 | GPIO21 | GPIO32 |
| 6 | GPIO22 | GPIO33 |
| 7 | GPIO23 | GPIO5 |
| 8 | GPIO25 | GPIO15 |

Do not use GPIO0, GPIO2 or GPIO12 for switches: they decide how the ESP32 boots.
GPIO5 and GPIO15 are boot pins too, but a switch to GND is harmless on them (ESPHome
prints a warning about it; that is expected).

## Changing things

| To change | Where |
|---|---|
| Plant names, pins | `packages:` in `firmware/plant-waterer.yaml`, then `make ota` |
| Default/max duration, safety limit, timezone | `substitutions:` in `firmware/plant-waterer.yaml` |
| Schedule day and time, per-plant on/off, per-plant duration | The web page (stored on the ESP) |
| ESP address, Discord, Cloudflare settings | `~/services/plants/.env` on the server, then `make deploy` |

**Adding a plant:** add a `plantN` line under `packages:` and a
`script.execute: pN_step` / `script.wait: pN_step` pair in `run_sequence`.
The web app picks it up automatically.

The web app finds entities by name (`Plant 3 pot`, `Schedule day`, ...). Keep those
names if you edit the firmware.

## First-time setup

Tools on the Mac: [ESPHome](https://esphome.io) (`pip install esphome`) and
[uv](https://docs.astral.sh/uv/) (`brew install uv`).

### 1. Firmware

```sh
cp firmware/secrets.yaml.example firmware/secrets.yaml   # fill in; generate api_key as shown
make config
make flash          # over USB, or `make ota ESP=<ip>` if already on WiFi
make logs ESP=<ip>
```

Give the ESP a fixed IP with a DHCP reservation in the router.

### 2. Server app

On the server, once: create `~/services/plants/.env` from `deploy/.env.example`.
`ESP_API_KEY` is the `api_key` from `firmware/secrets.yaml`.

The tunnel network is owned by the media stack, so the app can start independently of
it being redeployed. In `~/services/media/compose.yaml` add it to `cloudflared`:

```yaml
  cloudflared:
    networks:
      media:
        ipv4_address: 172.30.0.10
      plants_tunnel: {}

networks:
  media: ...
  plants_tunnel:
    name: plants_tunnel
```

then `docker compose up -d cloudflared` in `~/services/media`. After that, from the Mac:

```sh
make deploy
```

### 3. Public address and login (Cloudflare dashboard)

1. **Zero Trust > Networks > Tunnels >** your tunnel **> Public hostnames > Add:**
   `plants.debasmitroy.com`, service `http://plants:8080`.
2. **Zero Trust > Settings > Authentication > Login methods:** add **Google**
   (needs an OAuth client from Google Cloud Console; Cloudflare's page walks through it)
   and keep **One-time PIN** as a backup.
3. **Zero Trust > Access > Applications > Add > Self-hosted:** domain
   `plants.debasmitroy.com`, policy *Allow* where *Emails* is your address, session 1 week.
4. Copy the application's **AUD tag** and your **team domain** into `.env`
   (`CF_ACCESS_AUD`, `CF_ACCESS_TEAM_DOMAIN`), then `make deploy`.

The app checks the Access token on every request, so it refuses anything that did not
come through the login.

### 4. Discord

Uses the drive-sync bot. Create a `#plants` channel, give the bot *View Channel* and
*Send Messages* there, then put the bot token and the channel ID in `.env`.

## Development

```sh
make check          # firmware config + lint + tests, no hardware needed
make dev            # app on http://localhost:8080; needs server/.env with AUTH_DISABLED=true
```

Tests use a fake ESP. The run tracking (`tracker.py`), schedule maths (`schedule.py`) and
message format (`notify.py`) are plain functions with their own tests.
