# SPDX-FileCopyrightText: 2026 s25c1059wk-hue
# SPDX-License-Identifier: BSD-3-Clause

import json
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import Trigger


def normalize_members(raw_members):
    members = []
    for m in raw_members:
        if not isinstance(m, str):
            raise ValueError('member name must be string')
        name = m.strip()
        if name and name not in members:
            members.append(name)
    if not members:
        raise ValueError('members is empty')
    return members


def parse_json_expense(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError('invalid JSON: %s' % e)

    if not isinstance(data, dict):
        raise ValueError('JSON expense must be an object')

    payer = data.get('payer')
    amount = data.get('amount')
    raw_members = data.get('members')

    if not isinstance(payer, str) or not payer.strip():
        raise ValueError('payer is empty')
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise ValueError('amount must be a positive integer')
    if not isinstance(raw_members, list):
        raise ValueError('members must be a list')

    return payer.strip(), amount, normalize_members(raw_members)


def parse_expense(text):
    stripped = text.strip()
    if not stripped:
        raise ValueError('input is empty')

    if stripped.startswith('{'):
        return parse_json_expense(stripped)

    parts = stripped.split(':')
    if len(parts) != 3:
        raise ValueError('expected format: payer:amount:member1,member2,...')

    payer = parts[0].strip()
    if not payer:
        raise ValueError('payer is empty')

    try:
        amount = int(parts[1].strip())
    except ValueError:
        raise ValueError('amount must be an integer')
    if amount <= 0:
        raise ValueError('amount must be positive')

    raw_members = parts[2].split(',')
    return payer, amount, normalize_members(raw_members)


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
        self.srv_undo = self.create_service(Trigger, 'undo_expense', self.undo_cb)
        self.srv_reset = self.create_service(Trigger, 'reset_ledger', self.reset_cb)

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

    def undo_cb(self, request, response):
        if not self.records:
            response.success = False
            response.message = 'No expense to undo'
            return response

        removed = self.records.pop()
        self.publish_balances()
        response.success = True
        response.message = 'Undid %s:%d' % (removed[0], removed[1])
        return response

    def reset_cb(self, request, response):
        count = len(self.records)
        self.records.clear()
        self.publish_balances()
        response.success = True
        response.message = 'Cleared %d record(s)' % count
        return response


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
