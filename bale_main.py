"""Entry point for running the existing birthday bot on Bale."""

import logging
import os
import sys

from dotenv import load_dotenv

load_dotenv()

from bot import build_application
from birthday_scheduler import BirthdayScheduler


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


BALE_API_BASE_URL = os.getenv("BALE_API_BASE_URL", "https://tapi.bale.ai/bot")
BALE_FILE_BASE_URL = os.getenv(
    "BALE_FILE_BASE_URL", "https://tapi.bale.ai/file/bot"
)


def main() -> None:
    token = os.getenv("BALE_BOT_TOKEN") or os.getenv("BOT_TOKEN")
    owner_id = os.getenv("OWNER_ID", "").strip()
    if not token or token.startswith("123456789:") or token == "your_bale_bot_token_here":
        raise RuntimeError(
            "BALE_BOT_TOKEN تنظیم نشده یا هنوز مقدار نمونه است. "
            "توکن بازو را در فایل .env یا متغیرهای محیطی قرار دهید."
        )
    if not owner_id.isdigit() or int(owner_id) <= 0:
        raise RuntimeError("OWNER_ID باید یک شناسه عددی معتبر باشد.")

    application = build_application(
        token,
        base_url=BALE_API_BASE_URL,
        base_file_url=BALE_FILE_BASE_URL,
    )
    BirthdayScheduler(application).start()
    logger.info("بازو در حال اجرا است...")
    application.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("بازو متوقف شد.")
    except Exception:
        logger.exception("اجرای بازو با خطا متوقف شد.")
        sys.exit(1)
