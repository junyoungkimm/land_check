"""교체형 blob 저장소 — 소스·결과 캐시를 로컬/오브젝트 스토리지에 일관 인터페이스로.

key는 '/' 구분 논리 경로(예: "sources/<skey>/dem.tif", "results/<rkey>.zip").
FilesystemBlobStore=로컬 루트 아래 파일(기본·테스트). S3BlobStore=S3 호환 버킷(배포).
rasterio가 경로로 읽는 DEM은 호출자가 get_to_file로 로컬 스테이징한다.
"""
import os
import shutil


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
