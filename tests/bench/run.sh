#!/bin/bash
# Run a command inside the bench session as the test user: run.sh CMD...
set -a; . /tmp/session.env; set +a
exec setpriv --reuid=1000 --regid=1000 --init-groups env HOME=/home/tester USER=tester "$@"
