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
  echo 'Enable [boot] systemd=true in /etc/wsl.conf, restart this distribution from Windows, then run this script again.' >&2
  exit 1
fi
sudo loginctl enable-linger "$(id -un)"
sudo systemctl start "user@$(id -u).service"
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
systemctl --user show --property=Version
bwrap --unshare-all --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev /usr/bin/true
echo 'Ubuntu is prepared. Select WSL2 and this user in the Windows workbench.'
