"""Localize application messages without translating stored records or tool output."""

from contextvars import ContextVar

language = ContextVar("roadstart_language", default="ko")


def tr(ko, en):
    return en if language.get() == "en" else ko
