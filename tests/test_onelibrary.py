from datetime import timezone
from pathlib import Path

import pytest
from sqlalchemy import MetaData, create_engine, text

from pyrekordbox import MasterDatabase
from pyrekordbox.onelibrary import OneLibrary, models

TEST_ROOT = Path(__file__).parent.parent / ".testdata"
UNLOCKED = TEST_ROOT / "rekordbox 6" / "master_unlocked.db"


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "exportLibrary.db"
    engine = create_engine(f"sqlite:///{path}")
    metadata = MetaData()
    for table in models.Base.metadata.sorted_tables:
        for column in table.to_metadata(metadata).columns:
            column.nullable = not column.primary_key
    metadata.create_all(engine)
    engine.dispose()
    db = OneLibrary(path, unlock=False)
    yield db
    db.close()


def test_add_and_read(db, tmp_path):
    track = tmp_path / "track.mp3"
    track.write_bytes(b"test")
    artist = db.add_artist("artist")
    image = db.add_image(Path("/image.jpg"))
    album = db.add_album("album", artist_id=artist.artist_id, image_id=image.image_id)
    menu_item = db.add_menu_item(1, "menu item")
    category = db.add_category(menu_item.menuItem_id, seq=1)
    content = db.add_content(track, file_type=1, album_id=album.album_id)
    folder = db.add_playlist_folder("folder")
    playlist = db.add_playlist("playlist", parent_id=folder.playlist_id)
    db.add_playlist_content(playlist.playlist_id, content.content_id)
    tags = [db.add_my_tag(name) for name in ("first", "second")]
    db.commit()

    assert (album.artist_name, album.image_path) == ("artist", "/image.jpg")
    assert category.menuItem_name == "menu item"
    assert content.album_name == "album"
    assert list(playlist.contents) == [content]
    assert [tag.sequenceNo for tag in tags] == [1, 2]
    assert len(db.to_dict()["Content"]) == 1


@pytest.mark.parametrize(
    "release_date, expected",
    [("2024-05-06", "2024-05-06"), ("2024", None), ("", None), (None, None)],
)
def test_add_content_from_db(db, tmp_path, release_date, expected):
    track = tmp_path / "track.mp3"
    track.write_bytes(b"test")
    master = MasterDatabase(UNLOCKED, unlock=False)
    source = master.get_content().first()
    with master.registry.disabled(), master.no_autoflush:
        source.ReleaseDate = release_date
        source.HotCueAutoLoad = "on"
        content = db.add_content_from_db(track, source)
    db.commit()

    assert content.masterDbId == int(source.MasterDBID)
    assert content.masterContentId == int(source.ID)
    assert content.isHotCueAutoLoadOn == 1
    released = content.releaseDate and content.releaseDate.astimezone(timezone.utc)
    assert (released and released.date().isoformat()) == expected
    master.close()


def test_property_of_rekordbox_73(db):
    """Columns added by Rekordbox 7.3 do not break reading the table."""
    for column in ("appName", "appVersion"):
        db.session.execute(text(f"ALTER TABLE property ADD COLUMN {column} VARCHAR"))
    db.add_property(1, "usb")
    db.commit()
    assert db.get_property().one().deviceName == "usb"
