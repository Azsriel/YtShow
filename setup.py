"""
YTShow setup
"""

from setuptools import setup, find_packages

setup(
    name="ytshow",
    version="1.0.0",
    description="YouTube Playlist Manager & Player for Linux",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "yt-dlp",
        "mpv",
    ],
    entry_points={
        "console_scripts": [
            "ytshow=main:main",
        ]
    },
)
