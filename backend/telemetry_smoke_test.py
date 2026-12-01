from __future__ import annotations

import logging
import time

from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import (
    OTLPMetricExporter,
)
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.resources import Resource

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger("telemetry-smoke-test")


def main() -> None:

    resource = Resource.create(
        {
            "service.name": "supplychainiq-diagnostics",
            "deployment.environment": "development",
        }
    )

    exporter = OTLPMetricExporter(
        endpoint="http://127.0.0.1:4317",
        insecure=True,
        timeout=10,
    )

    reader = PeriodicExportingMetricReader(
        exporter,
        export_interval_millis=5000,
    )

    provider = MeterProvider(
        resource=resource,
        metric_readers=[reader],
    )

    meter = provider.get_meter("supplychainiq.diagnostics")

    counter = meter.create_counter(
        name="supplychainiq.diagnostic.smoke",
        description="Temporary telemetry connectivity test",
        unit="1",
    )

    try:

        logger.info("Starting OpenTelemetry diagnostic")

        for index in range(10):

            counter.add(1)

            logger.info(
                "Recorded diagnostic event %s",
                index + 1,
            )

            time.sleep(3)

        flushed = provider.force_flush(timeout_millis=15000)

        logger.info(
            "Force flush result: %s",
            flushed,
        )

        logger.info("Allowing Prometheus scrape interval")

        time.sleep(30)

    finally:

        provider.shutdown()

        logger.info("Diagnostic completed")


if __name__ == "__main__":
    main()
