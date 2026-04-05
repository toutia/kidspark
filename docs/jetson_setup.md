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
Exec=$CHROMIUM_BIN %U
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
sudo add-apt-repository "deb http://ports.ubuntu.com/ubuntu-ports jammy main universe"
sudo apt update

# 2. Reinstall the Bluetooth stack and firmware from Jammy
sudo apt install --reinstall bluez bluetooth rfkill
sudo apt install linux-firmware          # contains BCM* firmware files

# 3. Reload the module
sudo modprobe btusb
sudo systemctl restart bluetooth

# 4. Verify
bluetoothctl show
rfkill list
```

If the device still appears hard-blocked:
```bash
sudo rfkill unblock bluetooth
```

---

## After reflash checklist

- [ ] Run Playwright Chromium install and `.desktop` setup above
- [ ] Run Bluetooth fix steps above
- [ ] Re-clone this repo and follow `README.md`
