# cyrusupassgenerator.py
# ===========================================================================
# OKIOKIOKI CYRUS UPass Generator — v5.4 (No Limits & Math Fix)
# ===========================================================================
# Fixes:
#   • Fixed the math bug that incorrectly capped generation limits.
#   • Increased max name length to 30 to accept more names from your file.
#   • Removed strict limits so it can generate up to millions of combos.
# ===========================================================================
from __future__ import annotations

import asyncio
import importlib.util
import os
import random
import re
import subprocess
import sys
import time
import uuid
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Set, Tuple
from urllib.parse import urlparse, urlsplit, urlunsplit, parse_qsl, urlencode

warnings.filterwarnings("ignore", category=Warning)

# ===========================================================================
# YOUR DATABASE URL (Hardcoded & Forced)
# ===========================================================================
_NEON_DB_URL = (
    "postgresql://neondb_owner:npg_MoJc6UFj8ESw@ep-noisy-hat-av1sdr8h-pooler.c-11.us-east-1.aws.neon.tech/neondb"
)

def _pip_install(pkg: str) -> bool:
    for extra in ([], ["--user"]):
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "--quiet", pkg, *extra],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return True
        except Exception:
            continue
    return False

def ensure_packages() -> None:
    required = {"rich": "rich", "asyncpg": "asyncpg"}
    missing = [(imp, pkg) for imp, pkg in required.items() if importlib.util.find_spec(imp) is None]
    if not missing:
        return
    print(f"\n[Auto-install] Missing: {', '.join(p for _, p in missing)}")
    for imp, pkg in missing:
        print(f"  Installing {pkg} ...", end=" ", flush=True)
        print("OK" if _pip_install(pkg) else "FAILED — run: pip install " + pkg)
    print()

ensure_packages()

from rich.console import Console, Group  # noqa: E402
from rich.panel import Panel  # noqa: E402
from rich.prompt import IntPrompt  # noqa: E402
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn, MofNCompleteColumn  # noqa: E402
from rich.table import Table  # noqa: E402
from rich.text import Text  # noqa: E402
from rich.align import Align  # noqa: E402
from rich.rule import Rule  # noqa: E402
from rich import box # noqa: E402

console = Console()

# ===========================================================================
# NEW COLOR PALETTE (Cyberpunk Neon)
# ===========================================================================
C_PINK    = "#FF007F"
C_CYAN    = "#00F0FF"
C_SUCCESS = "#00FFAA"
C_WARN    = "#FFCC00"
C_ERROR   = "#FF3333"
C_DIM     = "#888888"
C_PURPLE  = "#B200FF"

MODE_RANDOM_EVERYTHING = 999

FMT_ONLY       = 1
FMT_1_NUM      = 2
FMT_2_NUM      = 3
FMT_3_NUM      = 4
FMT_UNDERSCORE = 5
FMT_LOWER_ONLY = 6
FMT_MIXED_CASE = 7
FMT_SPECIAL    = 8
FMT_DOT        = 9
FMT_USER_LAST  = 10

ALL_FORMATS = (
    FMT_ONLY, FMT_1_NUM, FMT_2_NUM, FMT_3_NUM,
    FMT_UNDERSCORE, FMT_LOWER_ONLY, FMT_MIXED_CASE, FMT_SPECIAL,
    FMT_DOT, FMT_USER_LAST
)

FMT_LABELS = {
    FMT_ONLY:       "Name only",
    FMT_1_NUM:      "+1 random number",
    FMT_2_NUM:      "+2 random numbers",
    FMT_3_NUM:      "+3 random numbers",
    FMT_UNDERSCORE: "Name_XX:NameXX (Underscore)",
    FMT_LOWER_ONLY: "lowercase:lowercase",
    FMT_MIXED_CASE: "lowercase:Capitalized",
    FMT_SPECIAL:    "NameXX:NameXX! (Special char)",
    FMT_DOT:        "Name.XX:NameXX (Dot)",
    FMT_USER_LAST:  "First+Num:FirstLast",
}

FMT_EXAMPLES = {
    FMT_ONLY:       "Jason:Jason",
    FMT_1_NUM:      "Jason4:Jason4",
    FMT_2_NUM:      "Jason42:Jason42",
    FMT_3_NUM:      "Jason427:Jason427",
    FMT_UNDERSCORE: "Jason_42:Jason42",
    FMT_LOWER_ONLY: "jason42:jason42",
    FMT_MIXED_CASE: "jason42:Jason42",
    FMT_SPECIAL:    "Jason42:Jason42!",
    FMT_DOT:        "Jason.42:Jason42",
    FMT_USER_LAST:  "third0627:ThirdMorales",
}

_SPECIAL_CHARS = "!@#$%&*"

# Changed limits to catch more of your 50k names
CAT_MIN_LEN = 2
CAT_MAX_LEN = 30 

def _strip_unsupported_params(url: str) -> str:
    if not url: return url
    try:
        parts = urlsplit(url)
    except Exception:
        return url
    kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) 
            if k not in ("channel_binding", "sslmode")]
    kept.append(("sslmode", "require"))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept), parts.fragment))

