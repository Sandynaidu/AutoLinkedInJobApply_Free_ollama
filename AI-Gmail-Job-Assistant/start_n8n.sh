#!/bin/bash
# Starts the n8n that sends the job emails (Docker container "n8n-job-assistant", http://localhost:5678).
#   ./start_n8n.sh            start n8n (and Docker Desktop if needed), wait until it answers
#   ./start_n8n.sh --import   also load the email workflows from workflows/ and switch them on
#                             (their placeholders __MY_EMAIL__, __MY_PHONE__, __N8N_TOKEN__, __GMAIL_CREDENTIAL_ID__
#                              are filled from n8n-job-assistant/.env, which git ignores)
#   ./start_n8n.sh --stop     stop n8n
HERE="$(cd "$(dirname "$0")" && pwd)"
NAME=n8n-job-assistant

if [ "$1" = "--stop" ]; then docker stop $NAME; exit $?; fi

if ! docker info >/dev/null 2>&1; then
  echo "Starting Docker Desktop..."; open -a Docker
  for i in $(seq 1 60); do docker info >/dev/null 2>&1 && break; sleep 3; done
  docker info >/dev/null 2>&1 || { echo "Docker did not start."; exit 1; }
fi

if docker container inspect $NAME >/dev/null 2>&1; then
  docker start $NAME >/dev/null
else
  echo "Creating the n8n container (first run)..."
  docker run -d --name $NAME --restart unless-stopped -p 5678:5678 \
    --env-file "$HERE/n8n-job-assistant/.env" -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n >/dev/null || exit 1
fi

for i in $(seq 1 60); do curl -s -o /dev/null http://localhost:5678/healthz && break; sleep 2; done
curl -s -o /dev/null http://localhost:5678/healthz || { echo "n8n did not come up."; exit 1; }
echo "n8n is running: http://localhost:5678"

if [ "$1" = "--import" ]; then
  # id|file of the flows the job search uses
  for flow in "linkedinPosts04|04-linkedin-hiring-posts-email.json" "jobApplyIndiv06|06-send-application-to-individual.json" "careerHoundLink07|07-careerhound-login-link.json"; do
    id="${flow%%|*}"; file="${flow#*|}"
    # the flows in git hold placeholders (__MY_EMAIL__ ...); fill in your values from n8n-job-assistant/.env
    rendered="$(mktemp)"
    python3 - "$HERE/workflows/$file" "$HERE/n8n-job-assistant/.env" "$rendered" <<'PY' || { rm -f "$rendered"; continue; }
import re, sys
src, env, out = sys.argv[1:4]
values = {}
for line in open(env):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1); values[k.strip()] = v.strip().strip('"').strip("'")
text = open(src).read()
names = set(re.findall(r"__([A-Z0-9_]+?)__", text))
missing = sorted(n for n in names if not values.get(n))
if missing:
    sys.exit(f"Not loading {src.rsplit('/', 1)[-1]}: add {', '.join(missing)} to n8n-job-assistant/.env")
for n in names: text = text.replace(f"__{n}__", values[n])
open(out, "w").write(text)
PY
    docker cp "$rendered" $NAME:/tmp/$file && rm -f "$rendered" && docker exec $NAME n8n import:workflow --input=/tmp/$file >/dev/null 2>&1 \
      && docker exec $NAME n8n publish:workflow --id=$id >/dev/null 2>&1 && echo "Loaded and switched on: $file"
  done
  echo "Restarting n8n so the flows are live..."; docker restart $NAME >/dev/null
  for i in $(seq 1 60); do curl -s -o /dev/null http://localhost:5678/healthz && break; sleep 2; done
fi
