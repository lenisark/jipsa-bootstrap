#!/bin/bash
# 집사 서버 1회 설치 (GCP Ubuntu 24.04, e2-micro). 사용: bash gcp-setup.sh <공유드라이브ID>
# 전제: VM 서비스 계정이 공유 드라이브 콘텐츠 관리자 + --scopes=.../auth/drive, ~/.claude 에 데몬·상태·secrets 복사 완료.
# 데몬은 켜지 않는다 — PC 데몬 끈 뒤 sudo systemctl enable --now slack-jipsa.
set -euo pipefail
TEAM_DRIVE=${1:?공유 드라이브 ID 를 인자로}
U=$(whoami); H=$HOME; J=$H/.claude/scripts/slack-jipsa

sudo timedatectl set-timezone Asia/Seoul
if [ ! -f /swapfile ]; then        # 1GB 메모리 보조
  sudo fallocate -l 1G /swapfile && sudo chmod 600 /swapfile
  sudo mkswap /swapfile >/dev/null && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -yqq python3-venv fuse3 >/dev/null

# rclone 공식 .deb (Ubuntu 기본 패키지는 drive env_auth 미지원 구버전)
if ! command -v rclone >/dev/null; then
  curl -fsSLo /tmp/rclone.deb https://downloads.rclone.org/rclone-current-linux-amd64.deb
  sudo dpkg -i /tmp/rclone.deb >/dev/null && rm /tmp/rclone.deb
fi
mkdir -p $H/.config/rclone $H/gdrive
cat > $H/.config/rclone/rclone.conf <<EOF
[gdrive]
type = drive
scope = drive
env_auth = true
team_drive = $TEAM_DRIVE
EOF

python3 -m venv $J/venv
$J/venv/bin/pip install -q --upgrade pip
$J/venv/bin/pip install -q slack_sdk holidays openpyxl anthropic
chmod 700 $H/.claude/secrets && chmod 600 $H/.claude/secrets/slack-jipsa.env

sudo tee /etc/systemd/system/rclone-gdrive.service >/dev/null <<EOF
[Unit]
Description=rclone mount - 인사총무팀_일반 공유 드라이브
After=network-online.target
Wants=network-online.target

[Service]
Type=notify
User=$U
ExecStart=/usr/bin/rclone mount gdrive: $H/gdrive --vfs-cache-mode writes --dir-cache-time 1m --poll-interval 30s
ExecStop=/bin/fusermount3 -uz $H/gdrive
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo tee /etc/systemd/system/slack-jipsa.service >/dev/null <<EOF
[Unit]
Description=Slack 집사 daemon
After=rclone-gdrive.service network-online.target
Wants=network-online.target
Requires=rclone-gdrive.service

[Service]
User=$U
WorkingDirectory=$J
Environment=PYTHONIOENCODING=utf-8 LANG=C.UTF-8 PYTHONUNBUFFERED=1
ExecStart=$J/venv/bin/python daemon.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now rclone-gdrive
echo "== 설치 끝: $(rclone version | head -1), $($J/venv/bin/python -V)"