@dataclass(frozen=True)
class Config:
    neon_db_url: str = _strip_unsupported_params(_NEON_DB_URL)
    candidate_overprovision: float = 0.5
    min_candidate_overprovision: int = 500
    chunk_size: int = 5000
    connect_timeout: float = 20.0
    user_min_len: int = 4
    user_max_len: int = 30
    max_username_rows: int = 1_000_000
    cleanup_keep_rows: int = 500_000

CONFIG = Config()

# ===========================================================================
# DEFAULT NAMES (Auto-creates files if missing)
# ===========================================================================
_DEFAULT_NAMES = """James\nJohn\nMichael\nRobert\nWilliam\nDavid\nRichard\nJoseph\nThomas\nCharles\nChristopher\nDaniel\nMatthew\nAnthony\nMark\nDonald\nSteven\nPaul\nAndrew\nJoshua\nKenneth\nKevin\nBrian\nGeorge\nTimothy\nRonald\nEdward\nJason\nJeffrey\nRyan\nJacob\nGary\nNicholas\nEric\nJonathan\nStephen\nLarry\nJustin\nScott\nBrandon\nBenjamin\nSamuel\nGregory\nAlexander\nPatrick\nFrank\nRaymond\nJack\nDennis\nJerry\nEmma\nOlivia\nSophia\nMia\nCharlotte\nAmelia\nHarper\nEvelyn\nAbigail\nEmily\nElizabeth\nSofia\nAvery\nElla\nScarlett\nGrace\nChloe\nVictoria\nRiley\nAria\nLily\nAurora\nZoe\nPenelope\nLayla\nNora\nCamila\nHazel\nMaya\nEllie\nGarcia\nReyes\nRamos\nMendoza\nSantos\nFlores\nGonzales\nBautista\nVillanueva\nAquino\nRoxas\nMercado\nFernandez\nCruz\nDeGuzman\nLopez\nPerez\nCastillo\nFrancisco\nRivera\nCastro\nSanchez\nTorres\nDeLeon\nDomingo\nMartinez\nRodriguez\nSantiago\nSoriano\nDelosSantos\nDiaz\nHernandez\nTolentino\nValdez\nRamirez\nMorales\nTan\nAguilar\nNavarro\nManalo\nGomez\nDizon\nDelRosario\nJavier\nCorpuz\nGutierrez\nSalvador\nVelasco\nMiranda\nSalazar\nFerrer\nAlvarez\nSarmiento\nZeus\nHera\nPoseidon\nHades\nAthena\nApollo\nArtemis\nAres\nAphrodite\nHephaestus\nHermes\nDemeter\nDionysus\nHestia\nPersephone\nEros\nHelios\nSelene\nEos\nNyx\nHypnos\nThanatos\nPan\nIris\nHebe\nNemesis\nEris\nCronus\nRhea\nOceanus\nTethys\nHyperion\nTheia\nCoeus\nPhoebe\nIapetus\nThemis\nMnemosyne\nPrometheus\nEpimetheus\nAtlas\nGaia\nUranus\nChaos\nErebus"""

_DEFAULT_USERNAMES = """Third\nJames\nJohn\nMichael\nRobert\nWilliam\nDavid\nRichard\nJoseph\nThomas\nCharles\nChristopher\nDaniel\nMatthew\nAnthony\nMark\nDonald\nSteven\nPaul\nAndrew\nJoshua\nKenneth\nKevin\nBrian\nGeorge\nTimothy\nRonald\nEdward\nJason\nJeffrey\nRyan\nJacob\nGary\nNicholas\nEric\nJonathan\nStephen\nLarry\nJustin\nScott\nBrandon\nBenjamin\nSamuel\nGregory\nAlexander\nPatrick\nFrank\nRaymond\nJack\nDennis\nJerry"""

_DEFAULT_LASTNAMES = """Morales\nSmith\nJohnson\nWilliams\nBrown\nJones\nGarcia\nMiller\nDavis\nRodriguez\nMartinez\nHernandez\nLopez\nGonzalez\nWilson\nAnderson\nThomas\nTaylor\nMoore\nJackson\nMartin\nLee\nPerez\nThompson\nWhite\nHarris\nSanchez\nClark\nRamirez\nLewis\nRobinson\nWalker\nYoung\nAllen\nKing\nWright\nScott\nTorres\nNguyen\nHill\nFlores\nGreen\nAdams\nNelson\nBaker\nHall\nRivera\nCampbell\nMitchell\nCarter\nRoberts"""

def load_list_from_file(filename: str, default_content: str) -> List[str]:
    file_path = Path(filename)
    if not file_path.exists():
        console.print(f"[{C_WARN}]⚠ {filename} not found. Creating...[/]")
        file_path.write_text(default_content, encoding="utf-8")

    pool = []
    seen = set()
    try:
        with file_path.open("r", encoding="utf-8") as f:
            for line in f:
                word = line.strip()
                cleaned = re.sub(r"[^A-Za-z]", "", word)
                if CAT_MIN_LEN <= len(cleaned) <= CAT_MAX_LEN:
                    if cleaned.lower() not in seen:
                        seen.add(cleaned.lower())
                        pool.append(cleaned)
    except Exception as e:
        console.print(f"[bold {C_ERROR}]Error reading {filename}: {e}[/bold {C_ERROR}]")
        sys.exit(1)
        
    if not pool:
        console.print(f"[bold {C_ERROR}]{filename} is empty or contains no valid names.[/bold {C_ERROR}]")
        sys.exit(1)
        
    return pool

