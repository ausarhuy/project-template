from enum import StrEnum


class AppEnv(StrEnum):
    PRODUCTION = "production"
    STAGING = "staging"
    LOCAL = "local"
