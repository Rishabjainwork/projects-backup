from setuptools import setup, find_packages

setup(
    name="rjpdf",
    version="0.1",
    packages=find_packages(),
    install_requires=["fpdf2"],
)