# ===========================================================================
# Database Layer (Neon Cloud DB)
# ===========================================================================
class Database:
    SCHEMA = (
        "CREATE TABLE IF NOT EXISTS pg_usernames (username TEXT PRIMARY KEY, created_at TIMESTAMPTZ DEFAULT NOW())",
        "CREATE INDEX IF NOT EXISTS idx_pg_usernames_created_at ON pg_usernames (created_at DESC)",
    )

    def __init__(self, conn, label: str = "DB") -> None:
        self._conn = conn
        self.label = label

    @classmethod
    async def connect(cls, url: str, label: str = "DB") -> "Database":
        import asyncpg
        connect_kwargs: dict = {
            "timeout": CONFIG.connect_timeout, "command_timeout": CONFIG.connect_timeout,
            "server_settings": {"application_name": "cyrus_upass_v5", "jit": "off"},
        }
        if "neon.tech" in url and "pooler" in url:
            connect_kwargs.update({"statement_cache_size": 0, "max_cached_statement_lifetime": 0, "max_cacheable_statement_size": 0})
        conn = await asyncio.wait_for(asyncpg.connect(url, **connect_kwargs), timeout=CONFIG.connect_timeout)
        db = cls(conn, label)
        await db._init_schema()
        return db

    async def _init_schema(self) -> None:
        for ddl in self.SCHEMA: await self._conn.execute(ddl)

    async def close(self) -> None:
        try: await self._conn.close()
        except Exception: pass

    async def filter_used(self, candidates: Sequence[str]) -> List[str]:
        used: Set[str] = set()
        for chunk in _chunked(candidates, CONFIG.chunk_size):
            try:
                rows = await self._conn.fetch("SELECT username FROM pg_usernames WHERE username = ANY($1::text[])", list(chunk))
                used.update(r["username"] for r in rows)
            except Exception: continue
        return [c for c in candidates if c not in used]

    async def mark_used(self, usernames: Sequence[str]) -> None:
        if not usernames: return
        try:
            await self._conn.executemany("INSERT INTO pg_usernames (username) VALUES ($1) ON CONFLICT DO NOTHING", [(u,) for u in usernames])
        except Exception as e:
            console.print(f"[bold {C_ERROR}]⚠ DB insert failed: {str(e)[:200]}[/bold {C_ERROR}]")

    async def count_usernames(self) -> int:
        try:
            row = await self._conn.fetchrow("SELECT COUNT(*) AS c FROM pg_usernames")
            return int(row["c"]) if row else 0
        except Exception: return 0

    async def cleanup_old_usernames(self) -> int:
        try:
            result = await self._conn.execute("""
                DELETE FROM pg_usernames WHERE username IN (
                    SELECT username FROM pg_usernames ORDER BY created_at ASC
                    LIMIT (SELECT GREATEST(COUNT(*) - $1, 0) FROM pg_usernames)
                )
            """, CONFIG.cleanup_keep_rows)
            try: return int(result.split()[-1])
            except Exception: return 0
        except Exception: return 0

    async def ensure_capacity(self, incoming: int) -> int:
        current = await self.count_usernames()
        if current + incoming <= CONFIG.max_username_rows: return 0
        return await self.cleanup_old_usernames()

def _chunked(seq: Sequence, size: int) -> Iterable[Sequence]:
    for i in range(0, len(seq), size): yield seq[i:i + size]

# ===========================================================================
# Generator Logic
# ===========================================================================
def _digits(n: int) -> str: return "".join(random.choice("0123456789") for _ in range(n))
def _digits_nonzero_lead(n: int) -> str: return (random.choice("123456789") + _digits(n - 1)) if n > 0 else ""

