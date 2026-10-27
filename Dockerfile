FROM python:3.12-slim
# Blender: fbx 익스포트용. python3-numpy 필수 — debian Blender는 numpy 미번들,
#  없으면 fbx 익스포터가 "No module named numpy"로 죽어 잡 전체 실패.
#  지오 스택(rasterio/shapely/pyproj)은 PyPI wheel이 GDAL/GEOS/PROJ 번들 → 시스템 lib 불필요.
RUN apt-get update && apt-get install -y --no-install-recommends \
      blender python3-numpy \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY terrain_engine ./terrain_engine
COPY service ./service
ENV BLENDER_PATH=/usr/bin/blender
ENV SERVICE_DIR=/data
# S3_* 미설정 → service.blobstore.make_blobstore가 FilesystemBlobStore(/data) 선택(데모).
CMD ["uvicorn", "service.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
