cat > src/bot/main.py <<'EOF'
"""Điểm khởi chạy bot 5G MATTER."""

import asyncio
import logging
import sys
import time

from telegram import BotCommand, MessageEntity
from telegram.error import Conflict, NetworkError, TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from . import handlers
from ..config import BOT_NAME, get_token

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

READY_MARKER = "BOT_DA_SAN_SANG"

MAX_NETWORK_RETRIES = 10
NETWORK_RETRY_BASE = 5
MAX_RETRY_DELAY = 60

BOT_COMMANDS = [
    BotCommand("start", "Mở menu chính"),
    BotCommand("goi", "Gói nền 4G/5G"),
    BotCommand("sni", "Đổi SNI"),
    BotCommand("thueid", "Thuê ID Shadowrocket"),
    BotCommand("hotro", "Liên hệ hỗ trợ"),
    BotCommand("huongdan", "Hướng dẫn sử dụng"),
    BotCommand("id", "Xem ID Telegram của bạn"),
    BotCommand("ping", "Kiểm tra bot"),
]


async def post_init(application):
    try:
        await application.bot.set_my_commands(BOT_COMMANDS)
    except TelegramError as error:
        logger.warning("Không đặt được danh sách lệnh: %s", error)
    logger.info("%s %s", READY_MARKER, BOT_NAME)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error(
        "Lỗi khi xử lý update %s: %s",
        getattr(update, "update_id", "?"),
        context.error,
        exc_info=context.error,
    )


def register_handlers(app):
    app.add_handler(CommandHandler(["start", "menu"], handlers.start))
    app.add_handler(CommandHandler(["hdsd", "huongdan", "help"], handlers.hdsd))
    app.add_handler(CommandHandler("id", handlers.user_id))
    app.add_handler(CommandHandler("ping", handlers.ping))
    app.add_handler(CommandHandler(["goi", "gonen"], handlers.goi))
    app.add_handler(CommandHandler(["sni", "vpn"], handlers.sni))
    app.add_handler(CommandHandler("thueid", handlers.thueid))
    app.add_handler(CommandHandler(["hotro", "support"], handlers.hotro))
    app.add_handler(CommandHandler("restart", handlers.restart))
    app.add_handler(
        MessageHandler(filters.Entity(MessageEntity.CUSTOM_EMOJI), handlers.emoji_ids),
        group=-1,
    )
    app.add_handler(CallbackQueryHandler(handlers.button_handler))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.auto_reply)
    )
    app.add_error_handler(error_handler)


def build_application():
    app = Application.builder().token(get_token()).concurrent_updates(True).post_init(post_init).build()
    register_handlers(app)
    return app


def main():
    try:
        app = build_application()
    except RuntimeError as error:
        print(f"Lỗi cấu hình: {error}", file=sys.stderr)
        sys.exit(1)

    logger.info("%s BOT đang khởi động...", BOT_NAME)

    attempt = 0
    while True:
        handlers.START_TIME = time.time()
        asyncio.set_event_loop(asyncio.new_event_loop())
        try:
            app.run_polling(
                bootstrap_retries=0,
                drop_pending_updates=False,
                allowed_updates=["message", "callback_query"],
            )
            logger.info("Bot đã dừng.")
            break

        except Conflict:
            logger.error(
                "Conflict: bot đang chạy ở nơi khác với cùng token. "
                "Hãy tắt instance cũ rồi thử lại."
            )
            sys.exit(1)

        except NetworkError as error:
            attempt += 1
            if attempt > MAX_NETWORK_RETRIES:
                logger.error("Lỗi mạng %d lần liên tiếp, dừng thử lại: %s", attempt, error)
                sys.exit(1)
            delay = min(MAX_RETRY_DELAY, NETWORK_RETRY_BASE * attempt)
            logger.warning("Lỗi mạng (lần %d): %s - thử lại sau %ds", attempt, error, delay)
            time.sleep(delay)
            app = build_application()

        except TelegramError as error:
            logger.error("Lỗi Telegram: %s", error)
            sys.exit(1)


if __name__ == "__main__":
    main()