def _build_pass(base: str, fmt: int, num_size: int, last_names: Optional[List[str]] = None) -> Optional[str]:
    if num_size == 5:
        num_size = random.choice((0, 1, 2, 3, 4))

    digits = _digits_nonzero_lead(num_size) if num_size > 0 else ""

    if fmt == FMT_USER_LAST:
        if not last_names: return None
        last = random.choice(last_names)
        user = f"{base.lower()}{digits}"
        pass_ = f"{base.capitalize()}{last.capitalize()}"
        return f"{user}:{pass_}"

    if fmt == FMT_ONLY:
        return f"{base}:{base}" if CAT_MIN_LEN <= len(base) <= CAT_MAX_LEN else None

    if fmt == FMT_1_NUM:
        bare = f"{base}{_digits_nonzero_lead(1)}"
        return f"{bare}:{bare}" if CAT_MIN_LEN <= len(bare) <= CAT_MAX_LEN else None

    if fmt == FMT_2_NUM:
        bare = f"{base}{_digits_nonzero_lead(2)}"
        return f"{bare}:{bare}" if CAT_MIN_LEN <= len(bare) <= CAT_MAX_LEN else None

    if fmt == FMT_3_NUM:
        bare = f"{base}{_digits_nonzero_lead(3)}"
        return f"{bare}:{bare}" if CAT_MIN_LEN <= len(bare) <= CAT_MAX_LEN else None

    if fmt == FMT_UNDERSCORE:
        if num_size == 0: return f"{base}:{base}" if CAT_MIN_LEN <= len(base) <= CAT_MAX_LEN else None
        bare = f"{base}{digits}"
        return f"{base}_{digits}:{bare}" if CAT_MIN_LEN <= len(bare) <= CAT_MAX_LEN else None

    if fmt == FMT_DOT:
        if num_size == 0: return f"{base}:{base}" if CAT_MIN_LEN <= len(base) <= CAT_MAX_LEN else None
        bare = f"{base}{digits}"
        return f"{base}.{digits}:{bare}" if CAT_MIN_LEN <= len(bare) <= CAT_MAX_LEN else None

    if fmt == FMT_LOWER_ONLY:
        bare = f"{base.lower()}{digits}"
        return f"{bare}:{bare}" if CAT_MIN_LEN <= len(bare) <= CAT_MAX_LEN else None

    if fmt == FMT_MIXED_CASE:
        user = f"{base.lower()}{digits}"
        pass_ = f"{base.capitalize()}{digits}"
        return f"{user}:{pass_}" if CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN else None

    if fmt == FMT_SPECIAL:
        cap = base.capitalize()
        user = f"{cap}{digits}"
        pass_ = f"{cap}{digits}{random.choice(_SPECIAL_CHARS)}"
        return f"{user}:{pass_}" if CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN else None

    return None

def _validate_candidate(c: str, fmt: int, num_size: int) -> bool:
    if ":" not in c: return False
    user, pass_ = c.split(":", 1)
    
    if num_size == 5:
        for test_ns in range(5):
            if _validate_candidate(c, fmt, test_ns): return True
        return False

    if fmt == FMT_USER_LAST:
        if num_size > 0:
            if not re.match(rf"^[a-z]+\d{{{num_size}}}$", user): return False
        else:
            if not re.match(r"^[a-z]+$", user): return False
        if not re.match(r"^[A-Z][a-z]*[A-Z][a-z]*$", pass_): return False
        return True

    if fmt == FMT_UNDERSCORE:
        if num_size == 0: return user == pass_ and user.isalpha() and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN
        m = re.match(r"^([A-Za-z]+)_(\d+)$", user)
        if not m: return False
        expected = m.group(1) + m.group(2)
        return pass_ == expected and CAT_MIN_LEN <= len(expected) <= CAT_MAX_LEN and len(m.group(2)) == num_size

    if fmt == FMT_DOT:
        if num_size == 0: return user == pass_ and user.isalpha() and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN
        m = re.match(r"^([A-Za-z]+)\.(\d+)$", user)
        if not m: return False
        expected = m.group(1) + m.group(2)
        return pass_ == expected and CAT_MIN_LEN <= len(expected) <= CAT_MAX_LEN and len(m.group(2)) == num_size

    if fmt == FMT_LOWER_ONLY:
        if num_size > 0:
            if len(user) <= num_size: return False
            u_alpha, u_num = user[:-num_size], user[-num_size:]
            p_alpha, p_num = pass_[:-num_size], pass_[-num_size:]
            return u_num == p_num and u_num.isdigit() and u_alpha == p_alpha and u_alpha.islower() and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN
        else:
            return user == pass_ and user.isalpha() and user.islower() and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN

    if fmt == FMT_MIXED_CASE:
        if num_size > 0:
            if len(user) <= num_size or len(pass_) <= num_size: return False
            u_alpha, u_num = user[:-num_size], user[-num_size:]
            p_alpha, p_num = pass_[:-num_size], pass_[-num_size:]
            if u_num != p_num or not u_num.isdigit(): return False
            return u_alpha.islower() and p_alpha == u_alpha.capitalize() and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN
        else:
            return user.islower() and pass_ == user.capitalize() and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN

    if fmt == FMT_SPECIAL:
        if len(pass_) != len(user) + 1 or pass_[:-1] != user or pass_[-1] not in _SPECIAL_CHARS: return False
        if num_size > 0:
            if len(user) <= num_size: return False
            u_alpha, u_num = user[:-num_size], user[-num_size:]
            if not u_num.isdigit(): return False
            return u_alpha.isalpha() and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN
        else:
            return user.isalpha() and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN

    if user != pass_: return False

    if fmt == FMT_ONLY: return user.isalpha() and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN
    if fmt == FMT_1_NUM: return re.match(r"^[A-Za-z]+\d$", user) is not None and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN
    if fmt == FMT_2_NUM: return re.match(r"^[A-Za-z]+\d{2}$", user) is not None and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN
    if fmt == FMT_3_NUM: return re.match(r"^[A-Za-z]+\d{3}$", user) is not None and CAT_MIN_LEN <= len(user) <= CAT_MAX_LEN
    return False

def make_candidate(pool: Sequence[str], mode: int, last_names: List[str]) -> Optional[str]:
    base = random.choice(pool)
    
    if mode == MODE_RANDOM_EVERYTHING:
        fmt = random.choice(ALL_FORMATS)
        num_size = random.choice((0, 1, 2, 3, 4)) if fmt in (FMT_UNDERSCORE, FMT_DOT, FMT_LOWER_ONLY, FMT_MIXED_CASE, FMT_SPECIAL, FMT_USER_LAST) else 0
        return _build_pass(base, fmt, num_size, last_names)

    fmt = mode // 10
    num_size = mode % 10
    return _build_pass(base, fmt, num_size, last_names)

