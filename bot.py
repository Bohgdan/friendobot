import asyncio
import json
import logging
import os

from anthropic import AsyncAnthropic
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command

import memory
from prompts import MENTOR_SYSTEM, UPDATE_PROFILE_SYSTEM

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
ALLOWED_USER_ID = int(os.getenv("ALLOWED_USER_ID", "0"))

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
client = AsyncAnthropic(api_key=ANTHROPIC_API_KEY)

CONVERSATION_MODEL = "claude-sonnet-4-5"   # для диалога
PROFILE_MODEL = "claude-haiku-4-5-20251001" # для обновления профиля (дешевле в ~10x)


async def chat_with_mentor(user_message: str) -> str:
    profile = memory.get_profile()
    recent = memory.get_recent_messages(limit=8)

    system = MENTOR_SYSTEM.format(
        profile=json.dumps(profile, ensure_ascii=False, indent=2)
    )

    messages = recent + [{"role": "user", "content": user_message}]

    response = await client.messages.create(
        model=CONVERSATION_MODEL,
        max_tokens=1000,
        system=system,
        messages=messages,
    )
    return response.content[0].text


async def update_profile_in_background(conversation: list[dict]):
    """Обновляет профиль через Haiku — дёшево и асинхронно."""
    profile = memory.get_profile()
    conv_text = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in conversation)

    system = UPDATE_PROFILE_SYSTEM.format(
        profile=json.dumps(profile, ensure_ascii=False, indent=2),
        conversation=conv_text,
    )

    try:
        response = await client.messages.create(
            model=PROFILE_MODEL,
            max_tokens=1500,
            system=system,
            messages=[{"role": "user", "content": "Обнови профиль."}],
        )
        raw = response.content[0].text.strip().strip("```json").strip("```").strip()
        new_profile = json.loads(raw)
        memory.save_profile(new_profile)
        logger.info("✅ Профиль обновлён")
    except Exception as e:
        logger.error(f"❌ Ошибка обновления профиля: {e}")


def is_allowed(message: Message) -> bool:
    return message.from_user.id == ALLOWED_USER_ID


@dp.message(Command("start"))
async def cmd_start(message: Message):
    if not is_allowed(message):
        return
    await message.answer(
        "👋 Привет! Я твой личный наставник на базе Claude.\n\n"
        "Я помню всё о тебе, слежу за твоими целями и дедлайнами, "
        "и даю честные советы — как хороший друг.\n\n"
        "Просто пиши. На любом языке."
    )


@dp.message(Command("profile"))
async def cmd_profile(message: Message):
    if not is_allowed(message):
        return
    profile = memory.get_profile()
    if not profile:
        await message.answer("📭 Профиль пока пустой — начни общаться, я сам заполню его.")
        return
    text = f"```json\n{json.dumps(profile, ensure_ascii=False, indent=2)}\n```"
    await message.answer(text, parse_mode="Markdown")


@dp.message(Command("clear"))
async def cmd_clear(message: Message):
    if not is_allowed(message):
        return
    memory.clear_history()
    await message.answer("🗑 История сообщений очищена. Профиль сохранён.")


@dp.message(F.text)
async def handle_message(message: Message):
    if not is_allowed(message):
        return

    user_text = message.text
    await bot.send_chat_action(message.chat.id, "typing")

    memory.add_message("user", user_text)

    response_text = await chat_with_mentor(user_text)
    memory.add_message("assistant", response_text)

    await message.answer(response_text)

    # Обновляем профиль в фоне через дешёвый Haiku
    recent = memory.get_recent_messages(limit=6)
    asyncio.create_task(update_profile_in_background(recent))


async def main():
    memory.init_db()
    logger.info("🚀 Mentor bot starting...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
