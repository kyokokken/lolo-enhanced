from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROM = ROOT / "rom" / "Adventures of Lolo (USA).nes"


@pytest.fixture(scope="session")
def source_rom_path() -> Path:
    if not SOURCE_ROM.is_file():
        pytest.skip(f"ROM not found: {SOURCE_ROM}")
    return SOURCE_ROM


from tests.patched import patched_rom  # noqa: E402,F401  (session fixture for game tests)
