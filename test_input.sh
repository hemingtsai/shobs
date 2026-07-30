#!/bin/bash
# Test script for obfuscation

MESSAGE="Hello, World!"
COUNT=5
TARGET="everyone"

say_hello() {
    local name="$1"
    echo "Hello, $name!"
    echo "Message: $MESSAGE"
}

countdown() {
    local n="$1"
    while [ "$n" -gt 0 ]; do
        echo "$n..."
        n=$((n - 1))
        sleep 0.1
    done
}

main() {
    echo "Starting..."
    countdown "$COUNT"
    say_hello "$TARGET"
    echo "Done!"
}

main
