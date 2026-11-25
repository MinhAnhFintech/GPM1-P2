"""Bộ ghi thô (GD 0): ghi nguyên văn bản tin WebSocket SSI ra data/raw/<ngày>/<loại>.jsonl.

python -m scripts.run_recorder        # chạy trực tiếp, Ctrl+C để dừng
docker compose up -d recorder         # chạy nền, tự khởi động lại

Chạy liên tục 24/7 cũng được: ngoài giờ giao dịch chỉ có heartbeat. Không cần DB.
"""
import asyncio
import logging
import signal

from src.core.config import get_settings
from src.core.log import setup_logging
from src.modules.recorder.raw import RawRecorder
from src.ssi.client import SSIClient
from src.ssi.stream import MarketStream

log = logging.getLogger("recorder")


async def run() -> None:
    settings = get_settings()
    client = SSIClient(settings)
    recorder = RawRecorder(settings.raw_dir)

    def on_event(kind: str, detail: str) -> None:
        if kind != "heartbeat":
            log.info("%s %s", kind, detail)
        recorder.event(kind, detail)

    stream = MarketStream(settings.ssi_stream_url, settings.ssi_user_agent, list(settings.recorder_topics),
                          client.access_token, client.token_expires_at, on_event)
    log.info("Ghi %s vào %s", ", ".join(settings.recorder_topics), settings.raw_dir)
    try:  # docker stop gửi SIGTERM: huỷ task để khối finally ghi sự kiện "stopped" (Windows không hỗ trợ, bỏ qua)
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    except (NotImplementedError, RuntimeError):
        pass
    try:
        async for msg in stream.messages():
            recorder.write(msg)
    finally:
        recorder.close()
        client.close()


def main() -> None:
    setup_logging(get_settings().log_level)
    try:
        asyncio.run(run())
    except (KeyboardInterrupt, asyncio.CancelledError):
        log.info("Dừng bộ ghi")


if __name__ == "__main__":
    main()
