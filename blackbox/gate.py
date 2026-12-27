"""Rules checked before a tool runs. A call that breaks one never fires."""

import json
import re

RULE_NAMES = ("never", "once", "max_value", "block_private_urls", "block_secrets")
SECRET_WORDS = ("password", "passwd", "secret", "private_key", "api_key", "apikey",
                "token", "authorization", "ssn", "credit_card", "card_number", "cvv")
PRIVATE_HOST = re.compile(
    r"^\s*https?://(?:[^/?#@]*@)?(?:localhost|127\.|10\.|192\.168\.|169\.254\."
    r"|172\.(?:1[6-9]|2\d|3[01])\.|0\.0\.0\.0|\[::1\]|[^/?#:]*\.internal(?=[:/?#]|$))",
    re.IGNORECASE,
)


class Blocked(Exception):
    """The gate refused a call. The function was not run."""

    def __init__(self, tool, reason):
        super().__init__("%s was blocked: %s" % (tool, reason))
        self.tool = tool
        self.reason = reason


def _walk(value, key=None):
    """Yield (field name, value) for everything inside value."""
    yield key, value
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _walk(v, str(k))
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _walk(v, key)


def _is_secret(name):
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).lower().replace("-", "_")
    return any(name == word or name.endswith("_" + word) for word in SECRET_WORDS)


class Gate:
    """never: tools that may not run.
    once: tools that may be tried only one time with the same arguments.
    max_value: {tool: {argument: highest number allowed}}.
    block_private_urls: refuse web addresses that point inside your own network.
    block_secrets: refuse arguments with names like password or api_key.
    """

    def __init__(self, never=(), once=(), max_value=None, block_private_urls=True, block_secrets=True):
        self.never = set(never)
        self.once = set(once)
        self.max_value = dict(max_value or {})
        self.block_private_urls = block_private_urls
        self.block_secrets = block_secrets
        self._tried = set()

    @classmethod
    def from_dict(cls, data):
        unknown = sorted(set(data) - set(RULE_NAMES))
        if unknown:  # a mistyped rule must not silently switch protection off
            raise ValueError("unknown gate rule: %s" % ", ".join(unknown))
        return cls(**data)

    def check(self, tool, args):
        """Raise Blocked if this call breaks a rule. args is {argument name: value}."""
        if tool in self.never:
            raise Blocked(tool, "this tool is never allowed")
        for name, limit in self.max_value.get(tool, {}).items():
            value = args.get(name)
            number = isinstance(value, (int, float)) and not isinstance(value, bool)
            # "not <=" also refuses NaN. Text such as "500" is refused too.
            if name in args and not (number and value <= limit):
                raise Blocked(tool, "%s=%r is over the limit of %s or is not a number" % (name, value, limit))
        for name, value in _walk(args):
            if self.block_secrets and name and _is_secret(name):
                raise Blocked(tool, "argument %r looks like a secret" % name)
            if self.block_private_urls and isinstance(value, str) and PRIVATE_HOST.match(value):
                raise Blocked(tool, "the address points inside a private network")
        if tool in self.once:
            key = tool + json.dumps(args, sort_keys=True, default=repr)
            if key in self._tried:
                raise Blocked(tool, "the same call was already tried once")
            self._tried.add(key)
