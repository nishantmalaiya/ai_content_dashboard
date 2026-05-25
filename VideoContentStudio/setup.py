from setuptools import setup, find_packages

setup(
    name="video_content_studio",
    version="0.1.0",
    description="Multi-language video content templating and translation toolkit",
    author="ContentForge",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "pydantic>=2.0.0",
        "jinja2>=3.1.0",
        "deep-translator>=1.11.0",
        "rich>=13.0.0",
        "click>=8.1.0",
        "python-dotenv>=1.0.0",
    ],
    entry_points={
        "console_scripts": [
            "vcs=cli.main:cli",
        ],
    },
    python_requires=">=3.10",
)
