#!/bin/bash
# SPDX-FileCopyrightText: 2026 s25c1059wk-hue
# SPDX-License-Identifier: BSD-3-Clause

ng () {
    echo "${1}行目のテスト失敗"
    res=1
}

res=0
dir=~
[ "$1" != "" ] && dir="$1"

cd "$dir/ros2_ws" || exit 1
source /opt/ros/jazzy/setup.bash
colcon build --packages-select bill_splitter || exit 1
source install/setup.bash

LOG=/tmp/bill_splitter.log
COUNT_LOG=/tmp/bill_splitter_count.log
rm -f "$LOG" "$COUNT_LOG"

ros2 launch bill_splitter bill_splitter.launch.py > "$LOG" 2>&1 &
LAUNCH_PID=$!

cleanup () {
    kill "$LAUNCH_PID" 2>/dev/null || true
    wait "$LAUNCH_PID" 2>/dev/null || true
}
trap cleanup EXIT

# Wait until both nodes and their services are ready
ready=0
for _ in $(seq 1 20); do
    if ros2 service list 2>/dev/null | grep -q '/get_settlement' && \
       ros2 service list 2>/dev/null | grep -q '/reset_ledger'; then
        ready=1
        break
    fi
    sleep 0.5
done
[ "$ready" = 1 ] || ng "$LINENO"

# 1. Basic expense splitting
ros2 topic pub --once /expense std_msgs/msg/String "{data: 'Alice:3000:Alice,Bob,Carol'}" > /dev/null
sleep 1
out=$(ros2 service call /get_settlement std_srvs/srv/Trigger)
echo "$out" | grep -q 'Bob -> Alice: 1000' || ng "$LINENO"
echo "$out" | grep -q 'Carol -> Alice: 1000' || ng "$LINENO"

# 2. JSON input and cancellation across multiple expenses
ros2 topic pub --once /expense std_msgs/msg/String '{data: "{\"payer\": \"Bob\", \"amount\": 1500, \"members\": [\"Alice\", \"Bob\", \"Carol\"]}"}' > /dev/null
sleep 1
out=$(ros2 service call /get_settlement std_srvs/srv/Trigger)
echo "$out" | grep -q 'Carol -> Alice: 1500' || ng "$LINENO"
echo "$out" | grep -q 'Bob ->' && ng "$LINENO"

# 3. Undo last expense
undo_out=$(ros2 service call /undo_expense std_srvs/srv/Trigger)
echo "$undo_out" | grep -q 'success=True' || ng "$LINENO"
sleep 1
out=$(ros2 service call /get_settlement std_srvs/srv/Trigger)
echo "$out" | grep -q 'Bob -> Alice: 1000' || ng "$LINENO"

# 4. Reset ledger and undo on empty ledger
reset_out=$(ros2 service call /reset_ledger std_srvs/srv/Trigger)
echo "$reset_out" | grep -q 'success=True' || ng "$LINENO"
sleep 1
out=$(ros2 service call /get_settlement std_srvs/srv/Trigger)
echo "$out" | grep -q 'No transfers needed' || ng "$LINENO"

undo_empty=$(ros2 service call /undo_expense std_srvs/srv/Trigger)
echo "$undo_empty" | grep -q 'success=False' || ng "$LINENO"

# 5. Remainder handling and non-ASCII names
ros2 topic pub --once /expense std_msgs/msg/String "{data: '田中:1000:田中,佐藤,鈴木'}" > /dev/null
sleep 1
out=$(ros2 service call /get_settlement std_srvs/srv/Trigger)
echo "$out" | grep -q '佐藤 -> 田中: 334' || ng "$LINENO"
echo "$out" | grep -q '鈴木 -> 田中: 333' || ng "$LINENO"

# 6. Invalid inputs should not crash either node
ros2 service call /reset_ledger std_srvs/srv/Trigger > /dev/null
sleep 0.5
for bad in "" "invalid" "Alice:-100:Alice,Bob" "Alice:0:Alice,Bob" "Alice:abc:Alice,Bob" "{broken"; do
    ros2 topic pub --once /expense std_msgs/msg/String "{data: '$bad'}" > /dev/null
done
ros2 topic pub --once /balances std_msgs/msg/String "{data: 'not json'}" > /dev/null
ros2 topic pub --once /balances std_msgs/msg/String '{data: "{\"A\": 100, \"B\": -50}"}' > /dev/null
sleep 1
out=$(ros2 service call /get_settlement std_srvs/srv/Trigger)
echo "$out" | grep -q 'No transfers needed' || ng "$LINENO"

# Verify transfer_count topic and recovery after invalid inputs
timeout 10 ros2 topic echo --once /transfer_count std_msgs/msg/Int32 > "$COUNT_LOG" 2>&1 &
ECHO_PID=$!
sleep 1
ros2 topic pub --once /expense std_msgs/msg/String "{data: 'Alice:2000:Alice,Bob'}" > /dev/null
wait "$ECHO_PID" || ng "$LINENO"
grep -q 'data: 1' "$COUNT_LOG" || ng "$LINENO"
out=$(ros2 service call /get_settlement std_srvs/srv/Trigger)
echo "$out" | grep -q 'Bob -> Alice: 1000' || ng "$LINENO"

# 7. Minimum-transfer optimization check (greedy takes 5, optimal takes 4)
python3 - << 'PYEOF' || ng "$LINENO"
from bill_splitter.settlement_solver import solve_min_transfers

def verify(balances, expected_max):
    transfers = solve_min_transfers(balances)
    assert len(transfers) <= expected_max, f"got {len(transfers)} transfers: {transfers}"
    check = dict(balances)
    for src, dst, amt in transfers:
        assert amt > 0
        check[src] += amt
        check[dst] -= amt
    assert all(v == 0 for v in check.values()), f"unsettled: {check}"

verify({'A': 800, 'B': 700, 'C': -600, 'D': -500, 'E': -300, 'F': -100}, 4)

large = {f'P{i}': 100 for i in range(7)}
large.update({f'N{i}': -100 for i in range(7)})
verify(large, 7)
PYEOF

cat "$LOG"

[ "$res" = 0 ] && echo OK
exit "$res"
