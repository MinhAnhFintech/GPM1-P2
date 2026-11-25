"""Kiểm tra nhanh kết nối SSI. Không in token ra màn hình.

python -m scripts.check_ssi            # chỉ xin token
python -m scripts.check_ssi --ws 20    # xin token rồi nghe WebSocket 20 giây (topic trong RECORDER_TOPICS)
"""
import argparse
import asyncio
import json
import time
from datetime import datetime

from src.core.config import VN_TZ, get_settings
from src.core.log import setup_logging
from src.ssi.client import SSIClient
from src.ssi.stream import MarketStream


async def listen(client: SSIClient, seconds: float, topics: list[str]) -> int:
    settings = get_settings()

    def on_event(kind: str, detail: str) -> None:
        if kind != "heartbeat":
            print(f"  [{kind}] {detail}")

    stream = MarketStream(settings.ssi_stream_url, settings.ssi_user_agent, topics,
                          client.access_token, client.token_expires_at, on_event)
    count = 0
    try:
        async with asyncio.timeout(seconds):
            async for msg in stream.messages():
                count += 1
                if count <= 5:
                    print("  " + json.dumps(msg, ensure_ascii=False)[:300])
    except TimeoutError:
        pass
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ws", type=float, default=0, help="số giây nghe WebSocket (0 = bỏ qua)")
    parser.add_argument("--topics", help="danh sách topic, phân cách bằng dấu phẩy (mặc định RECORDER_TOPICS)")
    args = parser.parse_args()

    settings = get_settings()
    setup_logging("WARNING")
    with SSIClient(settings) as client:
        client.access_token()
        expires = client.token_expires_at()
        print(f"Token OK, hết hạn {datetime.fromtimestamp(expires, VN_TZ):%Y-%m-%d %H:%M:%S} "
              f"(còn {expires - time.time():.0f} giây)")
        if args.ws > 0:
            topics = [t.strip() for t in args.topics.split(",")] if args.topics else list(settings.recorder_topics)
            print(f"Nghe WebSocket {args.ws:.0f} giây: {', '.join(topics)}")
            count = asyncio.run(listen(client, args.ws, topics))
            print(f"Nhận {count} bản tin dữ liệu")


if __name__ == "__main__":
    main()
