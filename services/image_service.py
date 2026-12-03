"""
Сервис изображений Spy Bot.

Работа с Telegram file_id, изображениями локаций
и аватарами игроков.
"""

from typing import Any

from aiogram import Bot
from aiogram.types import BufferedInputFile, InputMediaPhoto


class ImageServiceError(Exception):
    """Ошибка работы с изображениями."""


class ImageService:
    def __init__(self, bot: Bot):
        self.bot = bot
        self._location_images: dict[str, str] = {}
        self._default_image: str | None = None

    def set_default_image(self, file_id: str | None) -> None:
        self._default_image = file_id

    def set_location_image(self, location_id: str, file_id: str) -> None:
        if not location_id or not file_id:
            raise ValueError("Необходимо указать локацию и file_id.")

        self._location_images[location_id] = file_id

    def remove_location_image(self, location_id: str) -> bool:
        return self._location_images.pop(location_id, None) is not None

    def get_location_image(self, location_id: str) -> str | None:
        return (
            self._location_images.get(location_id)
            or self._default_image
        )

    async def send_photo(
        self,
        chat_id: int,
        photo: str | bytes,
        caption: str | None = None,
        **kwargs: Any,
    ):
        try:
            if isinstance(photo, bytes):
                photo = BufferedInputFile(
                    photo,
                    filename="spy_bot_image.jpg",
                )

            return await self.bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=caption,
                **kwargs,
            )
        except Exception as exc:
            raise ImageServiceError(
                f"Не удалось отправить изображение: {exc}"
            ) from exc

    async def send_location_image(
        self,
        chat_id: int,
        location_id: str,
        caption: str | None = None,
    ):
        file_id = self.get_location_image(location_id)

        if not file_id:
            return None

        return await self.send_photo(
            chat_id=chat_id,
            photo=file_id,
            caption=caption,
        )

    async def edit_photo(
        self,
        chat_id: int,
        message_id: int,
        photo: str,
        caption: str | None = None,
    ):
        try:
            media = InputMediaPhoto(
                media=photo,
                caption=caption,
            )

            return await self.bot.edit_message_media(
                chat_id=chat_id,
                message_id=message_id,
                media=media,
            )
        except Exception as exc:
            raise ImageServiceError(
                f"Не удалось изменить изображение: {exc}"
            ) from exc

    async def get_file_url(self, file_id: str) -> str:
        try:
            file = await self.bot.get_file(file_id)

            if not file.file_path:
                raise ImageServiceError(
                    "Telegram не вернул путь к файлу."
                )

            return (
                f"https://api.telegram.org/file/bot"
                f"{self.bot.token}/{file.file_path}"
            )
        except ImageServiceError:
            raise
        except Exception as exc:
            raise ImageServiceError(
                f"Не удалось получить файл: {exc}"
            ) from exc

    async def download_file(self, file_id: str) -> bytes:
        try:
            file = await self.bot.get_file(file_id)

            if not file.file_path:
                raise ImageServiceError(
                    "Telegram не вернул путь к файлу."
                )

            from io import BytesIO

            buffer = BytesIO()
            await self.bot.download_file(
                file.file_path,
                destination=buffer,
            )

            return buffer.getvalue()
        except ImageServiceError:
            raise
        except Exception as exc:
            raise ImageServiceError(
                f"Не удалось скачать файл: {exc}"
            ) from exc


image_service: ImageService | None = None


def setup_image_service(bot: Bot) -> ImageService:
    """Создаёт общий экземпляр сервиса изображений."""
    global image_service
    image_service = ImageService(bot)
    return image_service


def get_image_service() -> ImageService:
    if image_service is None:
        raise ImageServiceError(
            "Сервис изображений ещё не инициализирован."
        )

    return image_service
