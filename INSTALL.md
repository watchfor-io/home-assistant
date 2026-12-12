# Installing WatchFor for Home Assistant

Requires **Home Assistant 2026.12 or newer** (OS or Container). Nothing else to
install: the integration has no Python dependencies and ships its own dashboard
card.

There are two ways to install it. The Marketplace is easier and tells you about
new versions; the zip works without a GitHub connection.

---

## Option 1: Marketplace (recommended)

[![Open your Home Assistant instance and add this repository to the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=watchfor-io&repository=home-assistant&category=integration)

1. Select the button above, or go to **Settings › Marketplace › Add from
   link**, enter `watchfor-io/home-assistant` (or
   `https://github.com/watchfor-io/home-assistant`) and select **Add**. The type
   is *Integration*.
2. Adding a repository from a link needs a GitHub connection. If Home Assistant
   asks, select **Connect GitHub**, enter the code it shows on GitHub and
   approve. The connection can't see private repositories or change anything
   on GitHub. Then add the repository again.
3. The first time you use the Marketplace, Home Assistant explains that
   community items are not reviewed by the Home Assistant project. Read it and
   continue.
4. Open **WatchFor** and select **Install**. It installs the latest stable
   release into `custom_components/watchfor/`. No restart is needed for a
   first install.
5. Optional: import the blueprints with the buttons in the
   [README](README.md#blueprints) (the Marketplace installs only the
   integration).

New versions appear under **Settings › Updates**, with their release notes.

## Option 2: by hand (zip)

Download **`watchfor.zip`** from the
[latest release](https://github.com/watchfor-io/home-assistant/releases/latest).
It contains two folders:

- `custom_components/watchfor/`: the integration
- `blueprints/automation/watchfor/`: three ready-made automations (phone
  notification, flashing lights, speaker announcement)

Both go into Home Assistant's configuration folder (`config`). Copying both
folders adds files to what is already there. Nothing is replaced except an
older WatchFor version. The release page lists the file's SHA-256 if you want
to check the download.

### Home Assistant OS (the usual Raspberry Pi / VM / Green / Yellow setup)

#### Samba share app (drag and drop from your computer)

1. **Settings › Apps › App store** → install **Samba share** → in its
   *Configuration* set a username and password → **Start**.
2. On your computer, open the share:
   - Windows: `\\homeassistant.local\config` (if that name doesn't resolve,
     use the IP address: `\\192.168.x.x\config`)
   - macOS (Finder › Go › Connect to Server): `smb://homeassistant.local/config`
3. Unzip `watchfor.zip` on your computer and copy **both** folders
   (`custom_components` and `blueprints`) into `config`. If asked, choose to
   merge the folders. You should end up with
   `config/custom_components/watchfor/manifest.json` and
   `config/blueprints/automation/watchfor/notify_phone.yaml`.

#### Terminal & SSH app

```bash
cd /homeassistant 2>/dev/null || cd /config   # the configuration folder
wget -O /tmp/watchfor.zip https://github.com/watchfor-io/home-assistant/releases/latest/download/watchfor.zip
unzip -o /tmp/watchfor.zip -d .
ls custom_components/watchfor/manifest.json blueprints/automation/watchfor/
```

### Home Assistant Container (Docker / Podman)

Unzip into the folder you mount as `/config`:

```bash
curl -fLO https://github.com/watchfor-io/home-assistant/releases/latest/download/watchfor.zip
unzip -o watchfor.zip -d /path/to/your/ha/config
ls /path/to/your/ha/config/custom_components/watchfor/manifest.json
```

Then **restart Home Assistant**: *Settings › System › ⏻ (top right) › Restart
Home Assistant* → **Restart**.

---

## Then, for every install type

1. **Settings › Devices & services › + Add integration** → search **WatchFor** →
   choose it.
2. Choose one of the two ways to connect:
   - **Sign in with WatchFor (or create a free account)** (recommended). A
     WatchFor window opens; sign in or sign up and approve access.
     - WatchFor's consent screen says **"Not verified by WatchFor"**. That is
       expected for an integration that isn't part of Home Assistant itself.
     - The first time, my.home-assistant.io may ask for your Home Assistant
       address (for example `http://homeassistant.local:8123`) so it can send
       you back.
     - If the window doesn't come back, use an API key instead.
   - **Use an API key**: in WatchFor go to *Settings › API keys › New API key*,
     set the scope to **Read + write** (the default is Read-only) and the
     expiry to **Never**. Paste the key. Another WatchFor server can be set
     under *Advanced settings* in the same form.
3. On **What should WatchFor watch?** keep everything ticked and press
   **Submit**.
   - Home Assistant then shows "Name and assign" for the new WatchFor device.
     You can press **Skip and finish**. Your WatchFor monitors appear as
     devices about two minutes later.
   - **Expect alerts right away if something is already wrong.** WatchFor
     alerts at once if any of these is true at setup:
     - a battery is below 20 %
     - an update has waited more than 14 days
     - a repair is open
     - a device has been offline for a long time

     This is not a bug. Untick that watch in the same form, or later go to
     *Configure › Advanced settings* and add devices you don't care about to
     **Ignore these devices**.
4. **WatchFor** now appears in the sidebar: a dashboard that builds itself.
   (Off under *Configure › Monitors shown in Home Assistant*. If you already
   made a WatchFor dashboard yourself, no second one is added.)
5. Optional: *Settings › Automations & scenes › Blueprints*. Pick a WatchFor
   blueprint, for example **WatchFor incidents on my phone (with
   Acknowledge)**, choose your phone and save.

### Asking an AI assistant

Questions like "What's down?" or "Is my website up?" need an **AI
conversation agent** that is allowed to control Home Assistant, such as
OpenAI, Google Gemini, Anthropic or Ollama. Home Assistant's built-in Assist
without AI doesn't understand them. *Configure › Connect AI assistants* shows
whether one is set up.

### Language

Two kinds of text follow Home Assistant's **system** language (*Settings ›
System › Home information › Language*), not your profile language:

- texts WatchFor builds at runtime, such as alert reasons, rule previews and
  the "Found in this home" summary
- the names of the monitors created in WatchFor

Set the system language before connecting if you want them in your language.
Everything else follows your profile language.

The reasons sent to WatchFor are written in the system language too. WatchFor
speaks English, German, Dutch, French, Polish, Spanish, Portuguese (Portugal
and Brazil) and Lithuanian; any other system language gets English.

---

## Updating

- **Marketplace**: *Settings › Updates* → WatchFor → **Install**. Restart when
  Home Assistant asks.
- **Zip**: replace the `custom_components/watchfor` folder (and
  `blueprints/automation/watchfor`) with the new ones and restart.

Your settings stay either way.

## Removing

*Settings › Devices & services › WatchFor › ⋮ › Delete*. The monitors the
integration created in WatchFor are deleted too (you can change this under
*Configure › Advanced settings*). If you installed from the Marketplace, Home
Assistant offers to uninstall it there as well; if you installed the zip,
delete `custom_components/watchfor` and restart. The sidebar dashboard the
integration added goes with it. If you made a **WatchFor dashboard** yourself,
delete it as well (*Settings › Dashboards*); otherwise Home Assistant shows
"Timeout waiting for strategy element" on it.

## Troubleshooting

- **"This flow is already being configured"**: a setup window was closed
  halfway. Restart Home Assistant and add the integration again.
- **Diagnostics**: *Settings › Devices & services › WatchFor › ⋮ › Download
  diagnostics*. Keys and ping addresses are removed from the file.
- **Problems or questions**: open an issue at
  <https://github.com/watchfor-io/home-assistant/issues> (leave API keys and
  ping URLs out).
