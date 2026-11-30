import os
import pytest

LAYER2_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

@pytest.fixture(autouse=True, scope="session")
def ensure_layer2_working_directory():
    """Automatically ensure working directory is '2. Processing & Storage' during test session."""
    orig_cwd = os.getcwd()
    os.chdir(LAYER2_DIR)
    yield
    os.chdir(orig_cwd)
