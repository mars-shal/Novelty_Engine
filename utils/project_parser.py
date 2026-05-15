import logging
import re
from typing import Any

from utils.keyword_utils import normalize_title, normalize_keywords

logger = logging.getLogger(__name__)

PATTERN_NUMBERED = re.compile(
    r"^(?:\#)?\s*(?:\d+)[.)\s]+(.+?)(?:\s*$|\n)",
    re.MULTILINE,
)

PATTERN_LABEL_TITLE = re.compile(
    r"(?:Project\s+Title|Title)\s*[:;]\s*(.+?)(?:\n|$)",
    re.IGNORECASE,
)

PATTERN_LABEL_KEYWORDS = re.compile(
    r"(?:Keywords?|Keyword|Keyword\(s\)|Key\s+Words)\s*[:;]\s*(.+?)(?:\n|$)",
    re.IGNORECASE,
)

PATTERN_KEYWORD_ONLY_LINE = re.compile(
    r"^(?:Keywords?|Keyword|Keyword\(s\)|Key\s+Words)\s*[:;]\s*(.+?)$",
    re.IGNORECASE | re.MULTILINE,
)

PATTERN_TABLE_COLS = re.compile(r"^(.+?)\s*[|]\s*(.+?)$", re.MULTILINE)

_NUMBER_LINE = re.compile(r"^(\d+)\s+(.+)", re.MULTILINE)


def parse_project_records(
    text: str,
    source_file: str | None = None,
    department: str | None = None,
) -> list[dict[str, Any]]:
    """Parse project records from raw text, trying multiple format heuristics.

    Args:
        text: Raw text extracted from a PDF or other source.
        source_file: Optional source filename for attribution.
        department: Optional department to assign to all parsed records.

    Returns:
        A list of parsed project record dicts.
    """
    if not text or not text.strip():
        logger.warning("Empty text provided for parsing")
        return []

    # Try compact numbered format (Bells University style)
    records = _try_compact_numbered_format(text, source_file, department)
    if records:
        logger.info("Parsed %d records using compact numbered format", len(records))
        return records

    # Try numbered list format
    records = _try_numbered_format(text, source_file, department)
    if records:
        logger.info("Parsed %d records using numbered format", len(records))
        return records

    # Try tab/CSV-like format
    records = _try_tsv_format(text, source_file, department)
    if records:
        logger.info("Parsed %d records using TSV/table format", len(records))
        return records

    # Try label-based format
    records = _try_label_format(text, source_file, department)
    if records:
        logger.info("Parsed %d records using label format", len(records))
        return records

    # Try table pipe format
    records = _try_pipe_table_format(text, source_file, department)
    if records:
        logger.info("Parsed %d records using pipe-table format", len(records))
        return records

    logger.warning("No project records could be parsed from the text")
    return records


def _make_record(
    title: str,
    keywords: list[str],
    source_file: str | None,
    department: str | None,
) -> dict[str, Any]:
    """Build a standardised project record dict from parsed fields.

    Args:
        title: The project title.
        keywords: List of keyword strings.
        source_file: Optional source filename.
        department: Optional department name.

    Returns:
        A dict with title, normalised title, hash, keywords, department, and
        embedding text fields.
    """
    from utils.hash_utils import hash_title

    raw_title = title
    norm_title = normalize_title(title)
    title_hash = hash_title(raw_title)
    embedding_text = f"Title: {raw_title}\nKeywords: {', '.join(keywords)}" if keywords else raw_title

    return {
        "title": raw_title,
        "normalized_title": norm_title,
        "title_hash": title_hash,
        "keywords": keywords,
        "department": department,
        "source_file": source_file or "",
        "raw_text": raw_title,
        "embedding_text": embedding_text,
    }


