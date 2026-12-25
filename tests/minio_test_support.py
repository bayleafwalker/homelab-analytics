from __future__ import annotations

import os
import shutil
import subprocess
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import boto3
import pytest
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

# MinIO no longer publishes community images (quay.io returns 401, Docker Hub
# has none), so the S3 integration tests run against moto's S3-compatible
# server. It accepts any credentials and serves path-style requests on 5000.
# To check a real S3 server instead, start it and set
# HOMELAB_ANALYTICS_TEST_S3_ENDPOINT_URL, _ACCESS_KEY_ID and _SECRET_ACCESS_KEY.
S3_TEST_IMAGE = "docker.io/motoserver/moto:5.1.14"


@dataclass(frozen=True)
class MinioConnectionInfo:
    endpoint_url: str
    access_key_id: str
    secret_access_key: str
    region_name: str
    bucket: str


def docker_is_available() -> bool:
    if shutil.which("docker") is None:
        return False
    completed = subprocess.run(
        ["docker", "info"],
        check=False,
        capture_output=True,
        text=True,
    )
    return completed.returncode == 0


def _container_host_port(container_name: str, container_port: str) -> int:
    completed = subprocess.run(
        [
            "docker",
            "inspect",
            "-f",
            "{{(index (index .NetworkSettings.Ports \"" + container_port + "\") 0).HostPort}}",
            container_name,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return int(completed.stdout.strip())


def _wait_for_minio(connection_info: MinioConnectionInfo, *, timeout_seconds: float = 30.0) -> None:
    client = boto3.client(
        "s3",
        endpoint_url=connection_info.endpoint_url,
        region_name=connection_info.region_name,
        aws_access_key_id=connection_info.access_key_id,
        aws_secret_access_key=connection_info.secret_access_key,
        config=Config(s3={"addressing_style": "path"}),
    )
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            client.list_buckets()
            return
        except (BotoCoreError, ClientError):
            time.sleep(0.5)
    raise TimeoutError("Timed out waiting for the S3 test container.")


@contextmanager
def running_minio_container() -> Iterator[MinioConnectionInfo]:
    external = os.environ.get("HOMELAB_ANALYTICS_TEST_S3_ENDPOINT_URL")
    if external:
        yield MinioConnectionInfo(
            endpoint_url=external,
            access_key_id=os.environ["HOMELAB_ANALYTICS_TEST_S3_ACCESS_KEY_ID"],
            secret_access_key=os.environ["HOMELAB_ANALYTICS_TEST_S3_SECRET_ACCESS_KEY"],
            region_name="us-east-1",
            bucket="landing",
        )
        return
    if not docker_is_available():
        pytest.skip("Docker is required for MinIO adapter integration tests.")

    container_name = f"homelab-analytics-minio-{uuid.uuid4().hex[:8]}"
    access_key_id = "minioadmin"
    secret_access_key = "minioadmin"
    region_name = "us-east-1"
    bucket = "landing"
    subprocess.run(
        [
            "docker",
            "run",
            "--detach",
            "--name",
            container_name,
            "--publish",
            "127.0.0.1::5000",
            S3_TEST_IMAGE,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        host_port = _container_host_port(container_name, "5000/tcp")
        connection_info = MinioConnectionInfo(
            endpoint_url=f"http://127.0.0.1:{host_port}",
            access_key_id=access_key_id,
            secret_access_key=secret_access_key,
            region_name=region_name,
            bucket=bucket,
        )
        _wait_for_minio(connection_info)
        yield connection_info
    finally:
        subprocess.run(
            ["docker", "rm", "-f", container_name],
            check=False,
            capture_output=True,
            text=True,
        )
