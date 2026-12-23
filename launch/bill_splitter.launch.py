# SPDX-FileCopyrightText: 2026 s25c1059wk-hue
# SPDX-License-Identifier: BSD-3-Clause

import launch
import launch_ros.actions


def generate_launch_description():
    expense_ledger = launch_ros.actions.Node(
        package='bill_splitter',
        executable='expense_ledger',
        output='screen',
    )
    settlement_solver = launch_ros.actions.Node(
        package='bill_splitter',
        executable='settlement_solver',
        output='screen',
    )
    return launch.LaunchDescription([expense_ledger, settlement_solver])
