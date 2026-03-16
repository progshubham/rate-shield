from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="rate-shield",
    version="1.0.0",
    author="Shubham Kumar Rohit",
    author_email="shubhamkumarrohit@gmail.com",
    description="Production-grade distributed rate limiting for Python with Redis backend",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/progshubham/rate-shield",
    packages=find_packages(exclude=["tests*", "examples*"]),
    python_requires=">=3.9",
    install_requires=[
        "redis>=4.0.0",
    ],
    extras_require={
        "flask": ["Flask>=2.0"],
        "django": ["Django>=3.2"],
        "fastapi": ["fastapi>=0.95", "starlette>=0.27"],
        "dev": [
            "pytest>=7.0",
            "pytest-asyncio>=0.21",
            "pytest-benchmark>=4.0",
            "black>=23.0",
            "isort>=5.0",
            "flake8>=6.0",
            "mypy>=1.0",
            "Flask>=2.0",
            "Django>=4.0",
            "fastapi>=0.95",
            "starlette>=0.27",
            "httpx>=0.24",
        ],
    },
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Internet :: WWW/HTTP",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: System :: Networking",
    ],
    keywords="rate-limit rate-limiter redis distributed flask django fastapi",
    project_urls={
        "Bug Tracker": "https://github.com/progshubham/rate-shield/issues",
        "Source": "https://github.com/progshubham/rate-shield",
    },
)
