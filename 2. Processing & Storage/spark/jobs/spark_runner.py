#!/usr/bin/env python3
"""
CampusFlow — Spark Job Submission Daemon
Lightweight HTTP Service running inside spark-master container.
Allows Airflow (and other platform orchestrators) to trigger real PySpark
Delta Lake transformations without requiring a Docker socket inside Airflow.

Endpoints:
- GET  /health   -> Health check (HTTP 200)
- POST /submit   -> Runs ingest_to_bronze, transform_to_silver, and load_silver_to_warehouse
"""

import json
import logging
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [SparkRunner] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("SparkRunner")

HOST = "0.0.0.0"
PORT = 5050
SPARK_MASTER_URL = os.getenv("SPARK_MASTER_URL", "spark://spark-master:7077")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")


def run_spark_command(cmd_args: list) -> tuple:
    """Execute a spark-submit command and capture output."""
    logger.info("Executing: %s", " ".join(cmd_args))
    proc = subprocess.run(
        cmd_args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    logger.info("Exit code: %d", proc.returncode)
    return proc.returncode, proc.stdout


class SparkRunnerHandler(BaseHTTPRequestHandler):
    """HTTP Request Handler for Spark Job Execution."""

    def _send_json(self, status_code: int, data: dict):
        body = json.dumps(data, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._send_json(200, {
                "status": "healthy",
                "service": "spark-job-runner",
                "spark_master": SPARK_MASTER_URL,
            })
        else:
            self._send_json(404, {"error": "Not Found", "path": self.path})

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/submit":
            self._send_json(404, {"error": "Endpoint not found"})
            return

        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)

        try:
            payload = json.loads(post_data.decode("utf-8")) if post_data else {}
        except Exception as e:
            self._send_json(400, {"error": f"Invalid JSON payload: {e}"})
            return

        batch_id = payload.get("batch_id")
        input_path = payload.get("input_path")
        bronze_path = payload.get("bronze_path") or "s3a://campusflow/delta/bronze_canteen_transactions"
        silver_path = payload.get("silver_path") or "s3a://campusflow/delta/silver_canteen_transactions"
        target_table = payload.get("target_table") or "staging.stg_canteen_transactions"
        db_host = payload.get("db_host") or POSTGRES_HOST
        db_name = payload.get("db_name") or "warehouse_db"
        reset_staging = bool(payload.get("reset_staging", False))

        if not batch_id or not input_path:
            self._send_json(400, {
                "error": "Missing required fields: 'batch_id' and 'input_path' are required",
            })
            return

        if reset_staging and db_name == "warehouse_db":
            self._send_json(400, {
                "error": "Refusing reset_staging=true against production database 'warehouse_db'",
            })
            return

        logger.info(
            "Received execution request for batch_id=%s, input=%s, bronze=%s, silver=%s, db=%s",
            batch_id, input_path, bronze_path, silver_path, db_name,
        )

        steps_executed = []

        # -------------------------------------------------------------
        # Step 1: Ingest to Bronze
        # -------------------------------------------------------------
        bronze_cmd = [
            "/opt/spark/bin/spark-submit",
            "--master", SPARK_MASTER_URL,
            "/opt/spark/jobs/ingest_to_bronze.py",
            "--input", input_path,
            "--batch-id", batch_id,
            "--output-path", bronze_path,
        ]
        rc_bronze, out_bronze = run_spark_command(bronze_cmd)
        steps_executed.append({
            "step": "ingest_to_bronze",
            "returncode": rc_bronze,
            "output_tail": "\n".join(out_bronze.strip().splitlines()[-25:]) if out_bronze else "",
        })
        if rc_bronze != 0:
            logger.error("Bronze ingestion failed:\n%s", out_bronze)
            self._send_json(500, {
                "status": "FAILED",
                "failed_step": "ingest_to_bronze",
                "batch_id": batch_id,
                "error": out_bronze,
                "steps": steps_executed,
            })
            return

        # -------------------------------------------------------------
        # Step 2: Transform to Silver
        # -------------------------------------------------------------
        silver_cmd = [
            "/opt/spark/bin/spark-submit",
            "--master", SPARK_MASTER_URL,
            "/opt/spark/jobs/transform_to_silver.py",
            "--bronze-path", bronze_path,
            "--silver-path", silver_path,
        ]
        rc_silver, out_silver = run_spark_command(silver_cmd)
        steps_executed.append({
            "step": "transform_to_silver",
            "returncode": rc_silver,
            "output_tail": "\n".join(out_silver.strip().splitlines()[-25:]) if out_silver else "",
        })
        if rc_silver != 0:
            logger.error("Silver transformation failed:\n%s", out_silver)
            self._send_json(500, {
                "status": "FAILED",
                "failed_step": "transform_to_silver",
                "batch_id": batch_id,
                "error": out_silver,
                "steps": steps_executed,
            })
            return

        # -------------------------------------------------------------
        # Step 3: Load Silver to PostgreSQL Warehouse Staging
        # -------------------------------------------------------------
        warehouse_cmd = [
            "/opt/spark/bin/spark-submit",
            "--master", SPARK_MASTER_URL,
            "--packages", "io.delta:delta-spark_2.12:3.1.0,org.apache.hadoop:hadoop-aws:3.3.4,org.postgresql:postgresql:42.6.0",
            "/opt/spark/jobs/load_silver_to_warehouse.py",
            "--silver-path", silver_path,
            "--target-table", target_table,
            "--db-host", db_host,
            "--db-name", db_name,
            "--temp-suffix", batch_id,
        ]
        if reset_staging:
            warehouse_cmd.append("--reset-staging")
        rc_wh, out_wh = run_spark_command(warehouse_cmd)
        steps_executed.append({
            "step": "load_silver_to_warehouse",
            "returncode": rc_wh,
            "output_tail": "\n".join(out_wh.strip().splitlines()[-25:]) if out_wh else "",
        })
        if rc_wh != 0:
            logger.error("Load to warehouse failed:\n%s", out_wh)
            self._send_json(500, {
                "status": "FAILED",
                "failed_step": "load_silver_to_warehouse",
                "batch_id": batch_id,
                "error": out_wh,
                "steps": steps_executed,
            })
            return

        logger.info("All 3 Spark jobs completed successfully for batch_id=%s", batch_id)
        self._send_json(200, {
            "status": "SUCCESS",
            "batch_id": batch_id,
            "bronze_path": bronze_path,
            "silver_path": silver_path,
            "db_name": db_name,
            "target_table": target_table,
            "message": "PySpark Bronze, Silver, and Warehouse loader jobs completed successfully.",
            "steps": steps_executed,
        })

    def log_message(self, format, *args):
        # Override standard log message to use custom logger
        logger.info("%s - - [%s] %s", self.client_address[0], self.log_date_time_string(), format % args)


def main():
    server_address = (HOST, PORT)
    httpd = HTTPServer(server_address, SparkRunnerHandler)
    logger.info("Starting Spark Job Runner daemon on %s:%d...", HOST, PORT)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        logger.info("Spark Job Runner stopped.")


if __name__ == "__main__":
    main()
