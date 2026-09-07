import os
from pathlib import Path


ALLOWED_DIRECTORIES = [
    os.path.expanduser("~/Desktop"),
    os.path.expanduser("~/Documents"),
    os.path.expanduser("~/Downloads")
]


def search_file(query, max_results=20):
    try:
        if not isinstance(query, str) or not query.strip():
            return {"success": False, "error": "Tên tìm kiếm không được rỗng."}
        if type(max_results) is not int or not 1 <= max_results <= 100:
            return {"success": False, "error": "max_results phải từ 1 đến 100."}
        query = query.strip().lower()

        results = []

        for base_directory in ALLOWED_DIRECTORIES:

            if not os.path.isdir(base_directory):
                continue

            for root, dirs, files in os.walk(base_directory):

                base = Path(base_directory).resolve()
                dirs[:] = [d for d in dirs if Path(root, d).resolve().is_relative_to(base)]

                for filename in files:

                    if query in filename.lower():

                        full_path = os.path.join(
                            root,
                            filename
                        )
                        if not Path(full_path).resolve().is_relative_to(base):
                            continue

                        results.append({
                            "name": filename,
                            "path": full_path
                        })

                        if len(results) >= max_results:
                            return {
                                "success": True,
                                "results": results
                            }

        return {
            "success": True,
            "results": results
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