def _try_compact_numbered_format(
    text: str,
    source_file: str | None,
    department: str | None,
) -> list[dict[str, Any]]:
    """Parse records in compact numbered format (Bells University style).

    Each record spans one or more lines starting with a serial number:
      NUMBER TITLE AUTHOR KEYWORD1, KEYWORD2, ...
    Keywords are comma-separated capitalized phrases at the end.

    Args:
        text: Raw text to parse.
        source_file: Optional source filename.
        department: Optional department assignment.

    Returns:
        List of parsed record dicts.
    """
    lines = text.strip().split("\n")
    records: list[dict[str, Any]] = []
    current_lines: list[str] = []

    def flush():
        """Flush the accumulated lines into a record if they form a valid entry."""
        if not current_lines:
            return
        full = " ".join(current_lines)
        m = re.match(r"^(\d+)\s+(.+)", full)
        if not m:
            return
        body = m.group(2).strip()
        title, keywords = _split_title_keywords_from_body(body)
        if title:
            records.append(_make_record(title, keywords, source_file, department))

    for line in lines:
        line = line.strip()
        if not line:
            continue
        if re.match(r"^\d+", line):
            flush()
            current_lines = [line]
        else:
            if current_lines:
                current_lines.append(line)

    flush()
    return records


def _split_title_keywords_from_body(body: str) -> tuple[str, list[str]]:
    """Split a combined body string into a project title and keyword list.

    Uses heuristics to separate author names and university references from
    actual keywords.

    Args:
        body: The combined body string.

    Returns:
        A tuple of (title, keyword_list).
    """
    parts = [p.strip() for p in body.split(",")]
    if len(parts) < 3:
        return _title_only(body)

    name_set = _get_name_set()
    _IGNORED_WORDS = {"bells", "university", "of", "technology", "ota"}

    def _extract_keywords_from_part(p: str) -> str | None:
        """Extract any keyword-like words from a part that may contain author names."""
        words = p.split()
        kw_words = []
        for w in words:
            low = w.lower()
            if low in name_set or low in _IGNORED_WORDS:
                continue
            kw_words.append(w)
        if kw_words:
            return " ".join(kw_words)
        return None

    kw_parts: list[str] = []
    for part in reversed(parts):
        p = part.strip()
        if not p:
            break
        words = p.split()
        if len(words) > 5:
            break
        first = words[0]
        if not first[0].isupper():
            break
        if first.lower() in name_set:
            # Part starts with a name — try to extract trailing keywords
            extracted = _extract_keywords_from_part(p)
            if extracted and extracted.split() != words:
                kw_parts.insert(0, extracted)
            break
        kw_parts.insert(0, p)

    kw_parts = [p for p in kw_parts if not all(
        w.lower() in _IGNORED_WORDS for w in p.split()
    )]

    # Remove parts that contain location/university cruft
    _CRUFT_PATTERNS = ["bells university", "university of technology"]
    kw_parts = [
        p for p in kw_parts
        if not any(c in p.lower() for c in _CRUFT_PATTERNS)
    ]

    # Deduplicate while preserving order
    seen = set()
    deduped = []
    for p in kw_parts:
        lower = p.lower()
        if lower not in seen:
            seen.add(lower)
            deduped.append(p)
    kw_parts = deduped

    if len(kw_parts) < 2:
        return _title_only(body)

    kw_text = ", ".join(kw_parts)

    first_kw = kw_parts[0]
    idx = body.rfind(first_kw)
    if idx < 0:
        return _title_only(body)

    before = body[:idx].rstrip(", ")

    title = _extract_title_from_mixed_text(before)
    kw_list = normalize_keywords(kw_text)

    if not kw_list:
        return _title_only(body)

    return title, kw_list


def _title_only(body: str) -> tuple[str, list[str]]:
    """Fallback: extract title from body and generate keywords from it."""
    title = _extract_title_from_mixed_text(body)
    return title, []


