from pathlib import Path

from riskbench.analysis.metrics import build_table


def write_table(run_root, output):
    table = build_table(run_root)
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(destination, index=False)
    return table


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Build one metrics row per completed match.")
    parser.add_argument("run_root")
    parser.add_argument("output")
    args = parser.parse_args()
    table = write_table(args.run_root, args.output)
    print(f"wrote {len(table)} rows to {args.output}")


if __name__ == "__main__":
    main()
