"""Load the benchmark's features: bench/features/<name>/feature.json, each beside the files it names."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DIR = os.path.join(HERE, "features")


class FeatureError(Exception):
    """A feature folder or its feature.json is missing or malformed; the message names it."""


def _number(value, where):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise FeatureError(f"{where}: expected a number >= 0, got {value!r}")
    return float(value)


def load_one(path):
    """One feature from its folder. Paths inside feature.json are relative to that folder."""
    name = os.path.basename(os.path.normpath(path))
    fj = os.path.join(path, "feature.json")
    try:
        with open(fj, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise FeatureError(f"{fj}: {e}") from None
    if not isinstance(data, dict):
        raise FeatureError(f"{fj}: not a JSON object")
    request = data.get("request")
    if not isinstance(request, str) or not request.strip():
        raise FeatureError(f"{fj}: 'request' must be a non-empty string")
    repo = data.get("repo")
    if not isinstance(repo, str) or not os.path.isdir(os.path.join(path, repo)):
        raise FeatureError(f"{fj}: 'repo' must name a folder beside it")
    est = data.get("estimate_usd")
    if not isinstance(est, dict):
        raise FeatureError(f"{fj}: 'estimate_usd' must be an object with 'vanilla' and 'sdlc'")
    feature = dict(data)
    feature.update(
        name=name, dir=os.path.abspath(path), request=request.strip(),
        repo_dir=os.path.realpath(os.path.join(path, repo)),
        estimate_usd={"vanilla": _number(est.get("vanilla"), f"{fj} estimate_usd.vanilla"),
                      "sdlc": _number(est.get("sdlc"), f"{fj} estimate_usd.sdlc")})
    return feature


def load(features_dir=None, only=None):
    """Every feature in the folder, by name, or the ones `only` names (in that order)."""
    d = features_dir or DEFAULT_DIR
    if not os.path.isdir(d):
        raise FeatureError(f"no features: {d} is not a folder")
    names = sorted(n for n in os.listdir(d) if os.path.isfile(os.path.join(d, n, "feature.json")))
    if only:
        missing = [n for n in only if n not in names]
        if missing:
            raise FeatureError(f"no such feature in {d}: {', '.join(missing)}")
        names = list(only)
    if not names:
        raise FeatureError(f"no features in {d}")
    return [load_one(os.path.join(d, n)) for n in names]
