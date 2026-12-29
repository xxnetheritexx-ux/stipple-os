#!/bin/bash
# Real sound server with pretend speakers and a pretend microphone (runs inside the test session). Test bench only.
export PIPEWIRE_LOG=/dev/null
setsid nohup pipewire >/tmp/pw.log 2>&1 & sleep 0.7
setsid nohup wireplumber >/tmp/wp.log 2>&1 & setsid nohup pipewire-pulse >/tmp/pwp.log 2>&1 &
for _ in $(seq 40); do pactl info >/dev/null 2>&1 && break; sleep 0.2; done
pactl load-module module-null-sink sink_name=desk sink_properties='device.description="Desk\ Speakers"' >/dev/null
pactl load-module module-null-sink sink_name=head sink_properties='device.description="Headphones"' >/dev/null
pactl load-module module-null-sink media.class=Audio/Source/Virtual sink_name=mic channel_map=mono sink_properties='device.description="Desk\ Microphone"' >/dev/null
pactl set-default-sink desk; pactl set-default-source mic; pactl set-sink-volume desk 64%
[[ -f /tmp/hum.wav ]] || python3 -I -c 'import wave, struct, math; w = wave.open("/tmp/hum.wav", "wb"); w.setparams((1, 2, 8000, 0, "NONE", "")); w.writeframes(b"".join(struct.pack("<h", int(800 * math.sin(i / 9))) for i in range(8000 * 600))); w.close()'
setsid nohup paplay --client-name="Music Box" --stream-name="A quiet hum" /tmp/hum.wav >/tmp/hum.log 2>&1 &
pactl list short sinks | cut -f2 | tr '\n' ' '
