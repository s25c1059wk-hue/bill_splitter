# SPDX-FileCopyrightText: 2026 Yuuto
# SPDX-License-Identifier: BSD-3-Clause

import json
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


def parse_expense(text):
    parts = text.strip().split(':')
    if len(parts) != 3:
        raise ValueError('expected format: payer:amount:member1,member2,...')

    payer = parts[0].strip()
    if not payer:
        raise ValueError('payer is empty')

    amount = int(parts[1].strip())
    if amount <= 0:
        raise ValueError('amount must be positive')

    raw_members = [m.strip() for m in parts[2].split(',')]
    members = []
    for m in raw_members:
        if m and m not in members:
            members.append(m)

    if not members:
        raise ValueError('members is empty')

    return payer, amount, members


def calc_balances(records):
    balances = {}
    for payer, amount, members in records:
        balances[payer] = balances.get(payer, 0) + amount
        share, rem = divmod(amount, len(members))
        for i, m in enumerate(sorted(members)):
            cost = share + (1 if i < rem else 0)
            balances[m] = balances.get(m, 0) - cost
    return balances


class ExpenseLedger(Node):
    def __init__(self):
        super().__init__('expense_ledger')
        self.records = []
        self.sub = self.create_subscription(String, 'expense', self.expense_cb, 10)
        self.pub = self.create_publisher(String, 'balances', 10)

    def publish_balances(self):
        balances = calc_balances(self.records)
        msg = String()
        msg.data = json.dumps(balances, ensure_ascii=False, sort_keys=True)
        self.pub.publish(msg)
        self.get_logger().info('Balances: %s' % msg.data)

    def expense_cb(self, msg):
        try:
            record = parse_expense(msg.data)
        except ValueError as e:
            self.get_logger().warn('Invalid expense "%s": %s' % (msg.data, e))
            return

        self.records.append(record)
        self.publish_balances()


def main():
    rclpy.init()
    node = ExpenseLedger()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
