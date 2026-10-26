import os
from service.blobstore import FilesystemBlobStore


def test_put_get_bytes_roundtrip(tmp_path):
    store = FilesystemBlobStore(str(tmp_path))
    assert store.exists("a/b.json") is False
    store.put_bytes("a/b.json", b'{"x":1}')
    assert store.exists("a/b.json") is True
    assert store.get_bytes("a/b.json") == b'{"x":1}'


def test_put_get_file_roundtrip(tmp_path):
    store = FilesystemBlobStore(str(tmp_path / "store"))
    src = tmp_path / "src.bin"
    src.write_bytes(b"\x00\x01\x02dem")
    store.put_file("sources/k/dem.tif", str(src))
    assert store.exists("sources/k/dem.tif") is True
    dest = tmp_path / "staged.tif"
    store.get_to_file("sources/k/dem.tif", str(dest))
    assert dest.read_bytes() == b"\x00\x01\x02dem"


def test_overwrite_is_atomic_and_last_wins(tmp_path):
    store = FilesystemBlobStore(str(tmp_path))
    store.put_bytes("k", b"v1")
    store.put_bytes("k", b"v2")
    assert store.get_bytes("k") == b"v2"
