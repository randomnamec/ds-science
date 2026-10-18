#!/usr/bin/env bash
# Run inside Ubuntu as the ordinary account that will own scientific jobs.
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then
  echo 'Run this script as your ordinary Ubuntu user, not root.' >&2
  exit 1
fi
. /etc/os-release
if [ "$ID" != ubuntu ] || [ "$VERSION_ID" != 24.04 ]; then
  echo 'This setup supports Ubuntu 24.04 LTS.' >&2
  exit 1
fi
sudo apt-get update
sudo apt-get install --no-install-recommends -y python3 python3-packaging python3-numpy python3-scipy python3-matplotlib python3-sklearn bubblewrap dbus-user-session systemd-sysv r-base r-cran-jsonlite r-cran-ggplot2 r-cran-shiny r-cran-httpuv r-cran-curl
if [ "$(ps -p 1 -o comm=)" != systemd ]; then
  # Preserve other sections, comments and mount/network settings. Back up once.
  sudo /usr/bin/python3 -I - <<'PY'
from pathlib import Path
import re
p = Path('/etc/wsl.conf')
text = p.read_text() if p.exists() else ''
if p.exists() and not p.with_suffix('.conf.science-backup').exists():
    p.with_suffix('.conf.science-backup').write_text(text)
section = re.search(r'(?ms)^\[boot\][ \t]*\n(.*?)(?=^\[|\Z)', text)
if section:
    body = section.group(1)
    body = re.sub(r'(?m)^[ \t]*systemd[ \t]*=.*$', 'systemd=true', body) if re.search(r'(?m)^[ \t]*systemd[ \t]*=', body) else body.rstrip() + '\nsystemd=true\n'
    text = text[:section.start(1)] + body + text[section.end(1):]
else:
    text = text.rstrip() + '\n[boot]\nsystemd=true\n'
p.write_text(text)
PY
  echo 'systemd is configured. Close Ubuntu tasks, terminate only this distribution from Windows, then reopen the guide.' >&2
  exit 10
fi
sudo loginctl enable-linger "$(id -un)"
sudo systemctl start "user@$(id -u).service"
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
systemctl --user show --property=Version
bwrap --unshare-all --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev /usr/bin/true
echo 'Ubuntu is prepared. Select WSL2 and this user in the Windows workbench.'
