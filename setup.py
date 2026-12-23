# SPDX-FileCopyrightText: 2026 s25c1059wk-hue
# SPDX-License-Identifier: BSD-3-Clause

import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'bill_splitter'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='s25c1059wk-hue',
    maintainer_email='jiandaogui@gmail.com',
    description='ROS 2 package for splitting shared expenses with minimal transfers',
    license='BSD-3-Clause',
    entry_points={
        'console_scripts': [
            'expense_ledger = bill_splitter.expense_ledger:main',
            'settlement_solver = bill_splitter.settlement_solver:main',
        ],
    },
)
