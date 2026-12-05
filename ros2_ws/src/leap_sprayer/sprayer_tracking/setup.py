from setuptools import find_packages, setup

package_name = 'sprayer_tracking'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Evan',
    maintainer_email='evanfost@andrew.cmu.edu',
    description='Tracks detected bounding boxes over time',
    license='TODO: License declaration',
    entry_points={
        'console_scripts': [
            'extrapolate_tracker = sprayer_tracking.extrapolate_tracker:main',
            'deduplicate_tracker = sprayer_tracking.deduplicate_tracker:main',
        ],
    },
)
