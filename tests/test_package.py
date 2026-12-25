from importlib.metadata import version

import har_kitaab


def test_package_is_installed():
    assert har_kitaab.__doc__
    assert version("har-kitaab")