def _is_candidate_valid(c: str, mode: int) -> bool:
    if not c: return False
    if mode == MODE_RANDOM_EVERYTHING:
        for fmt in ALL_FORMATS:
            num_sizes = (0,) if fmt in (FMT_ONLY, FMT_1_NUM, FMT_2_NUM, FMT_3_NUM) else (0, 1, 2, 3, 4)
            for ns in num_sizes:
                if _validate_candidate(c, fmt, ns): return True
        return False
    
    fmt = mode // 10
    num_size = mode % 10
    return _validate_candidate(c, fmt, num_size)

def generate_candidates(pool: Sequence[str], needed: int, exclude: Optional[Set[str]] = None, mode: int = MODE_RANDOM_EVERYTHING, last_names: Optional[List[str]] = None) -> List[str]:
    if not pool: return []
    out: List[str] = []
    seen: Set[str] = set(exclude or ())

    shuffled = list(pool)
    random.shuffle(shuffled)
    for base in shuffled:
        if len(out) >= needed: break
        c = make_candidate([base], mode=mode, last_names=last_names or [])
        if c and c not in seen and _is_candidate_valid(c, mode):
            seen.add(c)
            out.append(c)

    if len(out) >= needed: return out

    max_attempts = max(needed * 50, 20_000)
    attempts = 0
    while len(out) < needed and attempts < max_attempts:
        attempts += 1
        c = make_candidate(pool, mode=mode, last_names=last_names or [])
        if c and c not in seen and _is_candidate_valid(c, mode):
            seen.add(c)
            out.append(c)
    return out

@dataclass
class GenerationResult:
    combos: List[str]
    used_db: bool
    name_pool_size: int = 0
    neon_ok: bool = False

def _print_db_error(label: str, exc: Exception, url: str) -> None:
    safe_url = url
    try:
        if "://" in safe_url and "@" in safe_url:
            head, tail = safe_url.split("://", 1)
            creds, rest = tail.split("@", 1)
            if ":" in creds: safe_url = f"{head}://{creds.split(':', 1)[0]}:***@{rest}"
    except Exception: pass
    console.print(f"\n[bold {C_ERROR}]┌─ {label} Connection Error ─────────────────[/bold {C_ERROR}]")
    console.print(f"[bold {C_ERROR}]│[/bold {C_ERROR}] Type:    [white]{type(exc).__name__}[/white]")
    console.print(f"[bold {C_ERROR}]│[/bold {C_ERROR}] Message: [white]{exc}[/white]")
    console.print(f"[bold {C_ERROR}]│[/bold {C_ERROR}] URL:     [dim]{safe_url}[/dim]")
    console.print(f"[bold {C_ERROR}]└─────────────────────────────────────────────[/bold {C_ERROR}]\n")

def _calculate_max_possible(pool_size: int, last_pool_size: int, mode: int) -> int:
    if mode == MODE_RANDOM_EVERYTHING: return pool_size * 1000
    
    fmt = mode // 10
    ns = mode % 10

    # Fix for Choice 2, 3, 4 where ns defaults to 0
    if fmt == FMT_1_NUM: ns = 1
    elif fmt == FMT_2_NUM: ns = 2
    elif fmt == FMT_3_NUM: ns = 3

    if fmt == FMT_ONLY: return pool_size
    
    if fmt == FMT_USER_LAST:
        multiplier = 1
        if ns == 5: multiplier = 11111
        elif ns == 1: multiplier = 9
        elif ns == 2: multiplier = 90
        elif ns == 3: multiplier = 900
        elif ns == 4: multiplier = 9000
        return pool_size * last_pool_size * multiplier

    multiplier = 1
    if ns == 5: multiplier = 9999
    elif ns == 1: multiplier = 9
    elif ns == 2: multiplier = 90
    elif ns == 3: multiplier = 900
    elif ns == 4: multiplier = 9000
    return pool_size * multiplier

