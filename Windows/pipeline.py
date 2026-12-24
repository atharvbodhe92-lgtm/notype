"""Shared dictation decisions, with explicit routing and fail-safe edit behavior."""

from dataclasses import dataclass
from concurrent.futures import TimeoutError as StillWaiting
import threading
import time

import assistant
from context import Snapshot
import dictionary
from letters import block_text, compose
from provider import ProviderError, cleanup, summarize_context, transcribe
from routing import Route, macro_text, route_transcript, split_submit

CONTEXT_WAIT = .25  # Seconds to wait for a screenshot summary once the speech is transcribed.
COOLDOWNS = {}
COOLDOWN_LOCK = threading.Lock()


def cooling_down(base, model):
    with COOLDOWN_LOCK:
        return COOLDOWNS.get((base, model), 0) > time.monotonic()


def remember_rate_limit(base, model, error):
    if error.status == 429:
        with COOLDOWN_LOCK:
            COOLDOWNS[base, model] = time.monotonic() + error.retry_after


@dataclass(frozen=True)
class Result:
    text: str
    raw: str
    snapshot: Snapshot
    warning: str = ""
    edit: bool = False
    original_field: bool = False
    route: Route | None = None
    submit: bool = False
    pieces: list | None = None


class PipelineFailure(ProviderError):
    def __init__(self, message, raw):
        super().__init__(message)
        self.raw = raw


def speech_to_text(audio, settings, key, previous=""):
    hint = " ".join(f"{dictionary.spelling_hint(settings.vocabulary)}. {previous}".split()).strip(". ")
    return transcribe(audio, key, settings.transcription_url, settings.transcription_model,
                      settings.transcription_language, hint)


def process_request(audio, settings, speech_key, cleanup_key, snapshot, realtime_text=None):
    """A spoken request to Notype itself. Returns (raw, action); nothing is inserted or sent."""
    raw = dictionary.apply((realtime_text or speech_to_text(audio, settings, speech_key)).strip(), settings.vocabulary)
    try:
        return raw, assistant.decide(raw, settings, cleanup_key, snapshot) if raw else None
    except ProviderError as error:
        raise PipelineFailure(str(error), raw) from None


def process_audio(audio, settings, speech_key, cleanup_key, snapshot, preference, apps=(), realtime_text=None,
                  typewriter=False):
    raw = realtime_text if realtime_text else speech_to_text(audio, settings, speech_key)
    if typewriter and not (settings.edit_mode and snapshot.selected):
        pieces = compose(raw, settings, cleanup_key)
        return Result("\n\n".join(block_text(piece) for piece in pieces), raw, snapshot, pieces=pieces)
    return process_text(raw, settings, cleanup_key, snapshot, preference, apps)


def process_text(raw, settings, key, snapshot, preference, apps=()):
    exact = settings.exact if preference == "Global" else preference == "Exact wording"
    edit = settings.edit_mode and bool(snapshot.selected)
    text = dictionary.apply(raw.strip(), settings.vocabulary)
    submit = False
    route = None
    warning = ""
    if not edit:
        text, submit = split_submit(text, settings.press_enter)
        macro = macro_text(text, settings.macros)
        if macro is not None:
            return Result(macro, raw, snapshot, original_field=settings.original_field, submit=submit)
        if settings.voice_routing:
            route = route_transcript(text, apps)
            if route:
                text = route.text
                exact |= route.terminal
    if text and (edit or not exact or settings.language):
        nearby = "" if route else snapshot.nearby
        if snapshot.summary and not route:
            try:
                nearby = snapshot.summary.result(timeout=CONTEXT_WAIT) or nearby
            except StillWaiting:
                pass  # Context is a spelling aid; it never holds up the text.
            except ProviderError as error:
                warning = f"Screenshot context unavailable: {error} "
        elif snapshot.image and not route:
            try:
                nearby = summarize_context(snapshot.image, nearby, key, settings.cleanup_url,
                                           settings.context_model, settings.context_prompt)
            except ProviderError as error:
                warning = f"Screenshot context unavailable: {error} "
        arguments = dict(vocabulary="\n".join(dictionary.terms(settings.vocabulary)), context=nearby,
                         language=settings.language, custom_prompt=settings.prompt,
                         selection=snapshot.selected if edit else "", exact=exact,
                         instruction_guard=settings.instruction_guard, about=settings.about.strip(),
                         roman=settings.roman_script,
                         place=snapshot.place if settings.match_tone and not route else "",
                         # Lists need line breaks, which terminals run as commands and Unicode typing cannot send.
                         smart_format=settings.smart_format and not snapshot.terminal and not route
                         and settings.insertion_method != "Unicode typing")
        models = [settings.cleanup_model]
        if settings.fallback_model.strip() and settings.fallback_model != settings.cleanup_model:
            models.append(settings.fallback_model)
        last_error = None
        for model in models:
            if len(models) > 1 and cooling_down(settings.cleanup_url, model):
                continue
            try:
                cleaned = cleanup(text, key, settings.cleanup_url, model, **arguments)
                if not edit:
                    cleaned = dictionary.apply(cleaned, settings.vocabulary)
                if model != settings.cleanup_model:
                    warning += "Used the fallback cleanup model. "
                return Result(cleaned, raw, snapshot, warning, edit, settings.original_field, route, submit)
            except ProviderError as error:
                last_error = error
                remember_rate_limit(settings.cleanup_url, model, error)
        if edit:
            raise PipelineFailure("Edit failed. Your selected text was left intact.", raw) from None
        warning += f"Cleanup unavailable; raw transcription used. {last_error or 'Models are cooling down.'} "
    return Result(text, raw, snapshot, warning, edit, settings.original_field, route, submit)
