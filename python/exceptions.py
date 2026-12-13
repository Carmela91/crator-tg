"""CRATOR-TG custom exceptions."""


class CratorTGError(Exception):
    """Base error."""


class InvalidSeedException(CratorTGError):
    pass


class TelegramAuthError(CratorTGError):
    pass


class PrivateChannelError(CratorTGError):
    """Raised when a channel is private and public_only is enabled."""


class ChannelAccessError(CratorTGError):
    pass
