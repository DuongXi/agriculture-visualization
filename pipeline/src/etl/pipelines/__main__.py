"""Run with: python -m etl.pipelines <batch|stream|warehouse|bootstrap|stream-health>."""
import argparse
import logging


def main():
    parser = argparse.ArgumentParser(description="Run a stage of the synthetic rice ETL reference.")
    parser.add_argument("job", choices=["bootstrap", "batch", "stream", "stream-health", "warehouse"])
    parser.add_argument("--input", help="Local CSV path for the batch source contract")
    args = parser.parse_args()
    if args.input and args.job != "batch":
        parser.error("--input is supported only for batch")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.job == "batch":
        from etl.pipelines.batch import run_batch

        run_batch(args.input)
    elif args.job == "stream":
        from etl.pipelines.streaming import run_stream

        run_stream()
    elif args.job == "warehouse":
        from etl.pipelines.warehouse import run_warehouse

        run_warehouse()
    elif args.job == "bootstrap":
        from src.main import bootstrap

        bootstrap()
    else:
        from etl.pipelines.streaming import stream_health

        stream_health()


if __name__ == "__main__":
    main()
