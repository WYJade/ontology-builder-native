from __future__ import annotations

import argparse
import json

from studio_sync_common import collect_resource_files, selected_resources_from_files, workdir_upload_name


def main() -> int:
    parser = argparse.ArgumentParser(description="Plan local resource files before uploading to Studio Resource Library.")
    parser.add_argument("--path", action="append", dest="paths", default=[], help="Local file or directory path. Repeatable.")
    parser.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    parser.add_argument("--workdir", default=".")
    args = parser.parse_args()

    try:
        files = collect_resource_files(args.paths, workdir=args.workdir)
        result = {
            "ok": True,
            "workdir": args.workdir,
            "workdir_name": workdir_upload_name(args.workdir),
            "total_files": len(files),
            "total_size": sum(int(item.get("size") or 0) for item in files),
            "selected_resources": selected_resources_from_files(files),
            "files": files,
            "requires_confirmation": True,
        }
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
