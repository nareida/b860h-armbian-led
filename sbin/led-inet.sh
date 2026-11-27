#!/bin/bash
# led-inet: internet presence indicator for B860H (green:power / red:status)
# online  -> green blinks BLINK_MS, red off
# offline -> red blinks BLINK_MS (set OFFLINE_STEADY=1 for steady red), green off

BLINK_MS=${BLINK_MS:-500}
GREEN=/sys/class/leds/green:power
RED=/sys/class/leds/red:status
OFFLINE_STEADY=${OFFLINE_STEADY:-0}
CHECK_HOSTS=(1.1.1.1 8.8.8.8 9.9.9.9)
FAIL_NEEDED=2
FORCE=/run/led-inet.force

modprobe ledtrig_timer 2>/dev/null

led_blink() { echo timer > "$1/trigger"; echo "$BLINK_MS" > "$1/delay_on"; echo "$BLINK_MS" > "$1/delay_off"; }
led_off()   { echo none > "$1/trigger"; echo 0 > "$1/brightness"; }
led_on()    { echo none > "$1/trigger"; echo 1 > "$1/brightness"; }

inet_up() {
    # link must be up on the default-route interface
    local ifc
    ifc=$(ip route show default 2>/dev/null | awk '/default/ {print $5; exit}')
    [ -n "$ifc" ] || return 1
    [ "$(cat "/sys/class/net/$ifc/carrier" 2>/dev/null)" = "1" ] || return 1
    local h
    for h in "${CHECK_HOSTS[@]}"; do
        ping -c 1 -W 2 -q "$h" >/dev/null 2>&1 && return 0
    done
    return 1
}

state=""
fails=0
while :; do
    forced=$(cat "$FORCE" 2>/dev/null | tr -d '[:space:]')
    if [ "$forced" = "online" ]; then
        up=0
    elif [ "$forced" = "offline" ]; then
        up=1
    else
        inet_up && up=0 || up=1
    fi

    if [ "$up" = "0" ]; then
        fails=0; new="online"
    else
        fails=$((fails + 1))
        [ "$fails" -ge "$FAIL_NEEDED" ] && new="offline" || new="$state"
    fi

    if [ "$new" != "$state" ] && [ -n "$new" ]; then
        if [ "$new" = "online" ]; then
            led_off "$RED"; led_blink "$GREEN"
        else
            led_off "$GREEN"
            if [ "$OFFLINE_STEADY" = "1" ]; then led_on "$RED"; else led_blink "$RED"; fi
        fi
        state="$new"
    fi
    sleep 2
done