def _extract_title_from_mixed_text(text: str) -> str:
    """Extract a clean project title from text that may include author names and noise.

    Args:
        text: Raw text potentially containing a title and extraneous content.

    Returns:
        The cleaned title string.
    """
    text = text.strip()

    # Remove trailing content after "Bells University"
    idx = text.find("Bells University")
    if idx > 0:
        text = text[:idx].strip()

    # Remove trailing content that looks like an email or stray chars
    text = re.sub(r"\s*[,\s;]+$", "", text)
    text = re.sub(r"\s{2,}", " ", text)

    if text.endswith(","):
        text = text[:-1].strip()

    return text


def _get_name_set() -> set[str]:
    """Return a set of common Nigerian first/last names."""
    return {
        "ogunkanmi", "olamide", "adedapo", "abdullahi", "hauwa", "idris",
        "folaranmi", "isreal", "tijesunimi", "okwuosah", "micheal", "osinachi",
        "joshua", "audu", "asumon", "olua", "emmanuel", "kalu",
        "osasona", "susan", "busayo", "arafat", "omojola", "ade",
        "agwanyang", "wintope", "oluwajuwon", "aondoakaa", "alexander",
        "tortyum", "nwaubani", "ositadinma", "nwasinachi", "olawuyi",
        "benedicta", "ibironke", "hamdalat", "aramide", "meseko", "bamidele",
        "oduwaiye", "ifeoluwa", "lois", "obibi", "ikedi", "wahab", "azeez",
        "adeitan", "olarenwaju", "qudus", "abiodun", "osamiluyi", "abayomi",
        "hamdele", "oluwaseun", "seyi", "agbeyomi", "oluwatobiloba",
        "adetunji", "kehinde", "emenike", "ebubechim", "ikeli", "chioma",
        "vanessa", "omoyiola", "oluwabukunmi", "daniel", "abdulkareem",
        "muktar", "aderogba", "sogunle", "oluwasegun", "francis",
        "ehineboh", "akhere", "jane", "orunsola", "kafilat", "oyinade",
        "ayo", "adegboyega", "boluwatife", "ogunkoya", "mariam", "temitope",
        "osume", "oghenemaro", "afolabi", "tiwalola", "adekola",
        "okunlola", "ayoola", "umeh", "tobenna", "okoli", "chibuikem",
        "ekpereka", "emerole", "iheanyichukwu", "chibueze", "edet",
        "mfoniso", "james", "osunkalu", "ayobami", "muhammad", "adam",
        "dada", "oluwadabira", "ogah", "layefa", "patrick", "ajenifunja",
        "fakorede", "nwabugo", "onyekachi", "onoruvie", "eloho",
        "godspleasure", "nwakanma", "faith", "chidinma", "mbuotidem",
        "ukemeabasi", "akpan", "oluwasemilogo", "akugha", "maro",
        "badero", "adeola", "adeniyi", "fajemike", "toluwani",
        "henshaw", "antigha", "gbolabo", "divine", "udo", "justin",
        "david", "ademuyiwa", "gbenga", "aderayo", "alabi", "melody",
        "oluwaseyi", "usman", "khalid", "micheal", "gloria", "titilayo",
        "sam-leeloo", "tambari", "ayotunde", "abuah", "afamefuna",
        "praise", "jude", "shima", "araunah", "samuel", "fakunle",
        "temiloluwa", "anabor", "oshiotse", "adejuwon", "adkunle",
        "oluwatobi", "don-pedro", "senibo", "george", "arannonu",
        "princewill", "chidozie", "olowofoyeku", "agube", "chuks",
        "mba", "uchenna", "edward", "ebenezer", "oluwafemi", "triumphant",
        "suliman", "salimat", "morenike", "badmus", "hadi", "moyosor",
        "etukudo", "edna", "eldred", "okafor", "somtoochukwu", "oliseemeka",
        "ezedi", "catherine", "obiajulu", "ogunbadejo", "folajimi",
        "dosunmu", "ayomide", "alamba", "enoch", "mohammed", "kayode",
        "ekwuruke", "mercy", "ekanem", "timbetobong", "effiong", "uzoma",
        "ifeanyi", "dangote", "huzaifa", "umar", "huthman", "sekinat",
        "olabisi", "olorunyomi", "ogbonda", "godspower", "oluwakayode",
        "usikpedo", "uyoyo", "blessing", "obot", "ifiok", "gabriel",
        "chike", "victor", "chidiebere", "lori", "alfred", "gbubemi",
        "babatunde", "olumide", "simon", "oyeleye", "oyekunle",
        "odeyemi", "joy", "sodipo", "philip", "young", "adebayo",
        "love", "majemujesu", "mabinuola", "ezekiel", "borganalo",
        "precious", "kester", "subomi", "sagbamah", "onokome",
        "ebede-oputa", "theodora", "adeyemi", "olawale", "joel",
        "amusa", "oluwatoyin", "essen", "christianus", "anyim",
        "tochukwu", "hutman", "udensi", "ibrahim", "adesemowo",
        "adedamola", "udechukwu", "chisom", "anifowose", "abdul-wahab",
        "apotiola-emmanuel", "kolawole", "tarkumbur", "aondona",
        "thaddeus", "ajayi", "habeeb", "oladipupo", "edimeh",
        "idachaba", "orruchukwu", "gift", "olulola", "tolulope",
        "olwasefunmi", "ekemode", "tunmise", "hartman", "mandor",
        "hassan", "jubril", "opeyemi", "popoola", "maleek", "nasamu",
        "hillary", "oladele", "mayokun", "omadoye", "oritsesfundede",
        "animashaun", "olamilekan", "warmann", "onisowurun", "ughanze",
        "ikenna", "polycarp", "ibekwe", "fadairo", "shalom",
        "labinjo", "ajibola", "fowowe", "adeniran", "ejiogu", "donald",
        "somadina", "nkoro", "kelechi", "ughamadu", "chidera",
        "offodile", "chukwudozie", "william", "asamaowei", "bones",
        "omo-idehen", "osakhare", "osasenaga", "etukudoh", "isaiah",
        "ubongabasi", "farotimi", "heritage", "duruaku", "esombi",
        "oghenetega", "jeremiah", "oluwadare", "iyanuoluwa", "adeyemo",
        "ibazebo", "kelvin", "udoudom", "inemesit", "onwukwe", "chinaza",
        "nwachukwu", "amarachi", "victoria", "ojumu", "feyishayo",
        "deborah", "olutayo", "isaac", "olusanya", "onemano", "segun",
        "onwugbenu", "collins", "orjika", "chukwukodinaka", "orunsolu",
        "nwankwo", "ugochukwu", "fidelis", "chigozie", "ayemhere",
        "idemudia", "chris", "ayodele-micheal", "adebola", "bolaji",
        "adogame", "oshione", "akintinade", "adejoke", "aniamaka",
        "soludo", "jedidiah", "fiberesima", "dennis", "damiebi",
        "levi-akamike", "eberechukwu", "chiemena", "sunday", "okoro",
        "benedict", "uche", "chukwuma", "nnamdi", "oluchi", "chinwe",
        "eke", "okeke", "nwosu", "obi", "ogbonna", "igwe", "amaechi",
        "nnenna", "adaobi", "chiamaka", "toochukwu", "kenechukwu",
        "chimamanda", "arinze", "ebuka", "olisa", "onyinye",
        "chukwudi", "kosisochukwu", "chinonso", "sochima", "kamsiyochukwu",
    }


