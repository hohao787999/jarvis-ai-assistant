import psutil


def get_cpu_usage():
    """
    Lấy phần trăm CPU đang được sử dụng.
    """

    try:
        cpu_percent = psutil.cpu_percent(interval=1)

        return {
            "success": True,
            "cpu_percent": cpu_percent
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_ram_usage():
    """
    Lấy thông tin RAM hiện tại.
    """

    try:
        ram = psutil.virtual_memory()

        total_gb = ram.total / (1024 ** 3)
        used_gb = ram.used / (1024 ** 3)
        available_gb = ram.available / (1024 ** 3)

        return {
            "success": True,
            "total_gb": round(total_gb, 2),
            "used_gb": round(used_gb, 2),
            "available_gb": round(available_gb, 2),
            "percent": ram.percent
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_disk_usage(path="C:\\"):
    """
    Lấy dung lượng ổ đĩa.
    Mặc định kiểm tra ổ C.
    """

    try:
        disk = psutil.disk_usage(path)

        total_gb = disk.total / (1024 ** 3)
        used_gb = disk.used / (1024 ** 3)
        free_gb = disk.free / (1024 ** 3)

        return {
            "success": True,
            "path": path,
            "total_gb": round(total_gb, 2),
            "used_gb": round(used_gb, 2),
            "free_gb": round(free_gb, 2),
            "percent": disk.percent
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_running_processes(limit=30):
    """
    Lấy danh sách process đang chạy.

    limit:
        Số lượng process tối đa trả về.

    Danh sách được sắp xếp theo mức dùng RAM.
    """

    try:
        limit = int(limit)

        if limit < 1:
            limit = 1

        if limit > 100:
            limit = 100

    except (TypeError, ValueError):
        return {
            "success": False,
            "error": "limit phải là số nguyên."
        }

    processes = []

    try:
        for process in psutil.process_iter(
            attrs=[
                "pid",
                "name",
                "username",
                "memory_percent"
            ]
        ):
            try:
                info = process.info

                processes.append({
                    "pid": info.get("pid"),
                    "name": info.get("name"),
                    "username": info.get("username"),
                    "memory_percent": round(
                        info.get("memory_percent") or 0,
                        2
                    )
                })

            except (
                psutil.NoSuchProcess,
                psutil.AccessDenied,
                psutil.ZombieProcess
            ):
                continue

        processes.sort(
            key=lambda process: process["memory_percent"],
            reverse=True
        )

        return {
            "success": True,
            "total_found": len(processes),
            "returned": min(limit, len(processes)),
            "processes": processes[:limit]
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


if __name__ == "__main__":
    print("CPU:")
    print(get_cpu_usage())

    print("\nRAM:")
    print(get_ram_usage())

    print("\nDISK:")
    print(get_disk_usage())

    print("\nPROCESSES:")
    print(get_running_processes(10))