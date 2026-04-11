# Jetson Setup Notes

Notes on post-flash configuration for the NVIDIA Jetson.

---

## Chromium via Playwright (default browser for VSCode GitHub login)

Jetson ships without a standard desktop browser. Playwright provides a Chromium build that works on aarch64.

### Install

```bash
pip install playwright
playwright install chromium
```

The Chromium binary lands at:
```
~/.cache/ms-playwright/chromium-*/chrome-linux/chrome
```

### Set as system default browser

Create a `.desktop` entry pointing at the Playwright Chromium binary:

```bash
CHROMIUM_BIN=$(find ~/.cache/ms-playwright -name "chrome" -type f | head -1)

cat > ~/.local/share/applications/playwright-chromium.desktop << EOF
[Desktop Entry]
Name=Chromium (Playwright)
Exec=$CHROMIUM_BIN %U  --enable-gpu
Type=Application
MimeType=x-scheme-handler/http;x-scheme-handler/https;
EOF

xdg-mime default playwright-chromium.desktop x-scheme-handler/http
xdg-mime default playwright-chromium.desktop x-scheme-handler/https
update-desktop-database ~/.local/share/applications/
```

### VSCode GitHub login

VSCode uses `xdg-open` to launch the OAuth callback URL. With Playwright Chromium set as the default, the GitHub sign-in flow opens correctly in Chromium.

Verify with:
```bash
xdg-open https://github.com
```

---

## Bluetooth fix — Ubuntu Jammy repo + module reinstall

The default Jetson image may ship with a broken or missing Bluetooth driver. The fix is to add the **Ubuntu 22.04 Jammy** repository so `apt` can pull a newer `bluez` / firmware package, then reinstall the module.

### Steps

```bash
# 1. Add the Ubuntu Jammy repo (provides newer bluez and firmware)
sudo add-apt-repository "deb http://ports.ubuntu.com/ubuntu-ports jammy-updates main"
sudo apt update

apt-cache policy pulseaudio-module-bluetooth

#Expected candidate version should match PulseAudio (example):

#1:15.99.1+dfsg1-1ubuntu2.2

# 2. Reinstall the Bluetooth stack and firmware from Jammy
sudo apt install pulseaudio-module-bluetooth

pulseaudio -k
sudo systemctl restart bluetooth


```

---

## After reflash checklist

- [ ] Run Playwright Chromium install and `.desktop` setup above
- [ ] Run Bluetooth fix steps above
- [ ] Re-clone this repo and follow `README.md`
