from importlib.metadata import version

import sumjho


def test_package_is_installed():
    assert sumjho.__doc__
    assert version("sumjho")
