from setuptools import setup

setup(
    name="motion_lab",
    version="0.1.0",
    packages=["motion_lab"],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/motion_lab"]),
        ("share/motion_lab", ["package.xml"]),
        ("share/motion_lab/launch", ["launch/replay.launch.py"]),
    ],
    install_requires=["setuptools", "numpy"],
    entry_points={"console_scripts": ["replay = motion_lab.replay:main"]},
)