async def generate_async(amount: int, mode: int = MODE_RANDOM_EVERYTHING) -> GenerationResult:
    progress = Progress(
        SpinnerColumn(style=C_CYAN, spinner_name="dots12"),
        TextColumn("[bold {task.fields[color]}]{task.description}"),
        BarColumn(bar_width=32, style=C_DIM, complete_style=C_PINK, finished_style=C_SUCCESS, pulse_style=C_PURPLE),
        MofNCompleteColumn(), TextColumn("[dim]•[/dim]"), TimeElapsedColumn(),
        console=console, transient=False,
    )
    task = progress.add_task("Initializing...", total=100, color=C_CYAN)
    progress.start()

    neon: Optional[Database] = None
    neon_ok = False

    try:
        progress.update(task, description="[cyan]Connecting to Neon DB...", completed=6, color=C_CYAN)
        try:
            neon = await Database.connect(CONFIG.neon_db_url, "Neon")
            neon_ok = True
            progress.update(task, description=f"[{C_CYAN}]✓ Neon DB connected", completed=18, color=C_CYAN)
        except Exception as e:
            progress.stop()
            _print_db_error("Neon", e, CONFIG.neon_db_url)
            progress.start()
            progress.update(task, description=f"[{C_WARN}]⚠ Neon failed: {str(e)[:60]}", completed=18, color=C_WARN)
        
        await asyncio.sleep(0.1)
        if not neon_ok: raise RuntimeError("Neon database failed to connect")

        progress.update(task, description="[cyan]Loading names...", completed=25, color=C_CYAN)
        
        if mode == MODE_RANDOM_EVERYTHING:
            names_pool = load_list_from_file("names.txt", _DEFAULT_NAMES)
            username_pool = load_list_from_file("username.txt", _DEFAULT_USERNAMES)
            last_names = load_list_from_file("lastname.txt", _DEFAULT_LASTNAMES)
            
            pool = list(set(names_pool + username_pool))
        elif (mode // 10) == FMT_USER_LAST:
            pool = load_list_from_file("username.txt", _DEFAULT_USERNAMES)
            last_names = load_list_from_file("lastname.txt", _DEFAULT_LASTNAMES)
        else:
            pool = load_list_from_file("names.txt", _DEFAULT_NAMES)
            last_names = []
            
        progress.update(task, description=f"[green]✓ Names loaded[/green] [dim]({len(pool):,} names)[/dim]", completed=40, color=C_SUCCESS)
        await asyncio.sleep(0.1)

        max_possible = _calculate_max_possible(len(pool), len(last_names), mode)
        
        # If requested exceeds absolute mathematical maximum, cap it safely
        if amount > max_possible:
            console.print(f"\n[{C_WARN}]⚠ Requested {amount:,} but this format only allows {max_possible:,} unique combos.")
            console.print(f"[{C_WARN}]  Automatically capping generation to {max_possible:,} to prevent failure.[/{C_WARN}]")
            amount = max_possible

        need = amount + max(int(amount * CONFIG.candidate_overprovision), CONFIG.min_candidate_overprovision)
        progress.update(task, description=f"[cyan]Generating {need:,} candidates...", completed=46, color=C_CYAN)
        
        candidates = generate_candidates(pool, need, mode=mode, last_names=last_names)
        progress.update(task, description=f"[green]✓ Generated[/green] [dim]({len(candidates):,} raw)[/dim]", completed=55, color=C_SUCCESS)
        await asyncio.sleep(0.1)

        progress.update(task, description="[cyan]Filtering used names...", completed=58, color=C_CYAN)
        fresh = candidates
        if neon:
            fresh = await neon.filter_used(fresh)
            progress.update(task, description=f"[{C_CYAN}]✓ Neon filtered[/] [dim]({len(fresh):,} left)[/dim]", completed=70, color=C_CYAN)
            await asyncio.sleep(0.1)

        topup_round = 0
        MAX_TOPUP_ROUNDS = 20
        while len(fresh) < amount and topup_round < MAX_TOPUP_ROUNDS:
            topup_round += 1
            extra_need = (amount - len(fresh)) + max(amount // 2, 200)
            progress.update(task, description=f"[yellow]Topping up #{topup_round}[/yellow] [dim](+{extra_need:,})[/dim]", completed=75, color=C_WARN)
            
            more = generate_candidates(pool, extra_need, exclude=set(fresh), mode=mode, last_names=last_names)
            if neon: more = await neon.filter_used(more)
            
            before = len(fresh)
            fresh.extend(more)
            if len(fresh) == before: break

        if not fresh:
            progress.stop()
            console.print()
            console.print(Panel(f"[bold {C_WARN}]No new unique candidates generated.[/bold {C_WARN}]\n[dim]All names in the pool have likely been used already.[/dim]", border_style=C_WARN))
            console.print()
            progress.start()

        accepted = fresh[:amount]
        if len(accepted) < amount:
            console.print(f"[{C_WARN}]⚠ Only {len(accepted):,} of {amount:,} requested combos could be generated.[/{C_WARN}]")

        progress.update(task, description="[cyan]Checking DB capacity...", completed=80, color=C_CYAN)
        if neon:
            deleted = await neon.ensure_capacity(len(accepted))
            if deleted:
                progress.update(task, description=f"[{C_WARN}]⚠ Cleaned {deleted:,} old rows[/]", completed=86, color=C_WARN)
                await asyncio.sleep(0.4)
            progress.update(task, description=f"[cyan]Saving {len(accepted):,} to Neon...", completed=90, color=C_CYAN)
            await neon.mark_used(accepted)
            progress.update(task, description=f"[{C_CYAN}]✓ Saved to Neon[/]", completed=96, color=C_CYAN)
            await asyncio.sleep(0.1)

        progress.update(task, description=f"[bold green]✓ COMPLETE[/bold green] [dim]({len(accepted):,} combos)[/dim]", completed=100, color=C_SUCCESS)
        await asyncio.sleep(0.3)

        return GenerationResult(
            combos=accepted, used_db=True, name_pool_size=len(pool), neon_ok=neon_ok,
        )
    finally:
        progress.stop()
        if neon: await neon.close()

def generate_upasses(amount: int, mode: int = MODE_RANDOM_EVERYTHING) -> GenerationResult:
    try: asyncio.get_running_loop()
    except RuntimeError: pass
    else:
        console.print(f"[bold {C_ERROR}]  Cannot run inside an active event loop.[/bold {C_ERROR}]")
        return GenerationResult(combos=[], used_db=False)
    try: return asyncio.run(generate_async(amount, mode=mode))
    except Exception as exc:
        console.print(f"[bold {C_ERROR}]  DB error: {str(exc)[:300]}[/bold {C_ERROR}]")
        return GenerationResult(combos=[], used_db=False)

# ===========================================================================
# UI & MENU
# ===========================================================================
def _banner() -> Panel:
    art_lines = [
        " ██████╗██╗   ██╗██████╗ ██╗   ██╗███████╗",
        "██╔════╝╚██╗ ██╔╝██╔══██╗██║   ██║██╔════╝",
        "██║      ╚████╔╝ ██████╔╝██║   ██║███████╗",
        "██║       ╚██╔╝  ██╔══██╗██║   ██║╚════██║",
        "╚██████╗   ██║   ██║  ██║╚██████╔╝███████║",
        " ╚═════╝   ╚═╝   ╚═╝  ╚═╝ ╚═════╝ ╚══════╝",
    ]

    art = Text()
    for line in art_lines:
        art.append(line + "\n", style=f"bold {C_PINK}")

    body = Group(
        Align.center(Text("O K I O K I O K I", style=f"bold {C_CYAN}")),
        Align.center(art),
        Align.center(Text("U P A S S   G E N E R A T O R", style=f"bold {C_PURPLE}")),
        Align.center(Text("v5.4 · Neon DB · No Limits", style=f"dim {C_DIM}"))
    )

    return Panel(
        body,
        border_style=C_CYAN,
        box=box.HEAVY,
        padding=(1, 4),
        expand=False,
        title=f"[bold {C_PINK}]⚡ CYBER EDITION ⚡[/bold {C_PINK}]",
    )

def _prompt_format_choice() -> int:
    console.print()
    console.print(Rule(f"[bold {C_PINK}]Choose Format[/bold {C_PINK}]", style=C_CYAN))
    console.print(f"[{C_CYAN}]  1 [/][white]Name only[/white]           [dim]({FMT_EXAMPLES[FMT_ONLY]})[/dim]")
    console.print(f"[{C_CYAN}]  2 [/][white]+1 random number[/white]    [dim]({FMT_EXAMPLES[FMT_1_NUM]})[/dim]")
    console.print(f"[{C_CYAN}]  3 [/][white]+2 random numbers[/white]   [dim]({FMT_EXAMPLES[FMT_2_NUM]})[/dim]")
    console.print(f"[{C_CYAN}]  4 [/][white]+3 random numbers[/white]   [dim]({FMT_EXAMPLES[FMT_3_NUM]})[/dim]")
    console.print(f"[{C_PINK}]  5 [/][white]Name_XX:NameXX[/white]      [dim]({FMT_EXAMPLES[FMT_UNDERSCORE]})[/dim]")
    console.print(f"[{C_PURPLE}]  6 [/][white]lowercase:lowercase[/white]  [dim]({FMT_EXAMPLES[FMT_LOWER_ONLY]})[/dim]")
    console.print(f"[{C_PURPLE}]  7 [/][white]lowercase:Capitalized[/white] [dim]({FMT_EXAMPLES[FMT_MIXED_CASE]})[/dim]")
    console.print(f"[{C_PURPLE}]  8 [/][white]Name26:Name26![/white]      [dim]({FMT_EXAMPLES[FMT_SPECIAL]})[/dim]")
    console.print(f"[{C_PINK}]  9 [/][white]Name.XX:NameXX[/white]      [dim]({FMT_EXAMPLES[FMT_DOT]})[/dim]")
    console.print(f"[{C_SUCCESS}] 10 [/][white]First+Num:FirstLast[/white] [dim]({FMT_EXAMPLES[FMT_USER_LAST]})[/dim]")
    console.print(f"[{C_WARN}] 11 [/][white]Random Everything[/white]     [dim](random format for every line)[/dim]")
    console.print()
    
    while True:
        try:
            fmt = IntPrompt.ask(f"[bold {C_PINK}]Choose format[/bold {C_PINK}] [dim](1-11)[/dim]", default=3)
            if fmt == 11: return MODE_RANDOM_EVERYTHING
            
            if 1 <= fmt <= 10:
                if fmt in (5, 6, 7, 8, 9, 10):
                    console.print()
                    console.print(f"[bold {C_PINK}]How many numbers for this format?[/bold {C_PINK}]")
                    console.print(f"[{C_CYAN}] 0 [/][white]No numbers[/white]    [dim](e.g. jason:Jason)[/dim]")
                    console.print(f"[{C_CYAN}] 1 [/][white]1 number[/white]      [dim](e.g. jason4:Jason4)[/dim]")
                    console.print(f"[{C_CYAN}] 2 [/][white]2 numbers[/white]     [dim](e.g. jason42:Jason42)[/dim]")
                    console.print(f"[{C_CYAN}] 3 [/][white]3 numbers[/white]     [dim](e.g. jason427:Jason427)[/dim]")
                    console.print(f"[{C_CYAN}] 4 [/][white]4 numbers[/white]     [dim](e.g. jason4271:Jason4271)[/dim]")
                    console.print(f"[{C_PURPLE}] 5 [/][white]Mix (random 0-4)[/white] [dim](random each time)[/dim]")
                    console.print()
                    while True:
                        try:
                            ns = IntPrompt.ask(f"[bold {C_PINK}]Choose numbers[/bold {C_PINK}] [dim](0-5)[/dim]", default=2)
                            if 0 <= ns <= 5:
                                return (fmt * 10) + ns
                            console.print(f"[{C_ERROR}]Enter 0-5 only.[/{C_ERROR}]")
                        except Exception:
                            console.print(f"[{C_ERROR}]Invalid.[/{C_ERROR}]")
                else:
                    return fmt * 10
            console.print(f"[{C_ERROR}]Enter 1-11 only.[/{C_ERROR}]")
        except Exception: console.print(f"[{C_ERROR}]Invalid.[/{C_ERROR}]")

def prompt_amount() -> int:
    while True:
        try:
            amount = IntPrompt.ask(f"[bold {C_PINK}]How many combos to generate?[/bold {C_PINK}]")
            if amount > 0: return amount
            console.print(f"[{C_ERROR}]Enter a number greater than 0.[/{C_ERROR}]")
        except Exception: console.print(f"[{C_ERROR}]Invalid.[/{C_ERROR}]")

def save_combos(combos: Sequence[str]) -> Path:
    filename = Path(f"upass_{uuid.uuid4().hex[:8]}.txt")
    filename.write_text("\n".join(combos), encoding="utf-8")
    return filename

def _format_label_for(mode: int) -> str:
    if mode == MODE_RANDOM_EVERYTHING:
        return f"[bold {C_SUCCESS}]Random everything (random format per candidate)[/bold {C_SUCCESS}]"
    
    fmt = mode // 10
    ns = mode % 10
    
    if ns == 5: ns_label = " + Mix (0-4 numbers)"
    elif ns > 0: ns_label = f" + {ns} number(s)"
    else: ns_label = " (No numbers)"
    
    if fmt in (FMT_ONLY, FMT_1_NUM, FMT_2_NUM, FMT_3_NUM):
        return f"[bold {C_CYAN}]{FMT_LABELS[fmt]}[/bold {C_CYAN}]"
    return f"[bold {C_PINK}]{FMT_LABELS[fmt]}{ns_label}[/bold {C_PINK}]"

def main() -> None:
    console.print()
    console.print(_banner())
    console.print()
    
    console.print(Rule(f"[bold {C_PINK}]Database (Active)[/bold {C_PINK}]", style=C_CYAN))
    db_table = Table.grid(padding=(0, 2))
    db_table.add_column()
    db_table.add_row(f"[bold {C_SUCCESS}]●[/bold {C_SUCCESS}]", "[white]Neon DB[/white] [dim](Postgres · primary)[/dim]")
    console.print(db_table)
    try:
        neon_host = urlparse(CONFIG.neon_db_url).hostname or "unknown"
        console.print(f"  [dim]→[/dim] [{C_CYAN}]Neon[/] [dim]@[/dim] [white]{neon_host}[/white]")
    except Exception: pass
    console.print()

    mode = _prompt_format_choice()
    amount = prompt_amount()

    console.print()
    console.print(Rule(f"[bold {C_PINK}]Generating (Neon DB)[/bold {C_PINK}]", style=C_CYAN))
    console.print()

    t0 = time.time()
    result = generate_upasses(amount, mode=mode)
    elapsed = time.time() - t0

    if not result.combos:
        console.print()
        console.print(Panel(f"[bold {C_ERROR}]✗ Failed to generate combos.[/bold {C_ERROR}]", border_style=C_ERROR))
        sys.exit(1)

    console.print()
    neon_status = f"[bold {C_SUCCESS}]✓ online[/bold {C_SUCCESS}]" if result.neon_ok else f"[bold {C_ERROR}]✗ offline[/bold {C_ERROR}]"

    summary = Table.grid(padding=(0, 3))
    summary.add_column(style=f"dim {C_DIM}", justify="right")
    summary.add_column(style="bold white")
    summary.add_row("Generated", f"[bold {C_SUCCESS}]{len(result.combos):,}[/bold {C_SUCCESS}] combos")
    summary.add_row("Name pool", f"[white]{result.name_pool_size:,}[/white] names (file based)")
    summary.add_row("Format", _format_label_for(mode))
    summary.add_row("Neon", neon_status)
    summary.add_row("Elapsed", f"[white]{elapsed:.2f}s[/white]")

    console.print(Panel(Align.center(summary), title=f"[bold {C_CYAN}]✓ Success[/bold {C_CYAN}]", border_style=C_CYAN, padding=(1, 4), expand=False))
    filename = save_combos(result.combos)
    console.print()
    console.print(Panel(f"[bold {C_SUCCESS}]✅ Saved {len(result.combos):,} combos[/bold {C_SUCCESS}]\n[dim]→[/dim] [white]{filename}[/white]", border_style=C_SUCCESS, padding=(1, 4), expand=False))
    console.print()

if __name__ == "__main__":
    main()
