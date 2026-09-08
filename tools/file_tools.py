from security.file_access import DEFAULT_DIRECTORIES, allowed_roots
from memory.file_index import search_index, walk_metadata

# Compatibility for manual overrides and existing tests.
ALLOWED_DIRECTORIES = list(DEFAULT_DIRECTORIES)


def search_file(query, max_results=20):
    try:
        if not isinstance(query, str) or not query.strip():
            return {"success": False, "error": "Tên tìm kiếm không được rỗng."}
        if type(max_results) is not int or not 1 <= max_results <= 100:
            return {"success": False, "error": "max_results phải từ 1 đến 100."}
        roots = allowed_roots(ALLOWED_DIRECTORIES)
        indexed = search_index(query.strip(), max_results, roots)
        if indexed is not None:
            return indexed
        matches = []
        for path, name, key, extension, size, modified_ns in walk_metadata(roots):
            if query.strip().casefold() in key:
                matches.append({"path": path, "name": name, "extension": extension,
                                "size": size, "modified_ns": modified_ns})
                if len(matches) >= max_results:
                    break
        return {"success": True, "results": matches, "source": "scan"}
    except Exception as exc:
        return {"success": False, "error": f"Không tìm được file: {exc}"}
