"""Setup configuration for paper-chart-qc-worker."""

from setuptools import setup, find_packages

setup(
    name='paper-chart-qc-worker',
    version='1.0.0',
    description='病案扫描质检工具 - 自动检测缺页、模糊页、翻拍留痕',
    author='Paper Chart QC Team',
    python_requires='>=3.10',
    packages=find_packages(where='src'),
    package_dir={'': 'src'},
    install_requires=[
        'opencv-python>=4.5.0',
        'Pillow>=9.0.0',
        'pytesseract>=0.3.0',
        'PyYAML>=6.0',
        'tqdm>=4.0.0',
    ],
    extras_require={
        'dev': [
            'pytest>=7.0.0',
            'pytest-cov>=4.0.0',
        ],
    },
    entry_points={
        'console_scripts': [
            'paper-chart-qc-worker=paper_chart_qc_worker.cli:main',
        ],
    },
    classifiers=[
        'Development Status :: 4 - Beta',
        'Intended Audience :: Healthcare Industry',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
    ],
)