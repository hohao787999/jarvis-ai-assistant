import argparse
import sys
from brain.agent import run_agent
from brain.llm import load_settings
from memory.database import initialize_database
from logger import configure_logging, logger
from security.console import confirm_action

def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Jarvis local assistant")
    parser.add_argument("--voice", action="store_true", help="Nhấn Enter để bắt đầu mỗi lượt nói")
    args = parser.parse_args()
    configure_logging()
    try:
        settings = load_settings()
        initialize_database()
    except Exception as exc:
        print(f"Không thể khởi động: {exc}")
        return 1
    name = settings.get("assistant_name", "Jarvis")
    print(f"{name} đã khởi động. Gõ exit/thoát để dừng; Ctrl+C dừng tác vụ đang chạy.")
    logger.info("assistant started voice=%s", args.voice)
    if args.voice:
        try:
            from voice.pipeline import VoicePipeline
            pipeline = VoicePipeline(settings.get("voice", {}))
        except Exception as exc:
            print(f"Không thể khởi động giọng nói: {exc}. Tiếp tục bằng văn bản.")
            args.voice = False
    try:
        while True:
            if args.voice:
                command = input("\nEnter để nói; gõ text để chuyển sang văn bản; exit để thoát: ").strip().lower()
                if command in {"exit", "thoát", "quit"}:
                    break
                if command == "text":
                    args.voice = False
                    continue
                if command:
                    continue
                result = pipeline.run_turn(confirm=confirm_action)
                if not result.get("success"):
                    print(result.get("response", result.get("error", "Lượt nói không thành công.")))
                continue
            user_input = input("\nBạn: ").strip()
            if user_input.lower() in {"exit", "quit", "thoát"}:
                break
            if user_input:
                result = run_agent(user_input, confirm=confirm_action)
                print(f"{name}: {result.get('response')}")
    except (KeyboardInterrupt, EOFError):
        print("\nĐã dừng theo yêu cầu.")
    finally:
        logger.info("assistant stopped")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
