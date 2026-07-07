from buildstream_plugins_community.sources._git_utils import get_credentials
import os
import pytest

def test_gitconfig_auth(tmpdir):
    fake_home = os.path.join(str(tmpdir), "fake_home")
    os.makedirs(fake_home, exist_ok=True)

    os.environ["HOME"] = fake_home

    # Lowest priority for credentials
    with open(os.path.join(fake_home, ".gitconfig"), "w") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write('[url "https://user1:pass1@example.com/one"]\n')
        f.write('    insteadOf = "https://example.com/one"\n')
        f.write('[url "https://user2:pass2@example.com/two"]\n')
        f.write('    insteadOf = "https://example.com/two"\n')

    assert get_credentials("https://example.com/one") == {"username": "user1", "password": "pass1"}
    assert get_credentials("https://example.com/two") == {"username": "user2", "password": "pass2"}

    # Next in priroty
    with open(os.path.join(fake_home, ".netrc"), "w") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write("machine example.com\n")
        f.write("login user3\n")
        f.write("password pass3\n")

    assert get_credentials("https://example.com/one") == {"username": "user3", "password": "pass3"}
    assert get_credentials("https://example.com/two") == {"username": "user3", "password": "pass3"}
