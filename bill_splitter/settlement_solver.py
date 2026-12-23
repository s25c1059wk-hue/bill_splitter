# SPDX-FileCopyrightText: 2026 s25c1059wk-hue
# SPDX-License-Identifier: BSD-3-Clause

import json
import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32, String
from std_srvs.srv import Trigger

EXACT_LIMIT = 12


def greedy_settle(items):
    creditors = [[name, val] for name, val in items if val > 0]
    debtors = [[name, -val] for name, val in items if val < 0]
    creditors.sort(key=lambda x: (-x[1], x[0]))
    debtors.sort(key=lambda x: (-x[1], x[0]))

    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        amt = min(debtors[i][1], creditors[j][1])
        transfers.append((debtors[i][0], creditors[j][0], amt))
        debtors[i][1] -= amt
        creditors[j][1] -= amt
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1
    return transfers


def split_exact_groups(items):
    n = len(items)
    size = 1 << n
    sums = [0] * size
    for mask in range(1, size):
        lsb = mask & -mask
        idx = lsb.bit_length() - 1
        sums[mask] = sums[mask ^ lsb] + items[idx][1]

    dp = [0] * size
    choice = [0] * size
    for mask in range(1, size):
        if sums[mask] != 0:
            continue
        dp[mask] = 1
        choice[mask] = mask
        lsb = mask & -mask
        sub = (mask - 1) & mask
        while sub:
            if (sub & lsb) and sums[sub] == 0:
                rest = mask ^ sub
                if dp[rest] > 0 and 1 + dp[rest] > dp[mask]:
                    dp[mask] = 1 + dp[rest]
                    choice[mask] = sub
            sub = (sub - 1) & mask

    groups = []
    cur = size - 1
    while cur:
        sub = choice[cur]
        group = [items[i] for i in range(n) if sub & (1 << i)]
        groups.append(group)
        cur ^= sub
    return groups


def solve_min_transfers(balances):
    items = sorted((name, val) for name, val in balances.items() if val != 0)
    if not items:
        return []

    # Cancel exact opposite pairs first to shrink the search space
    transfers = []
    used = [False] * len(items)
    for i in range(len(items)):
        if used[i] or items[i][1] >= 0:
            continue
        for j in range(len(items)):
            if used[j] or items[j][1] != -items[i][1]:
                continue
            used[i] = True
            used[j] = True
            transfers.append((items[i][0], items[j][0], -items[i][1]))
            break

    rem = [items[i] for i in range(len(items)) if not used[i]]
    if not rem:
        return transfers

    if len(rem) <= EXACT_LIMIT:
        for group in split_exact_groups(rem):
            transfers.extend(greedy_settle(group))
    else:
        transfers.extend(greedy_settle(rem))

    transfers.sort(key=lambda x: (x[0], x[1], x[2]))
    return transfers


def format_transfers(transfers):
    if not transfers:
        return 'No transfers needed'
    return '\n'.join('%s -> %s: %d' % (src, dst, amt) for src, dst, amt in transfers)


class SettlementSolver(Node):
    def __init__(self):
        super().__init__('settlement_solver')
        self.latest_settlement = 'No transfers needed'
        self.sub = self.create_subscription(String, 'balances', self.balances_cb, 10)
        self.pub_text = self.create_publisher(String, 'settlement', 10)
        self.pub_count = self.create_publisher(Int32, 'transfer_count', 10)
        self.srv_get = self.create_service(
            Trigger, 'get_settlement', self.get_settlement_cb
        )

    def balances_cb(self, msg):
        try:
            data = json.loads(msg.data)
        except json.JSONDecodeError as e:
            self.get_logger().warn('Invalid JSON in balances: %s' % e)
            return

        if not isinstance(data, dict):
            self.get_logger().warn('Balances payload must be a JSON object')
            return

        balances = {}
        for k, v in data.items():
            if not isinstance(k, str) or isinstance(v, bool) or not isinstance(v, int):
                self.get_logger().warn('Invalid balance entry: %r: %r' % (k, v))
                return
            balances[k] = v

        if sum(balances.values()) != 0:
            self.get_logger().warn('Balances do not sum to zero')
            return

        transfers = solve_min_transfers(balances)
        text = format_transfers(transfers)
        self.latest_settlement = text

        text_msg = String()
        text_msg.data = text
        self.pub_text.publish(text_msg)

        count_msg = Int32()
        count_msg.data = len(transfers)
        self.pub_count.publish(count_msg)

        self.get_logger().info('Transfers (%d):\n%s' % (len(transfers), text))

    def get_settlement_cb(self, request, response):
        response.success = True
        response.message = self.latest_settlement
        return response


def main():
    rclpy.init()
    node = SettlementSolver()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
