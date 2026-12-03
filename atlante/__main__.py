"""Command line: python -m atlante <stage> [work_id ...]"""
import importlib
import sys

STAGES = ["acquire", "extract", "segment", "features", "embed", "reduce", "project", "validate", "compare", "coverage", "export"]

def main(argv: list[str]) -> None:
    if not argv or argv[0] not in STAGES + ["all"]:
        print("usage: python -m atlante {%s|all} [work_id ...]" % "|".join(STAGES))
        sys.exit(2)
    stages = STAGES if argv[0] == "all" else [argv[0]]
    only = argv[1:] or None
    for s in stages:
        mod = importlib.import_module(f"atlante.{s}")
        print(f"=== {s} ===", flush=True)
        mod.run(only) if only is not None else mod.run()

if __name__ == "__main__":
    main(sys.argv[1:])
