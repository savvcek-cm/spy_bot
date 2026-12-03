-- Добавляем описание промокодов.
-- Безопасно для существующих записей.

ALTER TABLE promo_codes
ADD COLUMN description TEXT;
