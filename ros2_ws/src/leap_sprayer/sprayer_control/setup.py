from setuptools import find_packages, setup

package_name = 'sprayer_control'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Namya',
    maintainer_email='namyalg@gmail.com',
    description='Nozzle and pump control for the sprayer',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'debug_serial_controller = sprayer_control.debug_serial_controller:main',
            'serial_controller = sprayer_control.serial_controller:main',
            'tf_dispatcher = sprayer_control.tf_dispatcher:main',
            'fake_weeds = sprayer_control.fake_weeds:main',
            'fake_odom = sprayer_control.fake_odom:main',
            'snapshot_detections = sprayer_control.snapshot_detections:main',
        ],
    },
)
