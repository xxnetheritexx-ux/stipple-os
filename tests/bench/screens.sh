#!/bin/bash
# Pictures of the lock screen and the login screen, in the test modes KDE ships: screens.sh (needs a running session)
cd "$(dirname "$0")" || exit 1
one() {  # name, command, wait
    docker exec -d bench bash -c "timeout 25 /src/tests/bench/run.sh $2 >/tmp/$1.log 2>&1"
    sleep "$3"; ./b.sh move 700 500 , wait 0.5 , move 720 520 , wait 1.5 , shot "/shots/$1.png"
    docker exec bench pkill -x "$4"; sleep 1
    docker exec bench bash -c "grep -vE 'kpipewire|portal' /tmp/$1.log | sort | uniq -c | sort -rn | head -12 | cut -c1-240"
}
[[ $1 == login ]] || one lock "/usr/libexec/kscreenlocker_greet --testing" 5 kscreenlocker_g
[[ $1 == lock ]] || one login "/usr/libexec/plasma-login-greeter --test" 5 plasma-login-gr
