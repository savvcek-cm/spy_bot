"""FSM-состояния Telegram-бота Spy Bot."""

from aiogram.fsm.state import State, StatesGroup


class CreateRoomStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_settings = State()
    waiting_for_max_players = State()
    max_players = State()
    waiting_for_location_category = State()
    confirming_creation = State()


class JoinRoomStates(StatesGroup):
    waiting_for_room_code = State()
    confirming_join = State()


class PrivateGameStates(StatesGroup):
    waiting_for_nickname = State()
    waiting_for_description = State()
    waiting_for_spy_guess = State()
    spy_guess = State()
    waiting_for_vote = State()


class SettingsStates(StatesGroup):
    waiting_for_nickname = State()
    nickname = State()
    waiting_for_description = State()
    description = State()
    waiting_for_prefix = State()
    waiting_for_privacy = State()


class SupportStates(StatesGroup):
    waiting_for_category = State()
    waiting_for_subject = State()
    waiting_subject = State()
    waiting_for_message = State()
    waiting_message = State()
    waiting_for_attachment = State()
    waiting_for_confirmation = State()


class AdminStates(StatesGroup):
    waiting_for_user_id = State()
    waiting_for_reason = State()
    waiting_for_ban_duration = State()
    waiting_for_announcement = State()
    waiting_for_custom_prefix = State()
    waiting_for_promo_code = State()
    waiting_for_promo_limit = State()


class PaymentStates(StatesGroup):
    waiting_for_amount = State()
    waiting_for_payment_proof = State()
    waiting_for_payment_comment = State()
    waiting_evidence = State()


class VotingStates(StatesGroup):
    waiting_for_vote = State()
    confirming_vote = State()
