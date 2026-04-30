from __future__ import annotations

import argparse
import json
from pathlib import Path

from studio_sync_common import file_info


def main() -> int:
    parser = argparse.ArgumentParser(description="Plan local files for Ontology Studio sync.")
    parser.add_argument("--import-file", required=True, help="Local ontology-studio import JSON path.")
    parser.add_argument("--skip-hash", action="store_true")
    args = parser.parse_args()

    result: dict = {
        "ok": True,
        "import_file": None,
        "requires_confirmation": True,
    }

    if args.import_file:
        import_path = Path(args.import_file).expanduser().resolve()
        if not import_path.is_file():
            result["ok"] = False
            result["error"] = f"Import file not found: {import_path}"
            print(json.dumps(result, ensure_ascii=False))
            return 1
        result["import_file"] = file_info(import_path, include_hash=not args.skip_hash)

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
