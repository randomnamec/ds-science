#!/bin/sh
# Read-only preflight. Works before Python or R is installed. Output is TSV.
set -u
emit() { printf '%s\t%s\n' "$1" "$2"; }
. /etc/os-release
emit os "${ID:-unknown}:${VERSION_ID:-unknown}"
emit kernel "$(uname -r)"
emit user "$(id -un)"
emit uid "$(id -u)"
emit users "$(awk -F: '$3 >= 1000 && $3 < 65534 && $7 !~ /(nologin|false)$/ {print $1}' /etc/passwd | paste -sd, -)"
missing=''
for package in python3 python3-packaging python3-numpy python3-scipy python3-matplotlib python3-sklearn bubblewrap dbus-user-session systemd-sysv r-base r-cran-jsonlite r-cran-ggplot2 r-cran-shiny r-cran-httpuv r-cran-curl; do
  if ! dpkg-query -W -f='${Status}' "$package" 2>/dev/null | /bin/grep -qx 'install ok installed'; then
    missing="${missing}${missing:+,}$package"
  fi
done
emit packages "$missing"
if /usr/bin/python3 -I -c 'import packaging,numpy,scipy,matplotlib,sklearn' >/dev/null 2>&1; then emit python ok; else emit python missing; fi
if /usr/bin/Rscript --vanilla -e 'stopifnot(all(vapply(c("jsonlite","ggplot2","shiny","httpuv","curl"),requireNamespace,logical(1),quietly=TRUE)))' >/dev/null 2>&1; then emit r ok; else emit r missing; fi
emit init "$(ps -p 1 -o comm= | tr -d ' ')"
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
if systemctl --user show --property=Version >/dev/null 2>&1; then emit services ok; else emit services missing; fi
if [ -f "/var/lib/systemd/linger/$(id -un)" ]; then emit linger ok; else emit linger missing; fi
controllers=$(cat "/sys/fs/cgroup/user.slice/user-$(id -u).slice/user@$(id -u).service/cgroup.controllers" 2>/dev/null || true)
case " $controllers " in *' cpu '*) cpu=ok;; *) cpu=missing;; esac
case " $controllers " in *' memory '*) memory=ok;; *) memory=missing;; esac
emit cpu "$cpu"
emit memory "$memory"
if bwrap --unshare-all --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev /usr/bin/true >/dev/null 2>&1; then emit isolation ok; else emit isolation missing; fi
