from setuptools import find_packages, setup

package_name = 'sprayer_camera'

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
    description='Camera tools for the sprayer stack on the Amiga',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'camera_check = sprayer_camera.camera_check:main',
            'camera_ready = sprayer_camera.camera_ready:main',
        ],
    },
)
