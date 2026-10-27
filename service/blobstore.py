"""교체형 blob 저장소 — 소스·결과 캐시를 로컬/오브젝트 스토리지에 일관 인터페이스로.

key는 '/' 구분 논리 경로(예: "sources/<skey>/dem.tif", "results/<rkey>.zip").
FilesystemBlobStore=로컬 루트 아래 파일(기본·테스트). S3BlobStore=S3 호환 버킷(배포).
rasterio가 경로로 읽는 DEM은 호출자가 get_to_file로 로컬 스테이징한다.
"""
import os
import shutil
import boto3
import botocore.exceptions
from typing import Protocol, runtime_checkable


@runtime_checkable
class BlobStore(Protocol):
    """소스·결과 캐시 저장소 계약. 구현=FilesystemBlobStore(로컬)·S3BlobStore(S3 호환).

    get_bytes/get_to_file는 없는 key에 FileNotFoundError를 올린다(양 구현 공통).
    호출자는 exists()로 가드하는 것이 권장(계획 T5/T6).
    """
    def exists(self, key: str) -> bool: ...
    def get_bytes(self, key: str) -> bytes: ...
    def put_bytes(self, key: str, data: bytes) -> None: ...
    def get_to_file(self, key: str, dest_path: str) -> None: ...
    def put_file(self, key: str, src_path: str) -> None: ...


class FilesystemBlobStore:
    """로컬 디렉터리 루트 아래 key→파일. 원자적 쓰기(tmp+replace)."""

    def __init__(self, root):
        self.root = root
        os.makedirs(root, exist_ok=True)

    def _path(self, key):
        return os.path.join(self.root, key)

    def exists(self, key):
        return os.path.isfile(self._path(key))

    def get_bytes(self, key):
        with open(self._path(key), "rb") as f:
            return f.read()

    def put_bytes(self, key, data):
        p = self._path(key)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, p)

    def get_to_file(self, key, dest_path):
        os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
        shutil.copyfile(self._path(key), dest_path)

    def put_file(self, key, src_path):
        p = self._path(key)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        shutil.copyfile(src_path, tmp)
        os.replace(tmp, p)


_S3_MISSING = ("404", "NoSuchKey", "NotFound")


class S3BlobStore:
    """S3 호환 오브젝트 스토리지(AWS S3·NCP Object Storage·MinIO). endpoint_url로 전환.

    get_bytes/get_to_file는 없는 key에 FileNotFoundError(FilesystemBlobStore와 동일).
    """

    def __init__(self, bucket, region=None, endpoint_url=None,
                 access_key=None, secret_key=None):
        self.bucket = bucket
        self._client_kwargs = dict(
            region_name=region, endpoint_url=endpoint_url,
            aws_access_key_id=access_key, aws_secret_access_key=secret_key)
        self.client = boto3.client("s3", **self._client_kwargs)

    def __getstate__(self):
        state = self.__dict__.copy()
        state["client"] = None          # boto3 client는 pickle 불가 → 드롭
        return state

    def __setstate__(self, state):
        self.__dict__.update(state)
        self.client = boto3.client("s3", **self._client_kwargs)   # 워커에서 재생성

    def exists(self, key):
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except botocore.exceptions.ClientError as e:
            if e.response["Error"]["Code"] in _S3_MISSING:
                return False
            raise

    def get_bytes(self, key):
        try:
            return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except botocore.exceptions.ClientError as e:
            if e.response["Error"]["Code"] in _S3_MISSING:
                raise FileNotFoundError(key) from e
            raise

    def put_bytes(self, key, data):
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data)

    def get_to_file(self, key, dest_path):
        os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
        try:
            self.client.download_file(self.bucket, key, dest_path)
        except botocore.exceptions.ClientError as e:
            if e.response["Error"]["Code"] in _S3_MISSING:
                raise FileNotFoundError(key) from e
            raise

    def put_file(self, key, src_path):
        self.client.upload_file(src_path, self.bucket, key)


def make_blobstore(local_root):
    """S3_BUCKET env 있으면 S3BlobStore, 없으면 로컬 FilesystemBlobStore(local_root)."""
    bucket = os.environ.get("S3_BUCKET")
    if bucket:
        return S3BlobStore(
            bucket=bucket,
            region=os.environ.get("S3_REGION"),
            endpoint_url=os.environ.get("S3_ENDPOINT"),
            access_key=os.environ.get("S3_ACCESS_KEY"),
            secret_key=os.environ.get("S3_SECRET_KEY"))
    return FilesystemBlobStore(local_root)
