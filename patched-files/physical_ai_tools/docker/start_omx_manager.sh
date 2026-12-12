#!/usr/bin/env bash
set -u

cd -- "$(dirname -- "${BASH_SOURCE[0]}")" || exit 1
compose=(docker compose -f docker-compose.yml)
manager_url=http://localhost/
throw_panel=false
case "${1:-}" in
    --hardware-test)
        export OMX_THROW_ENABLE_HARDWARE=1 OMX_THROW_ENABLE_RELEASE=0 OMX_RAISED_TEST_HOME=1
        throw_panel=true
        shift
        ;;
    --with-throw)
        throw_panel=true
        shift
        ;;
esac
if [[ $# -ne 0 ]]; then
    printf 'Usage: %s [--with-throw | --hardware-test]\n' "$0" >&2
    exit 2
fi
if [[ "$throw_panel" == true ]]; then
    compose+=(-f compose.throw.yml)
    manager_url=http://localhost/omx-throw/?ui=camera-preview-1
fi
container=physical_ai_server
pid_file="/tmp/omx-physical-ai-server-$$.pid"
server_client=
browser_wait_pid=
bringup_server_pid=

open_manager() {
    xdg-open "$manager_url" ||
        printf 'Open Physical AI Manager at %s\n' "$manager_url" >&2
}

rosbridge_listening() {
    ( : </dev/tcp/localhost/9090 ) 2>/dev/null
}

server_service_available() {
    timeout 3s docker exec "$container" bash --norc -c '
        source /opt/ros/jazzy/setup.bash &&
        source /root/ros2_ws/install/setup.bash &&
        ros2 service type /get_robot_types
    ' 2>/dev/null | grep -qx 'physical_ai_interfaces/srv/GetRobotTypeList'
}

manager_page_available() {
    if [[ "$throw_panel" == true ]]; then
        curl --fail --silent --max-time 2 "$manager_url" | grep -q 'id="camera-preview"'
    else
        curl --fail --silent --max-time 2 --output /dev/null "$manager_url"
    fi
}

open_manager_when_ready() {
    for ((attempt = 0; attempt < 30; attempt++)); do
        if manager_page_available &&
            rosbridge_listening && server_service_available; then
            open_manager
            return
        fi
        sleep 1
    done
    printf 'Physical AI Manager did not become ready. Check the server output and try %s\n' \
        "$manager_url" >&2
}

stop_server() {
    if [[ -n "$bringup_server_pid" ]]; then
        kill -TERM "$bringup_server_pid" 2>/dev/null || true
        wait "$bringup_server_pid" || true
    fi
    if [[ -n "$browser_wait_pid" ]]; then
        kill "$browser_wait_pid" 2>/dev/null || true
    fi
    if [[ -n "$server_client" ]]; then
        docker exec "$container" bash -c '
            if read -r pid < "$1"; then
                kill -INT "$pid" 2>/dev/null || true
                rm -f "$1"
            fi
        ' bash "$pid_file" 2>/dev/null || true
    fi
}

if [[ "$throw_panel" == true ]] &&
    ! docker image inspect omx-physical-ai-server:1.0.0-throw >/dev/null 2>&1; then
    "${compose[@]}" build physical_ai_server || exit 1
fi
"${compose[@]}" up -d physical_ai_manager physical_ai_server || exit 1

trap stop_server EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ "$throw_panel" == true ]]; then
    docker exec physical_ai_manager nginx -s reload || exit 1
    /usr/bin/python3 "$HOME/omx_ball_catch/panel_bringup.py" &
    bringup_server_pid=$!
fi

if rosbridge_listening; then
    if server_service_available; then
        if ! manager_page_available; then
            printf '%s\n' 'The manager is not serving the current OMX panel. Check the physical_ai_manager container and its panel mount.' >&2
            exit 1
        fi
        open_manager
        if [[ -n "$bringup_server_pid" ]]; then
            wait "$bringup_server_pid"
        fi
        exit
    fi
    printf '%s\n' 'Port 9090 is already in use but /get_robot_types is unavailable. Stop the old ROS launch and retry.' >&2
    exit 1
fi

docker exec "$container" bash --norc -c '
    printf "%s\n" "$$" > "$1" &&
    source /opt/ros/jazzy/setup.bash &&
    source /root/ros2_ws/install/setup.bash &&
    export PYTHONPATH="/root/ros2_ws/src/physical_ai_tools/physical_ai_server${PYTHONPATH:+:$PYTHONPATH}" &&
    exec ros2 launch /root/ros2_ws/src/physical_ai_tools/physical_ai_server/launch/physical_ai_server_bringup.launch.py
' bash "$pid_file" &
server_client=$!

open_manager_when_ready &
browser_wait_pid=$!
wait "$server_client"
