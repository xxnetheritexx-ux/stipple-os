#!/bin/bash
# Copy the project's files over the bench's Bazzite, the way the image build does.
docker exec bench bash -c 'cp -rT /src/system_files / && /src/overrides/apply.sh; rm -rf /home/tester/.cache/{plasma*,ksvg*,icon-cache.kcache,qmlcache,plasmashell}; fc-cache /usr/share/fonts/stipple'