# ---------------------------------------------------------------------------
# Legacy parsers (numbered, TSV, label, pipe)
# ---------------------------------------------------------------------------

def _try_numbered_format(
    text: str,
    source_file: str | None,
    department: str | None,
) -> list[dict[str, Any]]:
    """Parse records in numbered list format (e.g. "1. Title" with optional keyword line).

    Args:
        text: Raw text to parse.
        source_file: Optional source filename.
        department: Optional department assignment.

    Returns:
        List of parsed record dicts.
    """
    lines = text.strip().split("\n")
    records = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        numbered_match = re.match(r"^(\d+)[.)\s]+(.+)", line)
        if numbered_match:
            title = numbered_match.group(2).strip()
            kw_list: list[str] = []
            if i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                kw_match = PATTERN_KEYWORD_ONLY_LINE.match(next_line)
                if kw_match:
                    kw_list = normalize_keywords(kw_match.group(1))
                    i += 1
            if title:
                records.append(_make_record(title, kw_list, source_file, department))
        i += 1
    return records


def _try_tsv_format(
    text: str,
    source_file: str | None,
    department: str | None,
) -> list[dict[str, Any]]:
    """Parse records in TSV or tabular format with title and keyword columns.

    Args:
        text: Raw text to parse.
        source_file: Optional source filename.
        department: Optional department assignment.

    Returns:
        List of parsed record dicts.
    """
    lines = text.strip().split("\n")
    records = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            parts = re.split(r"\s{2,}", line)
        if len(parts) < 2:
            continue
        if re.match(r"^\d+$", parts[0].strip()):
            parts = parts[1:]
        if len(parts) >= 2:
            title = parts[0].strip()
            keywords_raw = parts[-1].strip()
            if title and keywords_raw:
                n_keywords = _is_mostly_keywords(keywords_raw)
                if n_keywords or len(parts) >= 3:
                    kw_list = normalize_keywords(keywords_raw)
                    if kw_list:
                        records.append(_make_record(title, kw_list, source_file, department))
    return records


