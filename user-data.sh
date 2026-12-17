#!/bin/bash
# ShopEasy: EC2 user data script (Amazon Linux 2023).
# Paste this into the launch template's "User data" box.
# It runs once, when each new server starts, and sets up the shop app.
set -euxo pipefail

# ======== EDIT THESE 4 LINES ========
REPO_URL="https://github.com/YOUR-GITHUB-USERNAME/shopeasy.git"
DB_HOST="YOUR-DB-ENDPOINT.ap-south-1.rds.amazonaws.com"
DB_SECRET_ID="YOUR-SECRET-NAME-OR-ARN"      # the secret RDS created in Secrets Manager
IMAGE_BASE_URL=""                             # later: https://YOUR-CLOUDFRONT-DOMAIN/images
# ====================================
REGION="ap-south-1"
DB_NAME="shopeasy"

# 1. Install tools (internet access comes through the NAT gateway)
dnf install -y python3-pip git

# 2. Get the app code from GitHub
useradd --system --create-home shopeasy || true
rm -rf /opt/shopeasy-src /opt/shopeasy
git clone --depth 1 "$REPO_URL" /opt/shopeasy-src
mkdir -p /opt/shopeasy
cp /opt/shopeasy-src/app.py /opt/shopeasy-src/requirements.txt /opt/shopeasy/
python3 -m venv /opt/shopeasy/venv
/opt/shopeasy/venv/bin/pip install -r /opt/shopeasy/requirements.txt

# 3. Read the database username and password from Secrets Manager
#    (the server's IAM role must allow secretsmanager:GetSecretValue on this secret)
SECRET=$(aws secretsmanager get-secret-value --region "$REGION" --secret-id "$DB_SECRET_ID" \
         --query SecretString --output text)
DB_USER=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["username"])' "$SECRET")
DB_PASSWORD=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["password"])' "$SECRET")

# 4. Save settings in a file only root can read
cat > /etc/shopeasy.env <<EOF
DB_HOST=$DB_HOST
DB_NAME=$DB_NAME
DB_USER=$DB_USER
DB_PASSWORD=$DB_PASSWORD
IMAGE_BASE_URL=$IMAGE_BASE_URL
EOF
chmod 600 /etc/shopeasy.env

# 5. Run the app as a service on port 8080 (restarts by itself if it crashes)
cat > /etc/systemd/system/shopeasy.service <<'EOF'
[Unit]
Description=ShopEasy sample shop
After=network-online.target

[Service]
User=shopeasy
WorkingDirectory=/opt/shopeasy
EnvironmentFile=/etc/shopeasy.env
ExecStart=/opt/shopeasy/venv/bin/gunicorn --workers 2 --bind 0.0.0.0:8080 app:app
Restart=always

[Install]
WantedBy=multi-user.target
EOF

chown -R shopeasy:shopeasy /opt/shopeasy
systemctl daemon-reload
systemctl enable --now shopeasy
