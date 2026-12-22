"""
بررسی روزانه تولدها و ارسال پیام تبریک برای مالک و کاربران مجاز.
از APScheduler با منطقه زمانی Asia/Tehran استفاده می‌شود.
"""
import logging
import os
from html import escape
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from telegram.ext import Application

import jdatetime

from database import (
    birthday_alert_sent,
    get_admin_ids,
    get_people_birthday_today,
    mark_birthday_alert_sent,
)

logger = logging.getLogger(__name__)

TEHRAN_TZ = ZoneInfo("Asia/Tehran")
CHECK_TIME = time(hour=8, minute=0, tzinfo=TEHRAN_TZ)  # هر روز ساعت ۸ صبح تهران


def build_birthday_message(people) -> str:
    if not people:
        return ""
    if len(people) == 1:
        p = people[0]
        return (
            f"🎂 امروز تولد <b>{escape(str(p['name']))}</b> است!\n"
            f"تاریخ تولد: {p['day']}/{p['month']}/{p['year']} (شمسی)\n\n"
            "یادت نره پیام تبریک بذاری 🎁"
        )
    lines = [f"🎂 امروز تولد <b>{len(people)} نفر</b> است! ✨\n"]
    for p in people:
        lines.append(
            f"• {escape(str(p['name']))} — {p['day']}/{p['month']}/{p['year']} (شمسی)"
        )
    lines.append("\nیادت نره به همه پیام تبریک بفرستی 🎁")
    return "\n".join(lines)


class BirthdayScheduler:
    def __init__(self, application: Application):
        self.application = application
        self.job = None

    def start(self) -> None:
        jq = self.application.job_queue
        if jq is None:
            logger.error("JobQueue فعال نیست. بررسی تولدها غیرفعال می‌ماند.")
            return
        self.job = jq.run_daily(
            self._check_birthdays,
            time=CHECK_TIME,
            name="daily_birthday_check",
        )
        logger.info("بررسی تولدها هر روز ساعت ۰۸:۰۰ آسيا/تهران برنامه‌ریزی شد.")
        now = datetime.now(TEHRAN_TZ)
        if now.time().replace(tzinfo=None) >= CHECK_TIME.replace(tzinfo=None):
            # The server may have been offline at 08:00. Run a one-time catch-up
            # after the application starts; the persistent date record prevents
            # duplicate alerts if the process is restarted later the same day.
            jq.run_once(
                self._check_birthdays,
                when=timedelta(seconds=1),
                name="birthday_startup_catchup",
            )
            logger.info("سرور بعد از ساعت ۰۸:۰۰ بالا آمده؛ بررسی جبرانی برنامه‌ریزی شد.")

    async def stop(self) -> None:
        if self.job:
            self.job.schedule_removal()

    async def _check_birthdays(self, context) -> None:
        """کارjob که هر روز اجرا می‌شود."""
        now = datetime.now(TEHRAN_TZ)
        alert_date = now.date().isoformat()
        if birthday_alert_sent(alert_date):
            logger.info("اعلان تولد امروز قبلاً ارسال شده است؛ دوباره ارسال نمی‌شود.")
            return

        today = jdatetime.date.fromgregorian(date=now.date())
        people = get_people_birthday_today(today.day, today.month)
        if not people:
            logger.info(f"هیچ تولدی برای امروز ({today}) پیدا نشد.")
            mark_birthday_alert_sent(alert_date)
            return

        try:
            owner_id = int(os.getenv("OWNER_ID", "0"))
        except ValueError:
            logger.exception("OWNER_ID معتبر نیست؛ اعلان تولد ارسال نشد.")
            return
        admin_ids = get_admin_ids(owner_id)
        if not admin_ids:
            logger.warning("هیچ مدیری برای دریافت اعلان پیدا نشد.")
            return

        message = build_birthday_message(people)
        sent = 0
        for admin_id in admin_ids:
            try:
                await self.application.bot.send_message(
                    chat_id=admin_id,
                    text=message,
                    parse_mode="HTML",
                )
                sent += 1
            except Exception:
                logger.exception(
                    "ارسال اعلان تولد به مدیر %s ناموفق بود.", admin_id
                )
        logger.info(
            "اعلان تولد برای %s نفر به %s از %s مدیر ارسال شد.",
            len(people), sent, len(admin_ids),
        )
        if sent:
            mark_birthday_alert_sent(alert_date)
