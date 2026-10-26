import os
import pickle
import pytest
import boto3
from moto import mock_aws
from service.blobstore import FilesystemBlobStore, S3BlobStore, BlobStore, make_blobstore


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


def _make_bucket_and_store():
    boto3.client("s3", region_name="ap-northeast-2").create_bucket(
        Bucket="dothe-cache",
        CreateBucketConfiguration={"LocationConstraint": "ap-northeast-2"})
    return S3BlobStore(bucket="dothe-cache", region="ap-northeast-2")


@mock_aws
def test_s3_store_roundtrip(tmp_path):
    store = _make_bucket_and_store()
    assert store.exists("results/r1.zip") is False
    store.put_bytes("results/r1.zip", b"PK\x03\x04zipbytes")
    assert store.exists("results/r1.zip") is True
    assert store.get_bytes("results/r1.zip") == b"PK\x03\x04zipbytes"
    src = tmp_path / "dem.tif"; src.write_bytes(b"demdata")
    store.put_file("sources/k/dem.tif", str(src))
    dest = tmp_path / "out.tif"
    store.get_to_file("sources/k/dem.tif", str(dest))
    assert dest.read_bytes() == b"demdata"


@mock_aws
def test_s3_missing_key_raises_filenotfound(tmp_path):
    store = _make_bucket_and_store()
    with pytest.raises(FileNotFoundError):
        store.get_bytes("nope/missing.zip")
    with pytest.raises(FileNotFoundError):
        store.get_to_file("nope/missing.tif", str(tmp_path / "x"))


def test_filesystem_missing_key_raises_filenotfound(tmp_path):
    store = FilesystemBlobStore(str(tmp_path))
    with pytest.raises(FileNotFoundError):
        store.get_bytes("nope")


def test_both_impls_satisfy_blobstore_protocol(tmp_path):
    assert isinstance(FilesystemBlobStore(str(tmp_path)), BlobStore)
    assert isinstance(S3BlobStore("b"), BlobStore)


def test_factory_defaults_to_filesystem(tmp_path, monkeypatch):
    monkeypatch.delenv("S3_BUCKET", raising=False)
    store = make_blobstore(local_root=str(tmp_path))
    assert isinstance(store, FilesystemBlobStore)


def test_factory_uses_s3_when_bucket_set(monkeypatch):
    monkeypatch.setenv("S3_BUCKET", "dothe-cache")
    monkeypatch.setenv("S3_REGION", "ap-northeast-2")
    store = make_blobstore(local_root="/unused")
    assert isinstance(store, S3BlobStore)


def test_s3_store_survives_pickle_roundtrip():
    store = S3BlobStore("b", region="ap-northeast-2")
    restored = pickle.loads(pickle.dumps(store))
    assert isinstance(restored, S3BlobStore)
    assert restored.bucket == "b"
    assert restored.client is not None      # 언피클 시 client 재생성됨
