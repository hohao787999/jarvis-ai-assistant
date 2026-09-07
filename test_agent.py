"""Manual diagnostic; run explicitly, never during automated discovery."""

def main():
    from brain.agent import run_agent


    TESTS = [
        "RAM đang dùng bao nhiêu?",
        "Mở Chrome",
        "Tìm file test.jpg",
        "Âm lượng hiện tại bao nhiêu?",
        "Đặt âm lượng thành 40%",
        "Cho tôi xem 5 chương trình đang chạy",
        "Chạy PowerShell với lệnh whoami"
    ]


    for text in TESTS:

        print()
        print("=" * 70)
        print("USER:")
        print(text)

        result = run_agent(text)

        print("TOOL:")
        print(result.get("tool"))

        print("ARGUMENTS:")
        print(result.get("arguments"))

        print("RESPONSE:")
        print(result.get("response"))

if __name__ == "__main__":
    main()