def _try_label_format(
    text: str,
    source_file: str | None,
    department: str | None,
) -> list[dict[str, Any]]:
    """Parse records in label-based format (e.g. "Project Title: ..." / "Keywords: ...").

    Args:
        text: Raw text to parse.
        source_file: Optional source filename.
        department: Optional department assignment.

    Returns:
        List of parsed record dicts.
    """
    blocks = re.split(r"\n\s*\n", text)
    records = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        title_match = PATTERN_LABEL_TITLE.search(block)
        kw_match = PATTERN_LABEL_KEYWORDS.search(block)
        if title_match:
            title = title_match.group(1).strip()
            keywords_raw = kw_match.group(1).strip() if kw_match else ""
            kw_list = normalize_keywords(keywords_raw) if keywords_raw else []
            if title:
                records.append(_make_record(title, kw_list, source_file, department))
        elif kw_match:
            lines = block.split("\n")
            title = ""
            for line in lines:
                if not PATTERN_KEYWORD_ONLY_LINE.match(line):
                    title = line.strip()
                    break
            keywords_raw = kw_match.group(1).strip()
            kw_list = normalize_keywords(keywords_raw)
            if title and kw_list:
                records.append(_make_record(title, kw_list, source_file, department))
    return records


def _try_pipe_table_format(
    text: str,
    source_file: str | None,
    department: str | None,
) -> list[dict[str, Any]]:
    """Parse records from a pipe-delimited table format.

    Args:
        text: Raw text to parse.
        source_file: Optional source filename.
        department: Optional department assignment.

    Returns:
        List of parsed record dicts.
    """
    lines = text.strip().split("\n")
    records = []
    header_skipped = False
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not header_skipped and "title" in line.lower() and "keyword" in line.lower():
            header_skipped = True
            continue
        if "|" in line:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 2:
                title = parts[0].strip()
                if not title or title.lower() in ("project title", "title", ""):
                    continue
                keywords_raw = parts[-1].strip()
                kw_list = normalize_keywords(keywords_raw)
                if title:
                    records.append(_make_record(title, kw_list, source_file, department))
    return records


def _is_mostly_keywords(text: str) -> bool:
    """Check whether a string appears to consist mostly of short keyword phrases.

    Args:
        text: The string to evaluate.

    Returns:
        True if the text has at least two comma-separated parts, each with
        at most 4 words.
    """
    parts = [p.strip() for p in text.split(",")]
    return len(parts) >= 2 and all(len(p.split()) <= 4 for p in parts)
